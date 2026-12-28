"""Rotation des vues (`rotateViews`)."""
import asyncio

from harness import Skip, kiosk, sections, short, tall, test, text

PAUSE = 800
FAST = {"speed": 60, "easing": False, "pause": PAUSE, "pauseOnInteraction": 1500}
SLOW = {**FAST, "speed": 3}  # 100 px par seconde
TWO_SECONDS = {"mode": "duration", "duration": 2, "pause": 500}


def rotating(**options):
    return kiosk(rotateViews=True, **options)


@test
async def every_view_scrolls_with_a_pause_at_both_ends(t):
    # Home Assistant n'affiche la nouvelle vue que quelques images apres l'URL : jusqu'a
    # la 2.5.4, le plugin voyait encore l'ancienne, en bas, et sautait la suivante.
    page = await t.open([tall("a", rotating(**FAST)), tall("b"), tall("c"), tall("d")])
    await page.wait_views([0, 1, 2, 3, 0])
    stays = (await page.stays())[:4]
    for stay in stays:
        assert stay.bottom_ms is not None, f"not at the bottom: {stay}"
        assert PAUSE - 50 < stay.bottom_ms < PAUSE + 400, \
            f"stayed {stay.bottom_ms:.0f} ms at the bottom of view {stay.view}, not {PAUSE}"
    for stay in stays[1:]:
        # Une seconde de plus si le contenu de la vue n'etait pas pret a la fin de la pause
        assert PAUSE - 200 < stay.top_ms < PAUSE + 1400, \
            f"stayed {stay.top_ms:.0f} ms at the top of view {stay.view}, not {PAUSE}"


@test
async def no_view_is_skipped_on_a_slow_device(t):
    page = await t.open([tall("a", rotating(**FAST)), tall("b"), tall("c")])
    # Chaque changement de vue fige la page plus longtemps que la pause
    await page.js("""window.addEventListener("location-changed", () => setTimeout(() => {
      const end = performance.now() + %d;
      while (performance.now() < end);
    }))""" % (PAUSE + 300))
    await page.wait_views([0, 1, 2, 0])
    for stay in (await page.stays())[:3]:
        assert stay.bottom_ms is not None, f"not at the bottom: {stay}"


@test
async def subviews_and_hidden_views_are_left_out(t):
    page = await t.open([
        tall("a", rotating(**FAST)),
        tall("b", subview=True),
        tall("c", visible=False),
        tall("d", visible=[{"user": "someone-else"}]),
        tall("e", visible=[{"user": "u1"}]),
    ])
    await page.wait_views([0, 4, 0])


@test
async def goes_back_up_when_there_is_no_other_view(t):
    page = await t.open([tall("a", rotating(**FAST)), tall("b", subview=True)])
    await page.wait("probe.atBottom()", "the bottom of the view")
    await page.wait("scrollY < probe.max() - 100", "the way back up", 5)
    assert await page.js("probe.view()") == 0


@test
async def view_paths_may_hold_accents_and_spaces(t):
    page = await t.open([tall("a", rotating(**FAST)), tall("été"), tall("vue 2"), tall("d")])
    await page.wait_views([0, 1, 2, 3, 0])


@test
async def views_without_a_path_are_found_by_their_position(t):
    views = [tall("a", rotating(**FAST)), tall("b"), tall("c")]
    for view in views:
        del view["path"]
    page = await t.open(views)
    await page.wait_views([0, 1, 2, 0])


@test
async def short_views_stay_five_seconds_at_least(t):
    page = await t.open([short("a", rotating(pause=1000)), short("b"), short("c")])
    await page.wait_views([0, 1, 2])
    stay = (await page.stays())[1]
    assert 4800 < stay.ms < 7500, f"stayed {stay.ms:.0f} ms, not 5000"


@test
async def short_views_stay_twice_a_longer_pause(t):
    page = await t.open([short("a", rotating(pause=3500)), short("b"), short("c")])
    await page.wait_views([0, 1, 2])
    stay = (await page.stays())[1]
    assert 6800 < stay.ms < 9500, f"stayed {stay.ms:.0f} ms, not 7000"


