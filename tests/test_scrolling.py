"""Defilement d'une vue : vitesse, pauses et gestes de l'utilisateur."""
import asyncio

from harness import kiosk, longest, short, tall, test

PAUSE = 800
FAST = {"speed": 60, "easing": False, "pause": PAUSE, "pauseOnInteraction": 1500}
SLOW = {**FAST, "speed": 3}  # 100 px par seconde


async def going_up(t):
    """Page que le plugin est en train de faire remonter."""
    page = await t.open([tall("a", kiosk(**SLOW))])
    await page.wait("scrollY > 5")
    await page.jump("bottom")
    await page.wait("scrollY < probe.max() - 30", "the way back up")
    return page


def speed(frames, start, end):
    """Vitesse moyenne en px/s entre deux positions atteintes a la descente."""
    a = next(f for f in frames if f.y >= start)
    b = next(f for f in frames if f.y >= end)
    return (b.y - a.y) / (b.t - a.t) * 1000


@test
async def goes_down_then_up_with_a_pause_at_both_ends(t):
    page = await t.open([tall("a", kiosk(**FAST))])
    await page.wait("probe.atBottom()", "the bottom of the view")
    first = await page.now()
    await page.wait("scrollY === 0", "the way back to the top", 6)
    await page.wait("probe.atBottom()", "the bottom again", 6)
    await page.wait("scrollY < probe.max() - 30", "the way back up", 6)
    frames = await page.frames(since=first)
    top = longest(frames, lambda f: f.y == 0)
    bottom = longest([f for f in frames if f.t > top[1]], lambda f: f.at_bottom)
    for name, (start, end) in (("top", top), ("bottom", bottom)):
        assert PAUSE - 50 < end - start < PAUSE + 400, \
            f"stayed {end - start:.0f} ms at the {name}, not {PAUSE}"


@test
async def speed_follows_the_setting(t):
    speeds = [0.4, 3]
    page = await t.open([tall(f"v{n}", kiosk(**{**FAST, "speed": value}))
                         for n, value in enumerate(speeds)])
    for view, value in enumerate(speeds):
        await page.show(view)
        await page.wait("scrollY > 2")
        start = await page.now()
        await asyncio.sleep(3)
        frames = await page.frames(since=start)
        measured = (frames[-1].y - frames[0].y) / (frames[-1].t - frames[0].t) * 1000
        expected = value / 30 * 1000
        assert abs(measured / expected - 1) < 0.1, \
            f"speed {value}: {measured:.1f} px/s instead of {expected:.1f}"


@test
async def dense_screens_get_finer_steps(t):
    page = await t.open([tall("a", kiosk(**{**FAST, "speed": 1}))], scale=2)
    await page.wait("probe.writes.length > 60", "scrolling")
    fractions = {write.position % 1 for write in await page.writes()}
    assert {0.5} <= fractions <= {0, 0.5}, f"fractions of a pixel written: {sorted(fractions)}"


@test
async def theme_with_smooth_scrolling_changes_nothing(t):
    page = await t.open([tall("a", kiosk(**{**FAST, "speed": 30}))])
    await page.js("document.documentElement.style.scrollBehavior = 'smooth'")
    await page.wait("scrollY > 850")
    measured = speed(await page.frames(), 100, 800)
    assert 850 < measured < 1150, f"scrolls at {measured:.0f} px/s instead of 1000"


@test
async def easing_slows_down_near_the_end(t):
    page = await t.open([tall("a", kiosk(speed=20, pause=PAUSE))])
    await page.wait("probe.atBottom()", "the bottom of the view")
    frames = await page.frames()
    bottom = frames[-1].max
    ratio = speed(frames, bottom - 70, bottom - 30) / speed(frames, bottom - 700, bottom - 300)
    assert ratio < 0.65, f"runs at {ratio:.0%} of its speed close to the bottom"


@test
async def duration_is_the_time_of_one_way(t):
    options = {"mode": "duration", "duration": 4, "pause": 500}
    page = await t.open([tall(f"v{count}", kiosk(**options), count=count) for count in (8, 24)])
    for view in (0, 1):
        await page.show(view)
        await page.wait("scrollY > 100")
        since = await page.now()
        await page.jump("bottom")  # la remontee : tout le contenu est alors charge
        await page.wait("probe.atBottom()", "the bottom of the view")
        await page.wait("scrollY === 0", "the way back to the top")
        frames = await page.frames(since=since)
        start = max(f.t for f in frames if f.at_bottom)
        measured = frames[-1].t - start
        assert 3700 < measured < 4500, \
            f"took {measured:.0f} ms for {frames[0].max:.0f} px, not 4000"


@test
async def duration_mode_keeps_its_pace_after_an_interaction(t):
    # Jusqu'a la 2.5.4, la page rattrapait en une image le temps passe en pause.
    page = await t.open([tall("a", kiosk(mode="duration", duration=8, pauseOnInteraction=1500))])
    await page.wait("scrollY > 400")
    await page.click()
    since = await page.js("probe.lastInput")
    await page.next_move()
    await asyncio.sleep(1)
    frames = await page.frames()
    before = [f for f in frames if f.t < since and f.y > 100]
    after = [f for f in frames if f.t > since and f.y > before[-1].y + 5]
    pace = [(run[-1].y - run[0].y) / (run[-1].t - run[0].t) * 1000 for run in (before, after)]
    assert abs(pace[1] / pace[0] - 1) < 0.25, \
        f"went from {pace[0]:.0f} to {pace[1]:.0f} px/s after the interaction"


