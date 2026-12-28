"""Place occupee par la carte et barre de defilement."""
import asyncio

from harness import Skip, kiosk, sections, short, tall, test, tile

SLOW = {"speed": 3, "easing": False, "pause": 800, "pauseOnInteraction": 1500}
TILES = [tile(f"light.{letter}") for letter in "abcd"]


async def card_box(page):
    """Largeur et hauteur de la carte a l'ecran, et son texte."""
    return await page.js("""(() => {
      const card = probe.find("kiosk-autoscroll-card");
      const { width, height } = card.getBoundingClientRect();
      return { width, height, text: card.textContent };
    })()""")


@test
async def card_leaves_no_gap_in_a_sections_view(t):
    card = kiosk(speed=1)
    layouts = {
        "without": TILES,
        "first": [card, *TILES],
        "second": [*TILES[:1], card, *TILES[1:]],
        "last": [*TILES, card],
    }
    page = await t.open([sections(name, *cards) for name, cards in layouts.items()])
    places = {}
    for view, name in enumerate(layouts):
        await page.show(view)
        await page.wait("probe.all('hui-tile-card').length === 4", "the tiles")
        await asyncio.sleep(0.8)
        places[name] = await page.js("""(() => {
          const grid = probe.find("hui-grid-section").shadowRoot.querySelector(".container");
          const origin = grid.getBoundingClientRect();
          const place = (el) => {
            const { x, y, width, height } = el.getBoundingClientRect();
            return [x - origin.x, y - origin.y, width, height].map(Math.round);
          };
          return [place(grid), ...probe.all("hui-tile-card", grid).map(place)];
        })()""")
    for name in ("first", "second", "last"):
        assert places[name] == places["without"], \
            f"card in {name} place: {places[name]} instead of {places['without']}"


@test
async def card_only_shows_in_edit_mode_where_nothing_scrolls(t):
    page = await t.open([tall("a", kiosk(**SLOW))])
    await page.wait("scrollY > 5")
    box = await card_box(page)
    assert box["width"] == box["height"] == 0 and not box["text"], f"visible: {box}"
    assert await page.js("probe.find('kiosk-autoscroll-card').getCardSize()") == 0

    await page.edit(True)
    box = await card_box(page)
    assert box["height"] > 40 and "Kiosk" in box["text"], f"no box in edit mode: {box}"
    await asyncio.sleep(0.6)
    assert not await page.scrolls(1.5), "scrolls in edit mode"

    await page.edit(False)
    box = await card_box(page)
    assert box["width"] == box["height"] == 0, f"still visible after edit mode: {box}"
    await asyncio.sleep(0.8)
    assert await page.scrolls(1), "does not scroll again after edit mode"


@test
async def scrollbar_comes_back_when_it_should(t):
    page = await t.open([
        tall("a", kiosk(hideScrollbar=True, rotateViews=True, **SLOW)),
        tall("b", kiosk(**SLOW)), tall("c")])
    await page.wait("scrollY > 5")
    assert await page.js("probe.scrollbar()") == 0, "still on screen with hideScrollbar"

    async def check(shown, where):
        await page.wait("probe.max() > 0", "a page to scroll")
        await asyncio.sleep(1.2)
        marked = await page.js("document.documentElement.hasAttribute('data-kiosk-noscrollbar')")
        assert marked != shown, f"scrollbar {'hidden' if marked else 'shown'} {where}"

    await page.show(1)
    await check(True, "on a view whose card does not hide it")
    await page.show(0)
    await check(False, "back on the view that hides it")
    await page.edit(True)
    await check(True, "in edit mode")
    await page.edit(False)
    await check(False, "after edit mode")
    await page.show(2)
    await check(False, "on a view without a card, in rotation")


@test
async def scrollbar_does_not_flash_between_views_that_hide_it(t):
    page = await t.open([tall(name, kiosk(hideScrollbar=True, **SLOW)) for name in "abc"])
    if not await page.js("probe.systemScrollbar()"):
        raise Skip("scrollbars take no space on this system")
    await page.wait("scrollY > 5")
    await page.js("probe.watchScrollbar()")
    for view in (1, 2, 0, 1):
        await page.show(view)
        await asyncio.sleep(0.7)
    widths = set(await page.js("probe.scrollbars"))
    assert widths == {0}, f"scrollbar widths on screen: {sorted(widths)}"


@test
async def two_cards_on_a_view_are_reported_in_edit_mode(t):
    page = await t.open([short("a", kiosk(language="en"), kiosk(language="en"))])
    await page.edit(True)
    text = (await card_box(page))["text"]
    assert "only one is used" in text, f"no warning: {text}"
