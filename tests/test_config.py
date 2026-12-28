"""Options de la carte : valeurs acceptees, valeurs par defaut et conditions."""
import asyncio
import json
from datetime import datetime, timedelta

from harness import kiosk, short, tall, test

FAST = {"speed": 60, "easing": False, "pause": 800, "pauseOnInteraction": 1500}
SLOW = {**FAST, "speed": 3}  # 100 px par seconde


async def check_all(t, cases):
    """`cases` : (options d'une carte, doit-elle faire defiler sa vue ?)."""
    page = await t.open([tall(f"v{n}", kiosk(**SLOW, **options))
                         for n, (options, _) in enumerate(cases)])
    for view, (options, expected) in enumerate(cases):
        await page.show(view)
        await page.wait("probe.max() > 0", "a page to scroll")
        moved = await page.scrolls(1.5)
        assert moved == expected, f"{options}: {'scrolls' if moved else 'does not scroll'}"


@test
async def quoted_numbers_are_read_as_numbers(t):
    # Jusqu'a la 2.5.4, `pause: "800"` figeait la page en bas sans aucun message.
    quoted = {key: str(value) for key, value in FAST.items() if key != "easing"}
    page = await t.open([tall("a", kiosk(easing=False, **quoted))])
    await page.wait("probe.atBottom()", "the bottom of the view")
    await page.wait("scrollY < probe.max() - 50", "the way back up", 5)
    await page.click()
    delay, _ = await page.next_move()
    assert 1450 < delay < 2200, f"resumed after {delay:.0f} ms, not 1500"


@test
async def empty_options_keep_their_default(t):
    names = ["mode", "axis", "speed", "duration", "pause", "pauseOnInteraction", "easing",
             "hideScrollbar", "rotateViews", "entity", "activeHours", "users", "language",
             "enabled"]
    page = await t.open([tall("a", kiosk(**dict.fromkeys(names)))])
    await page.wait("scrollY > 2")
    start = await page.now()
    await asyncio.sleep(2)
    frames = await page.frames(since=start)
    speed = (frames[-1].y - frames[0].y) / (frames[-1].t - frames[0].t) * 1000
    assert 28 < speed < 38, f"scrolls at {speed:.0f} px/s, not at the default 33"


@test
async def users_can_be_names_ids_or_people(t):
    await check_all(t, [
        ({"users": []}, True),  # laisse par l'editeur jusqu'a la 2.5.4
        ({"users": ["Kiosk"]}, True),
        ({"users": ["u1"]}, True),
        ({"users": "person.other, person.kiosk"}, True),
        ({"users": ["person.other"]}, False),
        ({"users": "Somebody"}, False),
    ])


@test
async def active_hours_may_cross_midnight(t):
    def hours(start, end):
        now = datetime.now()
        return {"activeHours": "-".join(
            f"{now + timedelta(hours=offset):%H:%M}" for offset in (start, end))}

    await check_all(t, [
        (hours(-1, 1), True),
        (hours(3, 2), True),   # toute la journee sauf une heure a venir
        (hours(2, 3), False),
        (hours(1, -1), False),  # toute la journee sauf maintenant
    ])


@test
async def disabled_card_does_nothing(t):
    await check_all(t, [({"enabled": False}, False), ({"enabled": True}, True)])


@test
async def entity_turns_scrolling_on_and_off(t):
    switch = t.server.add_entity("input_boolean.single", "off")
    page = await t.open([tall("a", kiosk(entity=switch, **SLOW))])
    await page.wait("probe.max() > 0", "a page to scroll")
    assert not await page.scrolls(1.5), "scrolls although the entity is off"
    await t.server.set_state(switch, "on")
    await page.wait("scrollY > 5", "scrolling to start", 3)
    await t.server.set_state(switch, "off")
    await asyncio.sleep(0.3)
    assert not await page.scrolls(1), "still scrolls after the entity was turned off"


@test
async def invalid_options_are_refused(t):
    page = await t.open([short("a", kiosk())])

    async def refusal(options):
        return await page.js("""(() => {
          try {
            document.createElement("kiosk-autoscroll-card").setConfig(%s);
          } catch (error) {
            return error.message;
          }
        })()""" % json.dumps(options))

    invalid = {"mode": "fast", "axis": "diagonal", "speed": 0, "duration": -1, "interval": "x",
               "pause": -1, "pauseOnInteraction": "long", "activeHours": "8h-20h",
               "easing": "yes", "hideScrollbar": 1, "rotateViews": "on", "enabled": "no",
               "entity": 3, "language": "de"}
    for name, value in invalid.items():
        message = await refusal({name: value})
        assert message and name in message, f"{name}: {value!r} gives the message {message!r}"
    valid = {"mode": "duration", "axis": "horizontal", "speed": 0.05, "duration": 30,
             "pause": 0, "pauseOnInteraction": 0, "activeHours": "22:00-06:30",
             "language": "fr", "entity": "light.a", "users": ["person.kiosk"]}
    assert await refusal(valid) is None, f"refuses a valid card: {await refusal(valid)}"
