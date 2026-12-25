"""Offline tests for the analytics. No network, no dataset: every case is built here."""

import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from analyse import DORMANT_DAYS, build, gini, hhi, lorenz, recency_bucket, share_of_top

NOW = datetime(2026, 12, 25, 10, 0, tzinfo=timezone.utc)


def iso(days_ago):
    return (NOW - timedelta(days=days_ago)).isoformat().replace("+00:00", "Z")


class ShareTests(unittest.TestCase):
    def test_top_n_share(self):
        self.assertEqual(share_of_top([10, 5, 3, 2], 2), 0.75)
        self.assertEqual(share_of_top([10, 5, 3, 2], 10), 1.0)

    def test_share_of_nothing_is_zero(self):
        self.assertEqual(share_of_top([], 5), 0.0)
        self.assertEqual(share_of_top([0, 0], 1), 0.0)


class GiniTests(unittest.TestCase):
    def test_equal_values_have_no_inequality(self):
        self.assertEqual(gini([1, 1, 1, 1]), 0.0)

    def test_one_holder_of_four(self):
        self.assertAlmostEqual(gini([0, 0, 0, 10]), 0.75, places=12)

    def test_degenerate_inputs(self):
        self.assertEqual(gini([]), 0.0)
        self.assertEqual(gini([5]), 0.0)
        self.assertEqual(gini([0, 0]), 0.0)


class HhiTests(unittest.TestCase):
    def test_single_holder(self):
        self.assertEqual(hhi([1.0]), 1.0)

    def test_two_equal_holders(self):
        self.assertAlmostEqual(hhi([0.5, 0.5]), 0.5, places=12)
        self.assertAlmostEqual(hhi([0.2, 0.8]), 0.68, places=12)


class BucketTests(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual(recency_bucket(0), "<30 days")
        self.assertEqual(recency_bucket(29), "<30 days")
        self.assertEqual(recency_bucket(30), "30-90 days")
        self.assertEqual(recency_bucket(89), "30-90 days")
        self.assertEqual(recency_bucket(90), "90-365 days")
        self.assertEqual(recency_bucket(364), "90-365 days")
        self.assertEqual(recency_bucket(365), "1-2 years")
        self.assertEqual(recency_bucket(729), "1-2 years")
        self.assertEqual(recency_bucket(730), "over 2 years")

    def test_unknown(self):
        self.assertEqual(recency_bucket(None), "unknown")


class LorenzTests(unittest.TestCase):
    def test_starts_at_zero_and_ends_at_one(self):
        points = lorenz([5, 1, 3, 9, 2])
        self.assertEqual(points[0], {"packages": 0.0, "downloads": 0.0})
        self.assertEqual(points[-1]["packages"], 1.0)
        self.assertEqual(points[-1]["downloads"], 1.0)

    def test_monotonic(self):
        points = lorenz([5, 1, 3, 9, 2, 7, 4])
        downloads = [point["downloads"] for point in points]
        self.assertEqual(downloads, sorted(downloads))

    def test_empty(self):
        self.assertEqual(lorenz([]), [{"packages": 0.0, "downloads": 0.0}])


class BuildTests(unittest.TestCase):
    def payload(self):
        return {
            "built_at": iso(0),
            "source": {"downloads": "test"},
            "packages": [
                {"project": "busy", "rank": 1, "downloads": 600, "last_release": iso(10),
                 "releases": 30, "requires": 2, "version": "1.0", "summary": "", "home": ""},
                {"project": "stale", "rank": 2, "downloads": 300, "last_release": iso(900),
                 "releases": 4, "requires": 0, "version": "0.1", "summary": "", "home": ""},
                {"project": "mid", "rank": 3, "downloads": 100, "last_release": iso(200),
                 "releases": 8, "requires": 5, "version": "2.0", "summary": "", "home": ""},
            ],
        }

    def test_counts_and_shares(self):
        summary, rows = build(self.payload(), now=NOW)
        self.assertEqual(summary["packages"], 3)
        self.assertEqual(summary["downloads_total"], 1000)
        self.assertEqual(summary["concentration"]["top10_share"], 1.0)
        self.assertAlmostEqual(summary["concentration"]["top100_share"], 1.0)
        self.assertEqual(len(rows), 3)

    def test_dormant_package_is_counted_and_shown(self):
        summary, _ = build(self.payload(), now=NOW)
        self.assertEqual(summary["recency"]["dormant_packages"], 1)
        self.assertAlmostEqual(summary["recency"]["dormant_download_share"], 0.3)
        self.assertEqual(summary["recency"]["dormant_examples"][0]["name"], "stale")
        self.assertGreater(summary["recency"]["dormant_examples"][0]["days_since_release"], DORMANT_DAYS)

    def test_buckets_account_for_every_download(self):
        summary, _ = build(self.payload(), now=NOW)
        covered = sum(bucket["downloads"] for bucket in summary["recency"]["buckets"])
        self.assertEqual(covered, summary["downloads_total"])

    def test_rows_carry_the_bucket_and_days(self):
        _, rows = build(self.payload(), now=NOW)
        by_name = {row["name"]: row for row in rows}
        self.assertEqual(by_name["busy"]["bucket"], "<30 days")
        self.assertEqual(by_name["stale"]["bucket"], "over 2 years")
        self.assertEqual(by_name["mid"]["days_since_release"], 200)


if __name__ == "__main__":
    unittest.main()
