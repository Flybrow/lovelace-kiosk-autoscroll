"""Frontend officiel de Home Assistant : telecharge une fois depuis PyPI, puis en cache."""
import hashlib
import json
import re
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

DEFAULT = "20261125.7"  # Home Assistant 2026.12
CACHE = Path(__file__).resolve().parents[2] / ".cache" / "home-assistant-frontend"

# Inutile ici : version pour anciens navigateurs, sources, copies compressees, et
# toutes les langues sauf l'anglais et le francais (environ 80 Mo).
SKIPPED = re.compile(
    r"^frontend_es5/"
    r"|\.(map|gz|br|txt)$"
    r"|^static/(translations|locale-data)/(?!(.*/)?(en|fr)[-.][^/]*$)"
)


def locate(version):
    """Dossier du frontend : un chemin local, ou une version publiee sur PyPI."""
    if (Path(version) / "index.html").is_file():
        return Path(version).resolve()
    folder = CACHE / version
    complete = folder / "complete"  # absent si un telechargement a ete interrompu
    if not complete.is_file():
        _download(version, folder)
        complete.touch()
    return folder / "hass_frontend"


def _download(version, folder):
    try:
        url = f"https://pypi.org/pypi/home-assistant-frontend/{version}/json"
        with urllib.request.urlopen(url, timeout=30) as reply:
            files = json.load(reply)["urls"]
        wheel = next(f for f in files if f["packagetype"] == "bdist_wheel")
        size = wheel["size"] // 10**6
        print(f"Downloading Home Assistant frontend {version} ({size} MB, only once)", flush=True)
        folder.mkdir(parents=True, exist_ok=True)
        archive = folder / "frontend.whl"
        digest = hashlib.sha256()
        with urllib.request.urlopen(wheel["url"], timeout=60) as reply, archive.open("wb") as out:
            while chunk := reply.read(1 << 20):
                digest.update(chunk)
                out.write(chunk)
    except (urllib.error.URLError, StopIteration) as error:
        raise SystemExit(f"Cannot download Home Assistant frontend {version}: {error}") from error
    if digest.hexdigest() != wheel["digests"]["sha256"]:
        archive.unlink()
        raise SystemExit("The downloaded frontend does not match its PyPI checksum.")
    with zipfile.ZipFile(archive) as source:
        prefix = "hass_frontend/"
        source.extractall(folder, [
            name for name in source.namelist()
            if name.startswith(prefix) and not SKIPPED.search(name[len(prefix):])
        ])
    archive.unlink()