@test
async def short_views_stay_for_the_duration_in_duration_mode(t):
    page = await t.open([short("a", rotating(**TWO_SECONDS)), short("b"), short("c")])
    await page.wait_views([0, 1, 2, 0])
    for stay in (await page.stays())[1:3]:
        assert 1800 < stay.ms < 3500, f"stayed {stay.ms:.0f} ms on view {stay.view}, not 2000"


@test
async def view_whose_cards_load_slowly_is_waited_for(t):
    # Home Assistant telecharge les types de vue et de carte a leur premier affichage :
    # jusqu'a la 2.5.5, une vue encore vide passait pour une vue courte et etait quittee.
    page = await t.open([
        tall("a", rotating(**{**TWO_SECONDS, "pause": 1000})),
        sections("b", *(text(f"b {n}") for n in range(12))),
        tall("c"),
    ])
    await page.slow_network(3.5)
    await page.wait_views([0, 1, 2])
    stay = (await page.stays())[1]
    assert stay.bottom_ms is not None, f"not at the bottom: {stay}"
    frames = [f for f in await page.frames() if f.view == 1]
    shown = next(f.t for f in frames if f.max > 100)
    moved = next(f.t for f in frames if f.y > 1)
    assert shown - frames[0].t > 2500, "the view was not slow: nothing is tested"
    assert 600 < moved - shown < 1700, \
        f"scrolled {moved - shown:.0f} ms after its content came, not after a pause of 1000"


@test
async def short_view_with_a_slow_picture_is_shown_for_its_full_time(t):
    def picture(size):
        return {"type": "picture", "image": f"/static/icons/favicon-{size}x{size}.png"}

    page = await t.open([
        short("a", rotating(**TWO_SECONDS), picture(192)),  # charge aussi le type de carte
        {"title": "b", "path": "b", "cards": [picture(384)]},
        short("c"),
    ], height=900)
    await page.slow_network(3.5)
    await page.wait_views([0, 1, 2])
    file = "performance.getEntriesByType('resource').find((e) => e.name.includes('384x384'))"
    await page.wait(file, "the picture")
    shown_for = await page.js(f"probe.views[2][0] - {file}.responseEnd")
    assert 1800 < shown_for < 3500, f"left {shown_for:.0f} ms after its picture came, not 2000"


@test
async def view_that_is_still_growing_is_waited_for(t):
    # Sur un appareil lent, les cartes d'une vue se remplissent l'une apres l'autre
    cards = [text(f"b {n}", delay=n * 1.2) for n in range(4)]
    page = await t.open([
        short("a", rotating(**TWO_SECONDS)),
        {"title": "b", "path": "b", "cards": cards},
        short("c"),
    ], width=400, height=1200)  # une seule colonne
    await page.wait_views([0, 1, 2])
    stay = (await page.stays())[1]
    assert 5300 < stay.ms < 7800, f"stayed {stay.ms:.0f} ms, not 3600 plus 2000"


@test
async def view_that_never_loads_does_not_stop_the_rotation(t):
    # Une vue generee par une strategie reste sans aucun element jusqu'a son arrivee
    generated = {"title": "b", "path": "b", "strategy": {"type": "original-states"}}
    page = await t.open([short("a", rotating(**TWO_SECONDS)), generated])
    await page.slow_network(1000)
    await page.wait_views([0, 1, 0])
    stay = (await page.stays())[1]
    assert 20000 < stay.ms < 24000, f"stayed {stay.ms:.0f} ms, not 20000 plus 2000"


