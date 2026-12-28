"""Pannes, fuites de memoire et ce qui reste apres le depart de la carte."""
import asyncio

from harness import kiosk, tall, test

SLOW = {"speed": 3, "easing": False, "pause": 800, "pauseOnInteraction": 1500}


@test
async def lasting_error_is_reported_once_and_does_not_stop_the_plugin(t):
    page = await t.open([tall(name, kiosk(**SLOW)) for name in "ab"])
    await page.wait("scrollY > 5")
    await page.js("""Object.defineProperty(document, "scrollingElement", {
      configurable: true,
      get() {
        if (new Error().stack.includes("/kiosk-autoscroll.js")) throw new Error("simulated");
        return document.documentElement;
      }
    })""")
    await page.show(1)  # le conteneur de la nouvelle vue est cherche aussitot
    await asyncio.sleep(1.5)
    start = await page.now()
    await asyncio.sleep(3)
    passes = await page.js(f"probe.passes.filter((time) => time > {start}).length")
    messages = [error for error in page.errors if "KIOSK-AUTOSCROLL" in error]
    assert len(messages) == 1, f"{len(messages)} messages in the console instead of one"
    assert passes <= 4, f"{passes} passes in 3 s, not one per second"
    await page.js("delete document.scrollingElement")
    await page.wait("scrollY > 5", "scrolling to start again", 5)


@test
async def listeners_never_hold_back_native_scrolling(t):
    page = await t.open([tall("a", kiosk(**SLOW))])
    await page.wait("scrollY > 5")
    assert await page.js("probe.listeners") > 0, "listeners not seen: nothing is tested"
    blocking = await page.js("probe.blocking")
    assert not blocking, f"scroll listeners, or not passive: {blocking}"


@test
async def changing_and_rebuilding_views_leaks_nothing(t):
    page = await t.open([tall(name, kiosk(**SLOW), count=8) for name in "abcde"])
    await page.send("HeapProfiler.enable")

    async def measure():
        await page.js(f"""(async () => {{
          const pause = (ms) => new Promise((done) => setTimeout(done, ms));
          for (let i = 1; i <= 20; i++) {{
            probe.navigate("/{page.dashboard}/" + "abcde"[i % 5]);
            await pause(80);
          }}
          for (let i = 0; i < 6; i++) {{ // nouvelle configuration, donc nouvelles cartes
            const {{ config, saveConfig }} = probe.root().lovelace;
            await saveConfig(structuredClone(config));
            await pause(200);
          }}
          await pause(400);
        }})()""")
        for _ in range(2):
            await page.send("HeapProfiler.collectGarbage")
        counts = await page.send("Memory.getDOMCounters")
        return counts["nodes"], counts["jsEventListeners"]

    before, _, after = [await measure() for _ in range(3)]
    nodes, listeners = (b - a for a, b in zip(before, after))
    assert nodes < 100 and listeners < 10, f"left behind: {nodes} nodes, {listeners} listeners"


@test
async def nothing_is_left_once_the_card_is_gone(t):
    other = t.server.add_dashboard([tall("x")])
    page = await t.open([tall("a", kiosk(hideScrollbar=True, **SLOW))])
    await page.wait("scrollY > 5")
    assert await page.js("probe.listeners") > 0, "listeners not seen: nothing is tested"
    await page.navigate(f"/{other}/x")
    await page.wait(f"probe.root()?.lovelace?.urlPath === '{other}'", "the other dashboard")
    await asyncio.sleep(1.2)
    start = await page.now()
    await asyncio.sleep(1.5)
    assert await page.js("probe.listeners") == 0, "listeners are left on the page"
    passes = await page.js(f"probe.passes.filter((time) => time > {start}).length")
    assert passes == 0, f"the engine still runs: {passes} passes in 1.5 s"
    marked = await page.js("document.documentElement.hasAttribute('data-kiosk-noscrollbar')")
    assert not marked, "the scrollbar is still hidden"
