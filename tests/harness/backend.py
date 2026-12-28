"""Faux Home Assistant : sert le frontend officiel et le plugin, et repond a son API."""
import asyncio
import json
import re
import time

from aiohttp import WSMsgType, web

# Types explicites : sous Windows, la base de registre peut declarer .js en text/plain.
CONTENT_TYPES = {
    ".css": "text/css",
    ".js": "text/javascript",
    ".json": "application/json",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".wasm": "application/wasm",
    ".woff2": "font/woff2",
}

USER = {
    "id": "u1", "name": "Kiosk", "is_owner": True, "is_admin": True,
    "credentials": [], "mfa_modules": [],
}

CONFIG = {
    "allowlist_external_dirs": [], "allowlist_external_urls": [],
    "components": ["config", "frontend", "history", "light", "logbook", "lovelace", "person"],
    "config_dir": "/config", "config_source": "storage", "country": "FR", "currency": "EUR",
    "debug": False, "elevation": 30, "external_url": None, "internal_url": None,
    "language": "fr", "latitude": 48.8, "longitude": 2.3, "location_name": "Tests",
    "radius": 100, "recovery_mode": False, "safe_mode": False, "state": "RUNNING",
    "time_zone": "Europe/Paris", "version": "2026.12.3", "whitelist_external_dirs": [],
    "unit_system": {
        "accumulated_precipitation": "mm", "area": "m²", "length": "km", "mass": "g",
        "pressure": "Pa", "temperature": "°C", "volume": "L", "wind_speed": "m/s",
    },
}

# Reponses fixes de l'API WebSocket ; les commandes de NO_RESULT repondent `null`.
ANSWERS = {
    "auth/current_user": USER,
    "brands/access_token": {"token": "x"},
    "config/entity_registry/list_for_display": {"entity_categories": {}, "entities": []},
    "frontend/get_system_data": {"value": None},
    "frontend/get_themes": {"themes": {}, "default_theme": "default", "default_dark_theme": None},
    "frontend/get_translations": {"resources": {}},
    "frontend/get_user_data": {"value": None},
    "get_config": CONFIG,
    "get_services": {"light": {"toggle": {"name": "", "description": "", "fields": {}}}},
    "get_states": [],
    "lovelace/info": {"resource_mode": "storage"},
    "lovelace/resources": [
        {"id": "1", "type": "module", "url": "/local/kiosk-autoscroll.js"},
    ],
    "recorder/info": {
        "backlog": 0, "max_backlog": 1, "migration_in_progress": False,
        "migration_is_live": False, "recording": True, "thread_running": True,
    },
    "repairs/list_issues": {"issues": []},
    "sensor/numeric_device_classes": {"numeric_device_classes": []},  # Home Assistant 2025
}
NO_RESULT = {
    "call_service", "frontend/loaded", "frontend/set_user_data", "frontend/subscribe_system_data",
    "frontend/subscribe_user_data", "labs/subscribe", "persistent_notification/subscribe",
    "render_template", "subscribe_entities", "subscribe_events", "supported_features",
    "unsubscribe_events",
}


def _state(value, name, **attributes):
    now = time.time()
    return {"s": value, "a": {"friendly_name": name, **attributes}, "c": "x", "lc": now, "lu": now}


