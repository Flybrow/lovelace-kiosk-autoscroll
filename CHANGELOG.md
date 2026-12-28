# Changelog

🇫🇷 **[Version française](CHANGELOG.fr.md)**

## 2.5.6 — 28 December 2026

### Rotation (`rotateViews`)

- **A view that loads slowly is no longer left before it shows.** On a slow network
  or tablet, a view still empty after a few seconds (8 with the default `pause`)
  passed for a view that fits on the screen, and rotation moved on. It now waits
  for the cards and images of the view, up to 20 seconds, before its `pause` and
  its display time start. A view that is empty on purpose is not waited for.

### Development

- The repository now has tests, which run the plugin in the real Home Assistant
  interface: see [tests/README.md](tests/README.md).

## 2.5.5 — 28 December 2026

### Rotation (`rotateViews`)

- **Views are no longer skipped.** Home Assistant swaps views just after the
  address changes, so the plugin still saw the previous view, already at the
  bottom, and moved on at once: with five views, the second and fourth were never
  shown on the first round. It now waits for the new view, and `pause` applies at
  the bottom of each view, then at the top of the next one.
- **Rotation no longer stops on a view that fits on the screen.** Such a view is
  shown for twice the `pause`, 5 seconds at least (or for `duration` in
  `duration` mode), then rotation moves on.
- **Rotation no longer keeps returning to the first view** when the path of a view
  contains an accented character.
- **`entity` is now followed on views without a card**: turning the entity off
  while one of them was displayed did not stop anything.
- **A large card is no longer taken for the page**: on a view without a card, a
  card with its own scroll area could start scrolling instead of the view.

### Fixes

- **The Settings page no longer scrolls on its own** after leaving a dashboard in
  rotation. Home Assistant keeps the old dashboard on screen while the next page
  loads, and the card took that page for its own.
- **`mode: duration` no longer jumps after an interaction.** The page caught up in
  a single frame with the time spent paused; it now carries on at the same pace.
- **No more gap in “sections” views.** The card still took up a cell of the grid
  and shifted the others; the whole cell is now hidden.
- **Settings that silently stopped everything.** `users: []`, which the editor left
  behind once the last person was removed, means everyone again. A number in
  quotes (`pause: "4000"`) is read as a number. An option left empty (`speed:`)
  uses its default.
- **Closing a Home Assistant dialog** no longer cuts the pause short nor reverses
  the direction.
- **Scrolling no longer resumes under a finger** held on the screen for longer than
  `pauseOnInteraction`.
- **Editor**: options you have not set now show the value actually applied
  (`easing` was shown as off while it was on), and changing the mode no longer
  corrupts a `users` list written as text.
- The hidden scrollbar no longer flashes when the view changes.
- Setting the system clock back no longer extends a pause.
- Engine errors are reported once in the browser console (`KIOSK-AUTOSCROLL`)
  instead of being swallowed, and no longer repeat on every frame.

### Performance

- **No more regular freeze in rotation** on a large view without a card: the whole
  dashboard was searched for its scrolling container every 5 seconds. The search
  now starts from the displayed view. Measured on a view of 7,800 elements with the
  CPU slowed down 6×: freezes of about 0.3 s gone, CPU use down from 16 % to 7 %.
- A view with nothing to scroll is searched every 5 seconds instead of every
  second.

### Documentation

- The `enabled` option is now listed in the README.

## 2.5.4 — 13 September 2026

Includes versions 2.5.2 and 2.5.3, released on 13 September 2026.

### Smoothness

- **Smoother scrolling on high-density screens** (tablets, phones, HiDPI
  monitors): the engine used to move in whole CSS pixels, so at normal speed the
  view moved one frame and stood still the next. It now moves in physical pixels
  (half a CSS pixel on a 2× screen). Measured at `speed: 1` on a 2× screen:
  motion on **88 % of frames instead of 44 %**, **3× less irregular**, same
  speed, in both Firefox and Chromium. Standard 1× screens cannot display
  anything finer than one pixel, so they see no change.
- Scroll positions are written with `behavior: "instant"`, so a theme setting
  `scroll-behavior: smooth` cannot interfere with automatic scrolling.

### Performance

- **Lower CPU use**: when the page itself (rather than an inner container) is
  what scrolls, the scrolling container was searched for again on every frame —
  a full walk of the dashboard DOM, around 60 times per second. It is now cached
  and only re-checked every 5 seconds.
- **Much lower CPU use in the worst case**: if the dashboard could not be
  detected (page still loading, or a change in Home Assistant's internal
  structure), the whole DOM was searched again on every frame. It is now retried
  every 2 seconds, and DOM searches no longer copy their work list on every node.
  Measured: script time down from 2.2 s to 0.1 s per 12 s, half as much garbage
  memory. In the normal case the plugin keeps about 0.1 MB and under 1 % CPU.
- **Nothing left behind without a card**: the plugin no longer registers any
  listener when it loads. Listeners are added when the first card appears and
  removed as soon as no card or rotation is active.

### Fixes

- **The side menu scrolled instead of the dashboard** when the browser
  window was small. The plugin searched the whole page and picked the largest
  scrollable area, which could be Home Assistant's side menu. It now starts from
  the card itself and scrolls the view that contains it. On a view without a
  card (dashboard rotation), the search is limited to the dashboard panel and
  always ignores the side menu. Scrollable areas smaller than 30 % of the window
  (logbook card, lists…) are no longer mistaken for the view.