@test
async def views_with_nothing_to_load_are_not_waited_for(t):
    off = [{"entity": "light.a", "state": "off"}]
    contents = {
        "no card": [],
        "hidden card": [{"type": "conditional", "conditions": off, "card": text("hidden")}],
        "third-party card": [{"type": "custom:odd-card"}],
    }
    page = await t.open([
        short("a", rotating(**TWO_SECONDS)),
        *({"title": path, "path": path, "cards": cards} for path, cards in contents.items()),
        short("b"),
    ])
    # Une carte tierce peut contenir un element que rien ne definira jamais
    await page.js("""customElements.define("odd-card", class extends HTMLElement {
      constructor() {
        super();
        this.attachShadow({ mode: "open" }).innerHTML = "<hui-never></hui-never>";
      }
      setConfig() {}
    })""")
    await page.wait_views([0, 1, 2, 3, 4])
    for name, stay in zip(contents, (await page.stays())[1:4]):
        assert 1800 < stay.ms < 3500, f"{name}: stayed {stay.ms:.0f} ms, not 2000"


@test
async def entity_is_followed_on_views_without_a_card(t):
    switch = t.server.add_entity("input_boolean.follow", "on")
    page = await t.open([tall("a", rotating(entity=switch, **SLOW)), tall("b")])
    await page.wait("scrollY > 5")
    await page.show(1)
    await page.wait("scrollY > 20", "view 1 to scroll")
    await t.server.set_state(switch, "off")
    await asyncio.sleep(1.3)
    assert not await page.scrolls(1), "still scrolls after the entity was turned off"
    start = await page.now()
    await t.server.set_state(switch, "on")
    await page.wait(f"probe.writes.some((write) => write[0] > {start})",
                    "scrolling to start again with the entity", 4)


@test
async def short_view_waits_while_the_entity_is_off(t):
    switch = t.server.add_entity("input_boolean.short", "off")
    page = await t.open([short("a", rotating(entity=switch, **TWO_SECONDS)), short("b")])
    await asyncio.sleep(3.5)
    assert await page.js("probe.view()") == 0, "moved on although the entity is off"
    start = await page.now()
    await t.server.set_state(switch, "on")
    await page.wait_views([0, 1])
    waited = (await page.js("probe.views[1][0]")) - start
    assert 1800 < waited < 4000, f"moved on {waited:.0f} ms after the entity, not 2000 to 3000"


@test
async def short_view_waits_while_the_screen_is_off(t):
    page = await t.open([short("a", rotating(**{**TWO_SECONDS, "duration": 3})), short("b")])
    # Une fois la vue chargee, pour que son temps d'affichage ait commence
    await page.wait("""probe.all("hui-markdown-card").length === 2
      && probe.all("hui-markdown-card").every((card) => card.offsetHeight > 100)""", "the cards")
    await asyncio.sleep(1)
    turn = """(() => {
      Object.defineProperty(document, "hidden", { configurable: true, get: () => %s });
      document.dispatchEvent(new Event("visibilitychange"));
    })()"""
    await page.js(turn % "true")
    await asyncio.sleep(3.5)
    assert await page.js("probe.view()") == 0, "moved on while the screen was off"
    start = await page.now()
    await page.js(turn % "false")
    await page.wait_views([0, 1])
    waited = (await page.js("probe.views[1][0]")) - start
    assert 2800 < waited < 4500, f"moved on {waited:.0f} ms after the screen, not 3000"


@test
async def large_card_is_not_taken_for_the_page(t):
    # Haute de la moitie de l'ecran, elle defile a l'interieur
    large = {**text("list", 60), "grid_options": {"rows": 6}}
    page = await t.open([
        tall("a", rotating(**SLOW)),
        sections("b", large, *(text(f"b {n}") for n in range(12))),
    ])
    await page.wait("scrollY > 5")
    await page.show(1)
    start = await page.now()
    await asyncio.sleep(6.5)  # le conteneur de la page est reverifie toutes les 5 s
    elements = {write.element for write in await page.writes(since=start)}
    assert elements == {"html"}, f"scrolled {elements} instead of the page alone"


@test
async def choosing_a_view_by_hand_is_respected(t):
    page = await t.open([tall("a", rotating(**SLOW)), tall("b"), tall("c"), tall("d")])
    await page.wait("scrollY > 5")
    await page.jump("bottom")
    await page.wait("probe.atBottom()", "the bottom of the view")
    await page.show(3)
    await asyncio.sleep(PAUSE / 1000 + 0.4)
    assert await page.js("probe.view()") == 3, "left the view that was just chosen"