@test
async def horizontal_axis(t):
    page = await t.open([tall("a", kiosk(axis="horizontal", **FAST))])
    await page.js("""(() => {
      const wide = document.createElement("div");
      wide.style.cssText = "position:absolute;top:0;left:0;width:4000px;height:1px";
      document.body.append(wide);
    })()""")
    end = "document.scrollingElement.scrollWidth - document.scrollingElement.clientWidth"
    await page.wait(f"scrollX > 100 && scrollX >= {end} - 1", "the right end")
    await page.wait("scrollX < 1500", "the way back to the left")
    assert await page.js("scrollY") == 0, "moved up or down too"


@test
async def interaction_pauses_then_scrolling_resumes_the_same_way(t):
    page = await going_up(t)
    await page.click()
    delay, direction = await page.next_move()
    assert 1450 < delay < 2200, f"resumed after {delay:.0f} ms, not 1500"
    assert direction == "up", "was going up, resumed down"


@test
async def wheel_and_keyboard_pause_too(t):
    page = await t.open([tall("a", kiosk(**SLOW))])
    await page.wait("scrollY > 5")
    gestures = {"wheel": lambda: page.wheel(40), "keyboard": lambda: page.press("ArrowDown", 40)}
    for name, act in gestures.items():
        await act()
        delay, _ = await page.next_move()
        assert 1450 < delay < 2200, f"{name}: resumed after {delay:.0f} ms, not 1500"


@test
async def closing_a_dialog_keeps_the_pause_and_the_direction(t):
    # Home Assistant ferme ses dialogues par un retour en arriere : jusqu'a la 2.5.4, le
    # plugin y voyait un changement de page et repartait aussitot vers le bas.
    page = await going_up(t)
    await page.js("""document.querySelector("home-assistant").dispatchEvent(
      new CustomEvent("hass-more-info", { detail: { entityId: "light.a" } }))""")
    button = """probe.all("ha-icon-button", probe.find("ha-more-info-dialog")).find((el) =>
      el.matches("[data-dialog=close], [slot=headerNavigationIcon], [slot=navigationIcon]")
      && el.getBoundingClientRect().width)"""
    await page.wait(button, "the dialog")
    await page.click_on(button)
    await page.wait("probe.backs.length", "the step back that closes the dialog", 5)
    delay, direction = await page.next_move()
    assert 1450 < delay < 2200, f"resumed after {delay:.0f} ms, not 1500"
    assert direction == "up", "was going up, resumed down"


@test
async def waits_while_a_finger_is_on_the_screen(t):
    page = await t.open([tall("a", kiosk(**SLOW))])
    await page.wait("scrollY > 5")
    await page.touch("touchStart")
    start = await page.js("probe.lastInput")
    for step in range(13):  # 2,6 s, bien plus que pauseOnInteraction
        await asyncio.sleep(0.2)
        await page.touch("touchMove", x=600 + step % 2 * 3)
    assert not await page.writes(since=start), "scrolls under the finger"
    await page.touch("touchEnd")
    delay, _ = await page.next_move()
    assert 1450 < delay < 2200, f"resumed {delay:.0f} ms after the finger left, not 1500"


@test
async def setting_the_clock_back_does_not_extend_a_pause(t):
    page = await t.open([tall("a", kiosk(**FAST))])
    await page.wait("probe.atBottom()", "the bottom of the view")
    await page.js("(() => { const real = Date.now; Date.now = () => real() - 3600000; })()")
    await page.wait("scrollY < probe.max() - 50", "the way back up", 5)


@test
async def keeps_its_direction_when_the_card_is_moved(t):
    page = await going_up(t)
    # Home Assistant detache puis rattache les cartes quand le nombre de colonnes change
    await page.js("""(() => {
      const card = probe.find("kiosk-autoscroll-card");
      const parent = card.parentNode;
      card.remove();
      parent.append(card);
    })()""")
    start = await page.now()
    await asyncio.sleep(1.5)
    positions = [write.position for write in await page.writes(since=start)]
    assert positions, "stopped scrolling"
    assert positions == sorted(positions, reverse=True), "was going up, then went down"


@test
async def starts_soon_after_moving_to_another_view(t):
    page = await t.open([tall(name, kiosk(**{**SLOW, "pause": 4000})) for name in "abc"])
    await page.wait("scrollY > 5")
    for view in (1, 2):
        await page.jump("bottom")  # la vue quittee, en bas, reste un instant a l'ecran
        await page.show(view)
        await page.wait("scrollY > 5 && scrollY < 200", f"view {view} to scroll", 3)


@test
async def side_menu_never_scrolls(t):
    for _ in range(12):
        t.server.add_dashboard([short("x")])  # une ligne de plus dans le menu
    page = await t.open([short("a", kiosk(**SLOW))], height=400)
    await page.wait("""probe.all("*", probe.find("ha-sidebar")).some((el) =>
      el.scrollHeight - el.clientHeight > 50 && getComputedStyle(el).overflowY === "auto")""",
                    "a side menu too long for the window")
    assert not await page.scrolls(2.5), \
        f"scrolls {({write.element for write in await page.writes()})}"


@test
async def large_scrolling_area_is_used_when_the_page_does_not_scroll(t):
    page = await t.open([short("a", kiosk(**SLOW))])
    await asyncio.sleep(0.5)
    # Elle apparait apres coup : la 2.5.2 mettait alors 5 s a la trouver
    await page.js("""(() => {
      const area = document.createElement("section");
      area.style.cssText = "position:fixed;inset:100px 0 0 0;overflow:auto";
      area.innerHTML = "<div style='height:3000px'></div>";
      probe.find("hui-view").append(area);
    })()""")
    await page.wait("probe.writes.length > 20", "the area to scroll", 3)
    elements = {write.element for write in await page.writes()}
    assert elements == {"section"}, f"scrolled {elements}"
