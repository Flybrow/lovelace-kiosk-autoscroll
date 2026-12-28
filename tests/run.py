"""Lance les tests dans la vraie interface de Home Assistant : voir tests/README.md."""
import argparse
import asyncio
import importlib
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PLUGIN = "kiosk-autoscroll.js"
MAX_RETRIES = 8  # au-dela, les echecs ne viennent plus d'un ordinateur trop charge

try:
    from harness import TESTS, Context, Skip, frontend
    from harness.backend import Backend
    from harness.browser import Browser, find_browser
except ModuleNotFoundError as error:
    sys.exit(f"{error}. Run: python -m pip install -r tests/requirements.txt")


def read_plugin(source):
    """Contenu du plugin : un fichier, ou une version publiee (tag, commit)."""
    if Path(source).is_file():
        return Path(source).read_bytes()
    shown = subprocess.run(["git", "show", f"{source}:{PLUGIN}"], cwd=ROOT, capture_output=True)
    if shown.returncode:
        sys.exit(f"Neither a file nor a git version: {source}")
    return shown.stdout


def name_of(test):
    group = test.__module__.removeprefix("test_")
    return f"{group}: {test.__name__.replace('_', ' ')}"


async def run_test(test, server, browser, timeout):
    """Renvoie (resultat, details, duree en secondes)."""
    context = Context(server, browser)
    start = time.monotonic()
    try:
        await asyncio.wait_for(test(context), timeout)
        outcome, details = "ok", []
    except Skip as reason:
        outcome, details = "skip", [str(reason)]
    except Exception as error:  # un test en panne ne doit pas arreter les autres
        message = str(error) if isinstance(error, AssertionError) else repr(error)
        console = [f"console: {e.splitlines()[0]}" for page in context.pages for e in page.errors]
        outcome, details = "FAIL", [message or "assertion failed", *console[:5]]
    finally:
        await context.close()
    return outcome, details, time.monotonic() - start


def ignore_closed_pages(loop, context):
    """Fermer une page coupe ses connexions : asyncio le signale comme une erreur."""
    if not isinstance(context.get("exception"), ConnectionError):
        loop.default_exception_handler(context)


async def check_setup(server, browser):
    """Affiche une page vide : si l'interface ne charge pas, inutile d'aller plus loin."""
    context = Context(server, browser)
    try:
        await context.open([{"title": "empty", "cards": []}])
    except AssertionError as error:
        errors = "\n  ".join(context.pages[0].errors[:3])
        sys.exit(f"Home Assistant did not load, {error}\n  {errors}")
    await context.close()


async def run_all(tests, options):
    """Renvoie le resultat de chaque test, et ceux qui n'ont reussi qu'au second essai."""
    asyncio.get_running_loop().set_exception_handler(ignore_closed_pages)
    folder = frontend.locate(options.frontend)
    results = {}
    async with (Backend(folder, read_plugin(options.plugin)) as server,
                Browser(options.browser) as browser):
        print(f"{browser.version}, Home Assistant frontend {options.frontend}, "
              f"plugin {options.plugin}\n", flush=True)
        await check_setup(server, browser)

        async def run(batch, jobs):
            slots = asyncio.Semaphore(jobs)

            async def one(test):
                async with slots:
                    outcome, details, seconds = await run_test(
                        test, server, browser, options.timeout)
                results[test] = outcome
                print(f"{outcome:<4}  {name_of(test)}  ({seconds:.1f} s)", flush=True)
                for line in details:
                    print(f"      {line}", flush=True)

            await asyncio.gather(*map(one, batch))

        await run(tests, options.jobs)
        # Un ordinateur trop charge saute des images, ce qui fausse les durees mesurees :
        # quelques echecs meritent un second essai au calme.
        failed = [test for test in tests if results[test] == "FAIL"]
        if 0 < len(failed) <= MAX_RETRIES:
            print("\nFailed tests again, fewer at a time:", flush=True)
            await run(failed, max(1, options.jobs // 4))
    return results, [test for test in failed if results[test] == "ok"]


def main():
    parser = argparse.ArgumentParser(description="Run the plugin in the real Home Assistant UI.")
    parser.add_argument("words", nargs="*", help="only run the tests whose name contains a word")
    parser.add_argument("--list", action="store_true", help="list the tests and stop")
    parser.add_argument("--plugin", default=str(ROOT / PLUGIN), metavar="FILE|VERSION",
                        help="plugin to test: a file, or a git version such as v2.5.4")
    parser.add_argument("--frontend", default=frontend.DEFAULT, metavar="VERSION",
                        help="Home Assistant frontend to test with (default: %(default)s)")
    parser.add_argument("--browser", default=find_browser(), metavar="FILE",
                        help="Edge, Chrome or Chromium (default: the one installed)")
    parser.add_argument("--jobs", type=int, default=min(16, 2 * (os.cpu_count() or 4)),
                        metavar="N", help="tests run at the same time (default: %(default)s)")
    parser.add_argument("--timeout", type=int, default=90, metavar="S", help=argparse.SUPPRESS)
    options = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")  # sortie redirigee sous Windows

    for file in sorted(HERE.glob("test_*.py")):
        importlib.import_module(file.stem)
    words = [word.lower() for word in options.words]
    tests = [t for t in TESTS if not words or any(word in name_of(t) for word in words)]
    if options.list:
        print("\n".join(map(name_of, tests)))
        return 0
    if not tests:
        sys.exit("No test matches.")
    if not options.browser:
        sys.exit("No Edge, Chrome or Chromium found: give its path with --browser.")

    start = time.monotonic()
    results, second_try = asyncio.run(run_all(tests, options))
    passed, failed, skipped = ([test for test, outcome in results.items() if outcome == kind]
                               for kind in ("ok", "FAIL", "skip"))
    print(f"\n{len(passed)} passed, {len(failed)} failed, {len(skipped)} skipped "
          f"in {time.monotonic() - start:.0f} s")
    for label, group in (("failed", failed), ("passed on the second try", second_try)):
        for test in group:
            print(f"  {label}: {name_of(test)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
