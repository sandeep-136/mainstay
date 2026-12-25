"""The analytics: how concentrated the Python ecosystem is, and how much of that
weight sits in packages that have not shipped in years.

Every number here has a definition on the method page. Downloads are 30-day
counts from PyPI's own logs, which count downloads and not people: CI runs,
mirrors and automated installs are all in them.
"""

from __future__ import annotations

import json
import os
import statistics
import sys
from datetime import datetime, timezone

DORMANT_DAYS = 730
BUCKETS = [("<30 days", 0, 30), ("30-90 days", 30, 90), ("90-365 days", 90, 365),
           ("1-2 years", 365, 730), ("over 2 years", 730, None)]


def parse_ts(value):
    if not value:
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    stamp = datetime.fromisoformat(text)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc)


def share_of_top(values, count):
    """Share of the total held by the largest `count` values."""
    total = sum(values)
    if total <= 0:
        return 0.0
    return sum(sorted(values, reverse=True)[:count]) / total


def gini(values):
    """Gini coefficient over non-negative values, 0 when equal and towards 1 when concentrated."""
    ordered = sorted(float(v) for v in values)
    count = len(ordered)
    total = sum(ordered)
    if count == 0 or total <= 0:
        return 0.0
    weighted = sum((index + 1) * value for index, value in enumerate(ordered))
    return (2 * weighted) / (count * total) - (count + 1) / count


def hhi(shares):
    """Herfindahl-Hirschman index: the sum of squared shares, 1 for a single holder."""
    return sum(float(s) ** 2 for s in shares)


def recency_bucket(days):
    """Which maintenance bucket a package falls in, by days since its last release."""
    if days is None:
        return "unknown"
    for label, low, high in BUCKETS:
        if days >= low and (high is None or days < high):
            return label
    return "over 2 years"


def lorenz(values, points=20):
    """Points on the Lorenz curve: (share of packages, share of downloads), smallest first."""
    ordered = sorted(float(v) for v in values)
    total = sum(ordered)
    if not ordered or total <= 0:
        return [{"packages": 0.0, "downloads": 0.0}]
    out = [{"packages": 0.0, "downloads": 0.0}]
    running = 0.0
    step = max(1, len(ordered) // points)
    for index, value in enumerate(ordered, start=1):
        running += value
        if index % step == 0 or index == len(ordered):
            out.append({"packages": round(index / len(ordered), 4), "downloads": round(running / total, 4)})
    return out


def build(payload, now=None):
    now = now or datetime.now(timezone.utc)
    rows = []
    for package in payload["packages"]:
        last = parse_ts(package.get("last_release"))
        days = (now - last).days if last else None
        rows.append({
            "name": package["project"],
            "rank": package["rank"],
            "downloads": package["downloads"],
            "last_release": package.get("last_release"),
            "days_since_release": days,
            "bucket": recency_bucket(days),
            "releases": package.get("releases") or 0,
            "requires": package.get("requires") or 0,
            "version": package.get("version") or "",
            "summary": package.get("summary") or "",
            "home": package.get("home") or "",
        })

    downloads = [row["downloads"] for row in rows]
    total = sum(downloads)
    shares = [value / total for value in downloads] if total else []
    buckets = []
    for label, _, _ in BUCKETS:
        members = [row for row in rows if row["bucket"] == label]
        bucket_downloads = sum(row["downloads"] for row in members)
        buckets.append({
            "label": label,
            "packages": len(members),
            "downloads": bucket_downloads,
            "download_share": round(bucket_downloads / total, 4) if total else 0.0,
        })
    unknown = [row for row in rows if row["bucket"] == "unknown"]
    if unknown:
        bucket_downloads = sum(row["downloads"] for row in unknown)
        buckets.append({"label": "unknown", "packages": len(unknown), "downloads": bucket_downloads,
                        "download_share": round(bucket_downloads / total, 4)})

    dormant = [row for row in rows if row["days_since_release"] is not None and row["days_since_release"] > DORMANT_DAYS]
    dormant_downloads = sum(row["downloads"] for row in dormant)
    requires = [row["requires"] for row in rows]

    summary = {
        "built_at": now.isoformat().replace("+00:00", "Z"),
        "source": payload.get("source"),
        "packages": len(rows),
        "downloads_total": total,
        "concentration": {
            "top10_share": round(share_of_top(downloads, 10), 4),
            "top100_share": round(share_of_top(downloads, 100), 4),
            "top500_share": round(share_of_top(downloads, 500), 4),
            "gini": round(gini(downloads), 4),
            "hhi": round(hhi(shares), 5),
        },
        "recency": {"buckets": buckets, "dormant_days": DORMANT_DAYS,
                    "dormant_packages": len(dormant),
                    "dormant_download_share": round(dormant_downloads / total, 4) if total else 0.0,
                    "dormant_examples": [
                        {"name": row["name"], "rank": row["rank"], "downloads": row["downloads"],
                         "days_since_release": row["days_since_release"]}
                        for row in sorted(dormant, key=lambda row: row["downloads"], reverse=True)[:8]
                    ]},
        "dependencies": {
            "median_requires": statistics.median(requires) if requires else 0,
            "share_with_none": round(sum(1 for value in requires if value == 0) / len(requires), 4) if requires else 0.0,
            "max_requires": max(requires) if requires else 0,
        },
        "lorenz": lorenz(downloads),
    }
    return summary, rows


def main():
    root = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(root, "data", "packages.json"), encoding="utf-8") as handle:
        payload = json.load(handle)
    summary, rows = build(payload)
    os.makedirs(os.path.join(root, "api", "v1"), exist_ok=True)
    with open(os.path.join(root, "api", "v1", "summary.json"), "w", encoding="utf-8") as handle:
        json.dump(summary, handle, indent=1, sort_keys=True)
    with open(os.path.join(root, "api", "v1", "packages.json"), "w", encoding="utf-8") as handle:
        json.dump(rows, handle, separators=(",", ":"))
    print(json.dumps({k: summary[k] for k in ("packages", "concentration", "dependencies")}, indent=1))
    print("dormant share:", summary["recency"]["dormant_download_share"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