class Backend:
    """Un seul serveur pour tous les tests, chacun avec son propre tableau de bord."""

    def __init__(self, frontend, plugin):
        self._frontend = frontend
        self._plugin = plugin
        self._subscriptions = []  # (connexion, numero d'abonnement aux entites)
        self._tasks = []  # reponses retardees
        self._dashboards = {"lovelace": {"views": [{"title": "home", "cards": []}]}}
        self.saved = {}  # derniere configuration enregistree, par tableau de bord
        self._states = {
            "person.kiosk": _state("home", "Kiosk", user_id="u1", id="kiosk", editable=True),
            "person.other": _state("home", "Other", user_id="u2", id="other", editable=True),
            "zone.home": _state("0", "Home", latitude=48.8, longitude=2.3, radius=100),
        }
        for letter in "abcd":
            self.add_entity(f"light.{letter}", "on", supported_color_modes=["onoff"])

    async def __aenter__(self):
        app = web.Application()
        app.router.add_get("/api/websocket", self._websocket)
        app.router.add_get("/local/kiosk-autoscroll.js", self._serve_plugin)
        app.router.add_get("/{path:.*}", self._serve_frontend)
        self._runner = web.AppRunner(app, access_log=None)
        await self._runner.setup()
        await web.TCPSite(self._runner, "127.0.0.1", 0).start()
        self.url = "http://127.0.0.1:%d" % self._runner.addresses[0][1]
        return self

    async def __aexit__(self, *_):
        await self._runner.cleanup()

    # --- Ce que les tests reglent -------------------------------------------

    def add_dashboard(self, views):
        """Declare un tableau de bord et renvoie son adresse (premier segment d'URL)."""
        name = f"d{len(self._dashboards)}"
        self._dashboards[name] = {"views": views}
        return name

    def add_entity(self, entity_id, value, **attributes):
        self._states[entity_id] = _state(value, entity_id, **attributes)
        return entity_id

    async def set_state(self, entity_id, value):
        """Change l'etat d'une entite et previent les pages ouvertes."""
        self._states[entity_id]["s"] = value
        change = {"c": {entity_id: {"+": {"s": value, "lc": time.time()}}}}
        for socket, subscription in list(self._subscriptions):
            await socket.send_json({"id": subscription, "type": "event", "event": change})

    # --- API WebSocket ------------------------------------------------------

    async def _websocket(self, request):
        socket = web.WebSocketResponse(max_msg_size=0)
        await socket.prepare(request)
        await socket.send_json({"type": "auth_required", "ha_version": CONFIG["version"]})
        try:
            async for frame in socket:
                if frame.type != WSMsgType.TEXT:
                    continue
                messages = json.loads(frame.data)
                for message in messages if isinstance(messages, list) else [messages]:
                    await self._reply(socket, message)
        except ConnectionError:
            pass  # page fermee pendant une reponse
        finally:
            self._subscriptions = [s for s in self._subscriptions if s[0] is not socket]
        return socket

    async def _reply(self, socket, message):
        kind, number = message["type"], message.get("id")
        if kind == "auth":
            await socket.send_json({"type": "auth_ok", "ha_version": CONFIG["version"]})
            return
        if kind == "ping":
            await socket.send_json({"id": number, "type": "pong"})
            return
        try:
            result = {"success": True, "result": self._result(kind, message)}
        except KeyError:
            error = {"code": "unknown_command", "message": "Unknown command."}
            result = {"success": False, "error": error}
        await socket.send_json({"id": number, "type": "result", **result})
        event = self._first_event(kind, message)
        if event is not None:
            # Carte texte lente : voir `delay` dans dashboards.py
            delay = message.get("variables", {}).get("config", {}).get("delay", 0)
            sending = self._send_event(socket, number, event, delay)
            if delay:
                self._tasks.append(asyncio.create_task(sending))
            else:
                await sending
        if kind == "subscribe_entities":
            self._subscriptions.append((socket, number))

    async def _send_event(self, socket, number, event, delay):
        await asyncio.sleep(delay)
        await socket.send_json({"id": number, "type": "event", "event": event})

    def _result(self, kind, message):
        if kind == "get_panels":
            return self._panels()
        if kind == "lovelace/dashboards/list":
            return [
                {"id": name, "url_path": name, "title": name, "mode": "storage",
                 "require_admin": False, "show_in_sidebar": True}
                for name in self._dashboards
            ]
        if kind == "lovelace/config":
            return self._dashboards[message.get("url_path") or "lovelace"]
        if kind == "lovelace/config/save":
            self.saved[message.get("url_path")] = message["config"]
            return None
        if kind in NO_RESULT:
            return None
        if kind.endswith("_registry/list"):
            return []
        return ANSWERS[kind]

    def _first_event(self, kind, message):
        """Evenement que Home Assistant envoie des l'abonnement."""
        if kind == "subscribe_entities":
            return {"a": self._states}
        if kind in ("frontend/subscribe_user_data", "frontend/subscribe_system_data"):
            return {"value": None}
        if kind == "persistent_notification/subscribe":
            return {"type": "current", "notifications": {}}
        if kind == "render_template":
            listeners = {"all": False, "domains": [], "entities": [], "time": False}
            return {"result": message["template"], "listeners": listeners}
        return None

    def _panels(self):
        def panel(name, component, config):
            return {"component_name": component, "config": config, "icon": "mdi:home",
                    "require_admin": False, "title": name, "url_path": name}
        dashboards = {n: panel(n, "lovelace", {"mode": "storage"}) for n in self._dashboards}
        return dashboards | {n: panel(n, n, None) for n in ("config", "home", "profile")}

    # --- Fichiers -----------------------------------------------------------

    async def _serve_plugin(self, _request):
        return web.Response(body=self._plugin, content_type="text/javascript",
                            headers={"Cache-Control": "no-store"})

    async def _serve_frontend(self, request):
        path = request.match_info["path"]
        if path.startswith(("static/", "frontend_latest/")):
            file = (self._frontend / path).resolve()
            if not file.is_relative_to(self._frontend) or not file.is_file():
                return web.Response(status=404)
            body = await asyncio.to_thread(file.read_bytes)
            kind = CONTENT_TYPES.get(file.suffix, "application/octet-stream")
            return web.Response(body=body, content_type=kind,
                                headers={"Cache-Control": "max-age=3600"})
        if path.startswith(("api/", "auth/")) or path.endswith((".js", ".json", ".ico")):
            return web.Response(status=404)  # dont le service worker, qui fausserait le cache
        return web.Response(text=self._index(), content_type="text/html")

    def _index(self):
        """Page d'accueil, dont Home Assistant remplit d'habitude le gabarit Jinja."""
        page = (self._frontend / "index.html").read_text(encoding="utf-8")
        page = re.sub(r"\{%-?\s*for .*?%\}.*?\{%-?\s*endfor\s*-?%\}", "", page, flags=re.S)
        return page.replace("{{ theme_color }}", "#03A9F4")
