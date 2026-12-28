"""Navigateur Chromium invisible, pilote par le protocole DevTools."""
import asyncio
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import aiohttp

FLAGS = [
    "--headless=new",
    "--remote-debugging-port=0",
    "--window-size=1000,600",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-extensions",
    "--disable-sync",
    "--disable-background-networking",
    "--disable-component-update",
    # Une fenetre sans le focus doit garder sa cadence d'affichage normale.
    "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding",
    "--disable-backgrounding-occluded-windows",
    "--disable-features=CalculateNativeWinOcclusion,msEdgeFirstRunExperience",
]


def find_browser():
    """Edge, Chrome ou Chromium installe sur ce poste, sinon None."""
    folders = [os.environ.get(k) for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
    places = [
        Path(folder, name) for folder in folders if folder
        for name in ("Microsoft/Edge/Application/msedge.exe",
                     "Google/Chrome/Application/chrome.exe")
    ] + [
        Path("/Applications", f"{name}.app", "Contents/MacOS", name)
        for name in ("Google Chrome", "Microsoft Edge", "Chromium")
    ]
    commands = ["google-chrome", "chromium", "chromium-browser", "microsoft-edge", "msedge"]
    installed = [str(p) for p in places if p.is_file()] + [shutil.which(c) for c in commands]
    return next(filter(None, installed), None)


class Connection:
    """Echanges avec une cible DevTools (le navigateur ou une page)."""

    def __init__(self, socket):
        self._socket = socket
        self._pending = {}
        self._count = 0
        self._reader = asyncio.create_task(self._read())

    async def _read(self):
        async for frame in self._socket:
            message = json.loads(frame.data)
            if "id" in message:
                future = self._pending.pop(message["id"], None)
                if future and not future.done():
                    future.set_result(message)
            else:
                self.on_event(message["method"], message["params"])
        for future in self._pending.values():
            if not future.done():
                future.set_exception(ConnectionError("The browser closed the connection."))

    def on_event(self, method, params):
        """A redefinir pour suivre les evenements."""

    async def send(self, method, **params):
        self._count += 1
        future = self._pending[self._count] = asyncio.get_running_loop().create_future()
        await self._socket.send_json({"id": self._count, "method": method, "params": params})
        reply = await asyncio.wait_for(future, 30)
        if "error" in reply:
            raise RuntimeError(f"{method}: {reply['error']['message']}")
        return reply["result"]

    async def disconnect(self):
        await self._socket.close()
        await self._reader


class Browser:
    """Un seul navigateur pour tous les tests, avec un profil temporaire."""

    def __init__(self, path):
        self._path = path
        # Charger l'interface occupe tout un coeur ; un test, lui, attend surtout
        self.loading = asyncio.Semaphore(max(2, (os.cpu_count() or 4) // 2))

    async def __aenter__(self):
        self._profile = Path(tempfile.mkdtemp(prefix="kiosk-tests-"))
        self._http = aiohttp.ClientSession()
        self._control = None
        self._process = subprocess.Popen(
            [self._path, *FLAGS, f"--user-data-dir={self._profile}", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            self._address, target = await self._devtools_address()
            self._control = Connection(await self._connect(target))
            self.version = (await self._control.send("Browser.getVersion"))["product"]
        except BaseException:
            await self.__aexit__()
            raise
        return self

    async def _devtools_address(self):
        """Port et chemin, que le navigateur ecrit dans son profil une fois pret."""
        file = self._profile / "DevToolsActivePort"
        for _ in range(300):
            try:
                lines = file.read_text().split()
            except OSError:  # pas encore la, ou verrouille pendant que le navigateur l'ecrit
                lines = []
            if len(lines) == 2:
                return f"ws://127.0.0.1:{lines[0]}", lines[1]
            await asyncio.sleep(0.1)
        raise SystemExit(f"The browser did not start: {self._path}")

    async def _connect(self, target):
        return await self._http.ws_connect(self._address + target, max_msg_size=0)

    async def open(self, page_class):
        """Ouvre une page dans sa propre fenetre : des onglets d'une meme fenetre
        tournent a quelques images par seconde et faussent toutes les durees."""
        target = await self._control.send("Target.createTarget", url="about:blank", newWindow=True)
        identifier = target["targetId"]
        page = page_class(await self._connect(f"/devtools/page/{identifier}"))
        page.identifier = identifier
        return page

    async def close(self, page):
        await self._control.send("Target.closeTarget", targetId=page.identifier)
        await page.disconnect()

    async def __aexit__(self, *_):
        if self._control:
            try:
                await self._control.send("Browser.close")
                await self._control.disconnect()
            except (ConnectionError, asyncio.TimeoutError):
                pass
        await self._http.close()
        try:
            await asyncio.to_thread(self._process.wait, 10)
        except subprocess.TimeoutExpired:
            self._process.kill()
        for _ in range(60):  # Windows garde un instant les fichiers du profil ouverts
            shutil.rmtree(self._profile, ignore_errors=True)
            if not self._profile.exists():
                break
            await asyncio.sleep(0.25)
