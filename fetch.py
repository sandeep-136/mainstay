"""Enrich the most-downloaded PyPI packages with what the registry says about them.

The download counts come from the public top-pypi-packages dataset (a monthly
30-day count built from PyPI's own download logs). Everything else - last
release, release count, declared dependencies - comes from each package's JSON
page on pypi.org. Nothing here is guessed: a field the registry does not publish
is left out rather than filled in.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

TOP_URL = "https://hugovk.github.io/top-pypi-packages/top-pypi-packages-30-days.min.json"
DEFAULT_COUNT = 1200


def get(url, timeout=30, attempts=3):
    for attempt in range(attempts):
        request = urllib.request.Request(url, headers={"User-Agent": "mainstay/1.0 (+github.com/sandeep-136)"})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            if attempt + 1 < attempts:
                time.sleep(2 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
            if attempt + 1 < attempts:
                time.sleep(2 * (attempt + 1))
                continue
            raise RuntimeError(f"could not read {url}")
    return None


def download_counts(count=DEFAULT_COUNT):
    payload = get(TOP_URL)
    rows = payload.get("rows") or []
    return [{"project": row["project"], "downloads": int(row["download_count"])} for row in rows[:count]], payload.get("last_update")


def enrich(name):
    """What pypi.org says about one package, or None when it is not on PyPI."""
    payload = get(f"https://pypi.org/pypi/{name}/json")
    if not payload:
        return None
    info = payload.get("info") or {}
    releases = payload.get("releases") or {}
    latest = info.get("version")
    uploads = []
    for files in releases.values():
        for entry in files:
            if entry.get("upload_time"):
                uploads.append(entry["upload_time"])
    last_upload = max(uploads) if uploads else None
    latest_files = releases.get(latest) or []
    return {
        "version": latest,
        "last_release": last_upload,
        "latest_release": (latest_files[0]["upload_time"] if latest_files and latest_files[0].get("upload_time") else last_upload),
        "releases": len(releases),
        "requires": len(info.get("requires_dist") or []),
        "summary": (info.get("summary") or "").strip()[:200],
        "home": (info.get("project_urls") or {}).get("Homepage") or info.get("home_page") or "",
    }


def ordered_rows(packages):
    ordered = sorted(packages.values(), key=lambda row: row["downloads"], reverse=True)
    for position, row in enumerate(ordered, start=1):
        row["rank"] = position
    return ordered


def build(count=DEFAULT_COUNT, start=0, previous=None, pause=0.05, save=None):
    rows, updated = download_counts(count)
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    packages = {row["project"]: row for row in (previous or {}).get("packages", [])}
    total = len(rows)
    for index, row in enumerate(rows[start:start + count], start=start):
        name = row["project"]
        if name in packages and packages[name].get("last_release") is not None:
            continue
        extra = enrich(name)
        packages[name] = {**row, "rank": index + 1, **(extra or {}), "missing": extra is None}
        if index % 100 == 0:
            print(f"  {index}/{total} {name}", flush=True)
        if save and index % 50 == 0:
            save(ordered_rows(packages))
        time.sleep(pause)
    ordered = ordered_rows(packages)
    return {
        "built_at": now,
        "source": {
            "downloads": "top-pypi-packages 30-day counts, built from PyPI download logs",
            "downloads_updated": updated,
            "registry": "pypi.org/pypi/<package>/json",
        },
        "packages": ordered,
    }


def main():
    root = os.path.dirname(os.path.abspath(__file__))
    args = dict(arg.split("=", 1) for arg in sys.argv[1:] if "=" in arg)
    count = int(args.get("--count", DEFAULT_COUNT))
    start = int(args.get("--start", 0))
    path = os.path.join(root, "data", "packages.json")
    previous = None
    if os.path.exists(path):
        with open(path, encoding="utf-8") as handle:
            previous = json.load(handle)
    print(f"enriching packages {start}..{start + count}", flush=True)
    def save(rows):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        payload = {
            "built_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "source": previous.get("source") if previous else None,
            "packages": rows,
        }
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, separators=(",", ":"))

    payload = build(count=count, start=start, previous=previous, save=save)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, separators=(",", ":"))
    done = sum(1 for row in payload["packages"] if not row.get("missing"))
    print(f"{len(payload['packages'])} packages, {done} found on PyPI")
    return 0


if __name__ == "__main__":
    sys.exit(main())
