"""Page de tableau de bord : gestes de l'utilisateur, attentes et mesures."""
import asyncio
import json
import time
from itertools import groupby, pairwise
from pathlib import Path
from typing import NamedTuple

from .browser import Connection

PROBE = Path(__file__).with_name("probe.js").read_text(encoding="utf-8")


class Frame(NamedTuple):
    t: float    # ms depuis l'ouverture de la page
    view: int   # vue affichee
    y: float    # position
    max: float  # course : position tout en bas

    @property
    def at_bottom(self):
        return self.max > 100 and self.y >= self.max - 3


class Write(NamedTuple):
    """Position ecrite par le plugin."""
    t: float
    path: str
    element: str
    position: float


def longest(frames, condition):
    """Plus longue periode ou `condition` reste vraie : (debut, fin) en ms, ou None."""
    runs = [list(run) for true, run in groupby(frames, condition) if true]
    if not runs:
        return None
    run = max(runs, key=lambda r: r[-1].t - r[0].t)
    return run[0].t, run[-1].t


class Stay:
    """Passage ininterrompu sur une vue."""

    def __init__(self, frames):
        self.view = frames[0].view
        self.end = frames[-1]
        self.ms = self.end.t - frames[0].t
        moves = (b.t for a, b in pairwise(frames) if b.y > a.y + 0.5)
        start = next(moves, None)
        self.top_ms = None if start is None else start - frames[0].t
        bottom = longest(frames, lambda f: f.at_bottom)
        self.bottom_ms = bottom[1] - bottom[0] if bottom else None

    def __str__(self):
        return (f"view {self.view}, left after {self.ms:.0f} ms at {self.end.y:.0f} px "
                f"out of {self.end.max:.0f}")


def readable(value):
    """Texte d'une valeur JavaScript decrite par le navigateur."""
    if "preview" in value and value.get("subtype") != "error":
        fields = value["preview"]["properties"]
        return "{%s}" % ", ".join(f"{f['name']}: {f.get('value')}" for f in fields)
    return str(value.get("value", value.get("description", "")))


def thrown(details):
    """Message d'une exception JavaScript."""
    return readable(details["exception"]) if "exception" in details else details["text"]


