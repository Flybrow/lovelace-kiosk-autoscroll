"""Editeur graphique de la carte, dans la fenetre d'edition de Home Assistant."""
import asyncio
import json

from harness import kiosk, short, test

EDITOR = """window.editor = {
  root: () => probe.find("kiosk-autoscroll-card-editor"),
  field: (name) => probe.all("ha-selector", editor.root()).find((el) => el.name === name),
  input: (name) => probe.find("input", editor.field(name)),
  toggle: (name) => probe.find("ha-switch", editor.field(name)),
  panel: () => probe.find("ha-expansion-panel", editor.root()),
  set(name, value, el = editor.field(name)) {
    const options = { detail: { value }, bubbles: true, composed: true };
    el.dispatchEvent(new CustomEvent("value-changed", options));
  }
}"""


async def open_editor(t, **options):
    page = await t.open([short("a", kiosk(**options))], height=1000)
    await page.js(EDITOR)
    await page.edit(True)
    await page.wait("probe.find('hui-card-options, hui-card-edit-mode')", "the edit button")
    await page.js("""(() => {
      const card = probe.find("hui-card-options, hui-card-edit-mode");
      const options = { detail: { path: card.path }, bubbles: true, composed: true };
      card.dispatchEvent(new CustomEvent("ll-edit-card", options));
    })()""")
    await page.wait("editor.input('pause') && editor.toggle('easing')", "the editor")
    await asyncio.sleep(0.8)
    return page


async def config(page):
    """Configuration en cours d'edition, sans son type."""
    options = json.loads(await page.js("JSON.stringify(editor.root()._config)"))
    options.pop("type")
    return options


@test
async def fields_show_the_values_actually_applied(t):
    page = await open_editor(t, speed=2)
    shown = await page.js("""Object.fromEntries(
      ["mode", "axis", "easing", "hideScrollbar", "rotateViews", "language"]
        .map((name) => [name, editor.field(name).value]))""")
    assert shown == {"mode": "speed", "axis": "vertical", "easing": True, "hideScrollbar": False,
                     "rotateViews": False, "language": "auto"}, f"shows {shown}"
    assert await page.js("editor.toggle('easing').checked"), "easing is shown as off"
    numbers = await page.js("""["speed", "pause", "pauseOnInteraction"].map((name) =>
      [editor.input(name).value, editor.input(name).placeholder])""")
    assert numbers == [["2", "1"], ["", "4000"], ["", "8000"]], f"numbers: {numbers}"


@test
async def saved_card_only_holds_what_was_chosen(t):
    page = await open_editor(t, speed=1, users=["person.kiosk"])
    await page.click_on("editor.input('speed')")
    await page.press("a", 65, modifiers=2)
    await page.press("Delete", 46)
    await asyncio.sleep(0.4)
    assert await config(page) == {"users": ["person.kiosk"]}, "the emptied speed is kept"
    assert await page.js("editor.input('speed').value") == "", "the speed comes back by itself"
    await page.send("Input.insertText", text="2.5")
    await page.click_on("probe.find('#summary, .top', editor.panel())")
    await page.wait("editor.panel().expanded", "the advanced settings")
    await page.click_on("editor.toggle('easing')")
    await asyncio.sleep(0.4)
    expected = {"speed": 2.5, "users": ["person.kiosk"], "easing": False}
    assert await config(page) == expected, f"edited card: {await config(page)}"
    await page.js("""probe.all("ha-button, mwc-button", probe.find("hui-dialog-edit-card"))
      .pop().click()""")
    for _ in range(40):
        if page.dashboard in t.server.saved:
            break
        await asyncio.sleep(0.1)
    card = t.server.saved[page.dashboard]["views"][0]["cards"][0]
    assert card == kiosk(**expected), f"saved card: {card}"
    assert not page.errors, f"console: {page.errors}"


@test
async def removing_the_last_person_lifts_the_restriction(t):
    page = await open_editor(t, speed=1, users=["person.kiosk"])
    await page.js("""editor.set(null, undefined,
      probe.find("ha-entity-picker", editor.field("users")))""")
    await asyncio.sleep(0.4)
    assert await config(page) == {"speed": 1}, f"edited card: {await config(page)}"


@test
async def users_written_as_text_survive_an_edit(t):
    # Jusqu'a la 2.5.4, changer le mode ecrivait la liste lettre par lettre.
    page = await open_editor(t, speed=1, users="person.kiosk, person.other")
    await page.js("editor.set('mode', 'duration')")
    await asyncio.sleep(0.4)
    users = (await config(page))["users"]
    assert users == ["person.kiosk", "person.other"], f"users: {users}"


@test
async def duration_replaces_speed_with_the_mode(t):
    page = await open_editor(t, speed=1)
    await page.js("editor.set('mode', 'duration')")
    await page.wait("editor.field('duration') && !editor.field('speed')", "the duration field", 5)
    await page.wait("editor.input('duration')", "its input", 5)
    await page.click_on("editor.input('duration')")
    await page.send("Input.insertText", text="45")
    await asyncio.sleep(0.4)
    options = await config(page)
    assert options["mode"] == "duration" and options["duration"] == 45, f"edited card: {options}"


@test
async def labels_follow_the_language(t):
    page = await open_editor(t)
    labels = """[editor.field("pause").label,
      editor.field("mode").selector.select.options[0].label].join(", ")"""
    shown = await page.js(labels)
    assert shown == "Pause aux extrémités, Vitesse constante", f"not in French: {shown}"
    await page.js("editor.set('language', 'en')")
    await page.wait(f"{labels} === 'Pause at the ends, Constant speed'", "English labels", 5)