@test
async def scrolling_up_during_the_pause_delays_the_next_view(t):
    page = await t.open([tall("a", rotating(**{**FAST, "pause": 2000})), tall("b")])
    await page.wait("probe.atBottom()", "the bottom of the view")
    await page.wheel(-600)
    await page.wait("scrollY < probe.max() - 300", "the wheel to scroll up", 2)
    since = await page.now()
    await page.wait_views([0, 1])
    again = [f for f in await page.frames(since=since) if f.view == 0 and f.at_bottom]
    assert again, "moved on before reaching the bottom again"


@test
async def card_of_the_displayed_view_comes_first(t):
    page = await t.open([
        tall("a", rotating(**FAST)), tall("b", rotating(**SLOW)), tall("c")])
    await page.wait_views([0, 1])
    await page.wait("scrollY > 20", "view 1 to scroll")
    start = await page.now()
    await asyncio.sleep(1)
    writes = await page.writes(since=start)
    speed = (writes[-1].position - writes[0].position) / (writes[-1].t - writes[0].t) * 1000
    assert 80 < speed < 120, f"scrolls at {speed:.0f} px/s, not at the 100 px/s of its own card"


@test
async def rotation_stops_once_its_card_is_deleted(t):
    page = await t.open([tall("a", rotating(**SLOW)), tall("b")])
    await page.wait("scrollY > 5")
    await page.show(1)
    await page.wait("scrollY > 20", "view 1 to scroll")
    await page.js("""(async () => {
      const { config, saveConfig } = probe.root().lovelace;
      const [first, ...others] = structuredClone(config).views;
      await saveConfig({ views: [{ ...first, cards: first.cards.slice(1) }, ...others] });
    })()""")
    await asyncio.sleep(2.5)  # la configuration est relue toutes les 2 s
    assert not await page.scrolls(1), "still scrolls although no card is left"


@test
async def disabled_card_stops_the_rotation(t):
    page = await t.open([
        tall("a", rotating(**FAST)), tall("b", kiosk(enabled=False)), tall("c")])
    await page.wait("scrollY > 5")
    await page.show(1)
    await asyncio.sleep(0.3)
    assert not await page.scrolls(2.5), "scrolls a view whose card is disabled"


@test
async def another_dashboard_does_not_scroll(t):
    other = t.server.add_dashboard([tall("x"), tall("y")])
    page = await t.open([tall("a", rotating(**SLOW)), tall("b")])
    await page.wait("scrollY > 5")
    await page.navigate(f"/{other}/x")
    await page.wait(f"probe.root()?.lovelace?.urlPath === '{other}'", "the other dashboard")
    assert not await page.scrolls(3), "scrolls a dashboard without a card"


@test
async def settings_page_does_not_scroll(t):
    # Home Assistant garde l'ancien tableau de bord a l'ecran le temps de charger la
    # page : jusqu'a la 2.5.4, la carte prenait cette page pour la sienne.
    page = await t.open([tall("a", rotating(**SLOW)), tall("b")], height=420)
    await page.wait("scrollY > 5")
    await page.slow_network(0.15)
    await page.navigate("/config")
    await page.wait("!probe.find('kiosk-autoscroll-card')", "the Settings page")
    await asyncio.sleep(0.3)
    assert not await page.scrolls(3), "scrolls the Settings page"


@test
async def hidden_scrollbar_does_not_flash_between_views(t):
    page = await t.open([tall("a", rotating(hideScrollbar=True, **FAST)), tall("b"), tall("c")])
    if not await page.js("probe.systemScrollbar()"):
        raise Skip("scrollbars take no space on this system")
    await page.wait("scrollY > 5")
    await page.js("probe.watchScrollbar()")
    await page.wait_views([0, 1, 2, 0])
    widths = set(await page.js("probe.scrollbars"))
    assert widths == {0}, f"scrollbar widths on screen: {sorted(widths)}"