class Page(Connection):
    def __init__(self, socket):
        super().__init__(socket)
        self.errors = []  # erreurs et exceptions vues en console
        self.dashboard = None
        self._views = []
        self._latency = 0
        self._held = []  # requetes retenues par slow_network()

    def on_event(self, method, params):
        if method == "Runtime.exceptionThrown":
            self.errors.append(thrown(params["exceptionDetails"]))
        elif method == "Runtime.consoleAPICalled" and params["type"] == "error":
            self.errors.append(" ".join(map(readable, params["args"])))
        elif method == "Fetch.requestPaused":
            self._held.append(asyncio.create_task(self._hold(params["requestId"])))

    async def _hold(self, request):
        await asyncio.sleep(self._latency)
        await self.send("Fetch.continueRequest", requestId=request)

    async def disconnect(self):
        for task in self._held:
            task.cancel()
        await super().disconnect()

    async def load(self, url, dashboard, views, width, height, scale):
        self.dashboard, self._views = dashboard, views
        await self.send("Page.enable")
        await self.send("Runtime.enable")
        await self.send("Emulation.setDeviceMetricsOverride", width=width, height=height,
                        deviceScaleFactor=scale, mobile=False)
        await self.send("Emulation.setFocusEmulationEnabled", enabled=True)
        await self.send("Page.addScriptToEvaluateOnNewDocument", source=PROBE)
        await self.send("Page.navigate", url=url + self.path(0))

    # --- JavaScript et attentes ---------------------------------------------

    async def js(self, expression):
        reply = await self.send("Runtime.evaluate", expression=expression, awaitPromise=True,
                                returnByValue=True, userGesture=True)
        if "exceptionDetails" in reply:
            raise RuntimeError(thrown(reply["exceptionDetails"]))
        return reply["result"].get("value")

    async def wait(self, expression, what=None, timeout=15):
        """Attend que `expression` devienne vraie."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                if await self.js(f"!!({expression})"):
                    return
            except RuntimeError:
                pass  # page en cours de chargement
            await asyncio.sleep(0.05)
        raise AssertionError(f"waited {timeout} s in vain for: {what or expression}")

    async def wait_views(self, expected, timeout=40):
        """Attend que les vues s'affichent dans cet ordre ; echoue a la premiere intruse."""
        deadline = time.monotonic() + timeout
        while True:
            seen = await self.js("probe.views.map((v) => v[1])")
            on_track = seen[:len(expected)] == expected[:len(seen)]
            if on_track and len(seen) >= len(expected):
                return
            assert on_track and time.monotonic() < deadline, \
                f"expected views {expected} in this order, saw {seen}"
            await asyncio.sleep(0.1)

    # --- Navigation ---------------------------------------------------------

    def path(self, view):
        return f"/{self.dashboard}/{self._views[view].get('path', view)}"

    async def navigate(self, path):
        """Change de page comme un clic sur un lien de Home Assistant."""
        await self.js(f"probe.navigate({json.dumps(path)})")

    async def show(self, view):
        """Va a une autre vue du tableau de bord, comme un clic sur son onglet."""
        await self.navigate(self.path(view))
        await self.wait(f"probe.view() === {view}", f"view {view} on screen")

    async def edit(self, enabled):
        """Entre en mode edition, ou en sort."""
        value = "true" if enabled else "false"
        await self.js(f"probe.root().lovelace.setEditMode({value})")
        await self.wait(f"probe.root().lovelace.editMode === {value}")
        await asyncio.sleep(0.5)

    async def slow_network(self, seconds):
        """Retient `seconds` chaque fichier demande a partir de maintenant.

        Simuler une latence bloquerait aussi les autres pages, qui partagent le cache."""
        self._latency = seconds
        await self.send("Network.enable")
        await self.send("Network.setCacheDisabled", cacheDisabled=True)
        await self.send("Fetch.enable")

    async def jump(self, where):
        """Place la page « top » ou « bottom », comme avec la barre de defilement."""
        top = {"top": 0, "bottom": 1e6}[where]
        await self.js(f"scrollTo({{ top: {top}, behavior: 'instant' }})")

    # --- Gestes de l'utilisateur --------------------------------------------

    async def click(self, x=600, y=300):
        await self.send("Input.dispatchMouseEvent", type="mouseMoved", x=x, y=y)
        for kind in ("mousePressed", "mouseReleased"):
            await self.send("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left",
                            clickCount=1)

    async def click_on(self, element):
        """Clique sur un element, donne par une expression JavaScript, une fois immobile."""
        spot, before = await self.js(f"probe.center({element})"), None
        while spot != before:
            await asyncio.sleep(0.15)
            spot, before = await self.js(f"probe.center({element})"), spot
        await self.click(*spot)

    async def wheel(self, delta, x=600, y=300):
        before = await self.js("probe.lastInput")
        await self.send("Input.dispatchMouseEvent", type="mouseWheel", x=x, y=y,
                        deltaX=0, deltaY=delta)
        await self.wait(f"probe.lastInput > {before}", "the page to see the wheel", 5)

    async def press(self, key, code, **options):
        """Touche du clavier ; `code` est son code virtuel Windows."""
        for kind in ("keyDown", "keyUp"):
            await self.send("Input.dispatchKeyEvent", type=kind, key=key, code=key,
                            windowsVirtualKeyCode=code, **options)

    async def touch(self, kind, x=600, y=300):
        """`kind` : touchStart, touchMove ou touchEnd."""
        points = [] if kind == "touchEnd" else [{"x": x, "y": y}]
        await self.send("Input.dispatchTouchEvent", type=kind, touchPoints=points)

    # --- Mesures ------------------------------------------------------------

    async def now(self):
        return await self.js("performance.now()")

    async def frames(self, since=0):
        """Ce qui etait affiche a chaque image."""
        return [Frame(*f) for f in await self.js(f"probe.frames.filter((f) => f[0] >= {since})")]

    async def writes(self, since=0):
        """Positions ecrites par le plugin, tous elements confondus."""
        return [Write(*w) for w in await self.js(f"probe.writes.filter((w) => w[0] >= {since})")]

    async def stays(self):
        """Passages successifs sur les vues, dans l'ordre d'affichage."""
        frames = await self.frames()
        return [Stay(list(run)) for _, run in groupby(frames, lambda f: f.view)]

    async def next_move(self, timeout=8):
        """Reprise du defilement apres le dernier geste : (delai en ms, « up » ou « down »)."""
        since = await self.js("probe.lastInput")
        await self.wait(f"probe.writes.filter((w) => w[0] > {since}).length > 10",
                        "scrolling to resume", timeout)
        writes = await self.writes(since=since)
        return writes[0].t - since, "down" if writes[-1].position > writes[0].position else "up"

    async def scrolls(self, seconds):
        """Le plugin fait-il defiler quoi que ce soit pendant ce temps ?"""
        start = await self.now()
        await asyncio.sleep(seconds)
        return bool(await self.writes(since=start))