- **Scrolling could take up to 5 seconds to start** (regression in 2.5.2) after
  a dashboard loaded or after moving to another view, so on every page when
  `rotateViews` is on. While Lovelace was still rendering the view, the plugin
  remembered "nothing to scroll" for 5 seconds. It now tries again every second,
  while keeping the CPU saving above.
- **Rotation stops when its card is deleted**: removing a `rotateViews` card
  while on another view of the same dashboard used to keep the rotation running
  until you left the dashboard. It now stops within 2 seconds.

### Notes

- Checked in Firefox: the plugin does not trigger the *“scroll-linked positioning
  effect”* console warning, with or without a card. It registers no `scroll`
  listener. If you see that warning, it comes from another card listening to
  `scroll`.

## 2.5.1 — 7 September 2026

- **English is now the default documentation.** HACS performs no language
  negotiation and only ever renders `README.md`, so that file is now the English
  one. The French versions moved to
  [README.fr.md](README.fr.md) and [CHANGELOG.fr.md](CHANGELOG.fr.md), linked at
  the top of each file. No change to the plugin itself.

## 2.5.0 — 7 September 2026

Combines versions 2.3.0 and 2.4.0, released the same day.

### New

- **English and French**: the card and its editor are now translated. The
  display automatically follows the **Home Assistant language** of the logged-in
  user, falling back to **English** for any other language. New **`language`**
  option (`auto` by default, `en`, `fr`) to force a language.
- **New `hideScrollbar` option** (Advanced settings, off by default): hides the
  view's scrollbar for a full-screen look, without preventing manual scrolling.
  Works on Chrome/WebView, Firefox and Safari. The scrollbar is restored
  automatically in edit mode, when changing view and when the card is removed.
- **Completely invisible in production**: in **sections** views (Home Assistant
  2024.3+), the card no longer leaves an empty cell in the grid — the container
  around it is hidden as well. Zero footprint also declared through
  `getGridOptions()`.

### Fixes

- A card that was present but **disabled**, or **not allowed for the current
  user**, did not stop a global rotation inherited from another view; scrolling
  wrongly continued (and bypassed the user filter).
- Dashboard rotation walked through **subviews** (`subview: true`) and **hidden
  views** (`visible`). They are now excluded.
- The pause following an interaction was not reset when changing view, leaving
  the new view frozen for up to 8 s.

### Other

- **Lower resource use**: outside the active time range, with an inactive
  entity, in edit mode or while paused, the animation loop no longer runs at
  60 fps — it switches to a timer (1 s when idle, 250 ms during pauses).
- **Validated configuration**: an invalid configuration (mode, axis, negative
  values, malformed `activeHours`) now raises an explicit error in the editor
  instead of being silently accepted.
- Minimum Home Assistant version raised to **2023.9** (required by the graphical
  editor), and internal documentation refreshed.

## 2.2.1 — 20 June 2026

- After an interaction, scrolling now resumes **in the direction it was going
  before** your gesture (rather than the direction of the gesture), from the
  position where you left it.
- New logo.

## 2.2.0 — 20 June 2026

- Simplified settings panel: only **3 essential settings** stay visible (mode,
  speed/duration, pause). Everything else moved to **Advanced settings**.
- "Speed granularity" field removed (older configurations remain compatible).

## 2.1.1 — 20 June 2026

- Fix: the "Several Kiosk cards on this page" message was wrongly shown when
  entering edit mode with only one card present.

## 2.1.0 — 20 June 2026

- **Whole-dashboard rotation**: with the option enabled, a single card scrolls
  every page, one after another (including pages without a card). A card placed
  on another page keeps priority on that page.
- **Truly constant duration**: in duration mode, travel time stays stable even
  if the page content changes size.
- **Smart resume**: after an interaction, scrolling restarts in the direction of
  your gesture (wheel, arrow keys).
- Optional **horizontal scrolling** (column views, wide panels).
- **User picker** for allowed people, instead of a text field.
- **Error message** when the time range is malformed, and a warning when several
  cards are placed on the same page.
- More reliable detection of the scrolling container across themes and layouts.
- State cleanly reset on every view change.

## 2.0.1 — 20 June 2026

- Clearer card settings panel: every option has a **description**, advanced
  settings are grouped in a collapsible section, and only the fields relevant to
  the chosen mode are displayed.

## 2.0.0 — 20 June 2026

- **Smoother** scrolling, with gentle easing at the top and bottom.
- New **fixed duration** mode: the view is travelled in a chosen time, whatever
  its length (in addition to the classic speed mode).
- **View rotation**: option to automatically move to the next view once at the
  bottom.
- Scrolling can be conditioned on an **entity** (e.g. a switch) and on a **time
  range**.
- Improved card editor (native Home Assistant interface).

## 1.2.0 — 20 June 2026

- Lighter and smoother scrolling (less load on tablets and wall displays).
- Scrolling goes to sleep when the screen/tab is not displayed, to save battery.
- Safety and robustness fixes.

## 1.1.1 — 20 June 2026

- Fix: in dashboard edit mode, the card is properly displayed and scrolling
  stops.

## 1.1.0 — 20 June 2026

- New **graphical editor**: configure the card without touching YAML.
- Ability to scroll **much more slowly** (values below 1).
- In edit mode, the card shows a visible box (title + description); scrolling is
  suspended while editing.
- The plugin now works **only through the card**.

## 1.0.0 — 20 June 2026

- First release: automatic looping view scrolling (kiosk mode), with pauses at
  the top/bottom and while interacting.
- Invisible card to add to the dashboard to enable scrolling.
- Home Assistant user filter.
