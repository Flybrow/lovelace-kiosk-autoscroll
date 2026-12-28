# Tests

These tests run the plugin in the real Home Assistant interface: the official frontend,
served by a small fake server and opened in an invisible browser. Each test builds its own
dashboard, then checks what happens on screen: positions, pauses, order of the views,
card editor, memory.

## Running them

You need Python 3.10 or later, and Edge, Chrome or Chromium. No Home Assistant, Node.js or
Docker.

```
python -m pip install -r tests/requirements.txt
python tests/run.py
```

The first run downloads the Home Assistant frontend from PyPI (about 120 MB, of which 40 MB
are kept in `.cache/`). After that, everything runs offline and takes one to two minutes.
The command exits with 1 if a test fails, 0 otherwise.

| Command                                     | Effect                                             |
| ------------------------------------------- | -------------------------------------------------- |
| `python tests/run.py rotation "short view"` | only the tests whose name contains one of these    |
| `python tests/run.py --list`                | list the tests                                     |
| `python tests/run.py --plugin v2.5.4`       | test a published version, or another file          |
| `python tests/run.py --frontend 20250306.0` | test with another [Home Assistant version][pypi]   |
| `python tests/run.py --jobs 4`              | fewer tests at the same time, for a slow computer  |

The tests measure durations, and a computer that is too busy distorts them. When only a few
tests fail, they are run again with less going on, and the report says which ones needed it.

## Adding a test

Add a function to the `test_*.py` file that fits. Its name is what the report shows.

```python
@test
async def resumes_after_a_click(t):
    page = await t.open([tall("a", kiosk(speed=3, pauseOnInteraction=1500))])
    await page.wait("scrollY > 5", "the view to scroll")
    await page.click()
    delay, direction = await page.next_move()
    assert delay > 1450, f"resumed after {delay:.0f} ms, not 1500"
```

- `t.open()` takes the views of the dashboard, made with `tall()`, `short()`, `sections()`
  and `kiosk()` from `harness/dashboards.py`.
- `t.server` changes the state of an entity, or adds another dashboard.
- `page` acts and measures: gestures, `js()`, `wait()`, `frames()` (what was on screen at
  each frame), `writes()` (positions set by the plugin). See `harness/page.py`.

Make sure a new test fails without the fix it goes with: run it with `--plugin` and the
previous version, or break the plugin on purpose.

## What they do not cover

Firefox, Safari and real tablets: touch is simulated, and only Chromium browsers can be
driven. So far the tests have only been run on Windows, with Edge.

[pypi]: https://pypi.org/project/home-assistant-frontend/#history
