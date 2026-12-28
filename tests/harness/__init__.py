"""Socle des tests : voir tests/README.md."""
import json

from .dashboards import kiosk, sections, short, tall, text, tile
from .page import Page, longest

__all__ = ["TESTS", "Context", "Skip", "kiosk", "longest", "sections", "short", "tall", "test",
           "text", "tile"]

TESTS = []


def test(function):
    """Enregistre un test : `async def nom_affiche_dans_le_bilan(t)`."""
    TESTS.append(function)
    return function


class Skip(Exception):
    """A lever quand un test n'a pas de sens sur ce poste."""


class Context:
    """Ce que recoit chaque test : le faux serveur, et de quoi ouvrir des pages."""

    def __init__(self, server, browser):
        self.server = server
        self._browser = browser
        self.pages = []

    async def open(self, views, width=1000, height=600, scale=1):
        """Ouvre un nouveau tableau de bord compose de `views`, et attend sa carte."""
        dashboard = self.server.add_dashboard(views)
        async with self._browser.loading:
            page = await self._browser.open(Page)
            self.pages.append(page)
            await page.load(self.server.url, dashboard, views, width, height, scale)
            await page.wait("probe.view() !== null", "the dashboard", 40)
            if "kiosk-autoscroll-card" in json.dumps(views[0]):
                await page.wait("probe.find('kiosk-autoscroll-card')", "the kiosk card", 20)
        return page

    async def close(self):
        for page in self.pages:
            await self._browser.close(page)
