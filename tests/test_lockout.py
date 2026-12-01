import json
import os
import re
import tempfile
import unittest
from datetime import date
from unittest import mock

from mlb_daily import index_page, lockout


class LockoutTestBase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name

    def write(self, data, name="lockout.json"):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(data if isinstance(data, str) else json.dumps(data))
        return path

    def render(self, today, **cfg):
        path = self.write({"start": "2026-12-02", "end": None, "note": "", **cfg})
        return lockout.render_lockout(today, path)


class LockoutDayTests(LockoutTestBase):
    def test_before_start_hidden(self):
        self.assertEqual(self.render(date(2026, 12, 1)), "")

    def test_start_day_is_day_one(self):
        out = self.render(date(2026, 12, 2))
        self.assertIn('lockout-num">1<', out)

    def test_day_23(self):
        out = self.render(date(2026, 12, 24))
        self.assertIn('lockout-num">23<', out)
        self.assertIn('datetime="2026-12-02"', out)
        self.assertNotIn("上次封館", out)

    def test_end_boundaries(self):
        self.assertIn("lockout-num", self.render(date(2027, 1, 9), end="2027-01-10"))
        self.assertEqual(self.render(date(2027, 1, 10), end="2027-01-10"), "")
        self.assertEqual(self.render(date(2027, 2, 1), end="2027-01-10"), "")

    def test_lockout_day_none_cfg(self):
        self.assertIsNone(lockout.lockout_day(date(2026, 12, 5), None))


class TallyTests(LockoutTestBase):
    def groups(self, out):
        tally = re.search(r'<div class="lockout-tally".*?</div>', out, re.S).group(0)
        return tally, tally.count("<svg")

    def test_23_days(self):
        tally, n = self.groups(self.render(date(2026, 12, 24)))
        self.assertEqual(n, 5)
        self.assertEqual(tally.count("M1 26L33 8"), 4)
        self.assertIn('aria-label="已刻 23 天"', tally)
        self.assertIn('role="img"', tally)
        self.assertEqual(tally.count('aria-hidden="true"'), 5)
        self.assertEqual(tally.count("M5 4v26M12 4v26M19 4v26"), 5)  # 餘數 3 條直線也以相同起點開始

    def test_200_days_all_drawn(self):
        out = self.render(date(2027, 6, 19))
        self.assertIn('lockout-num">200<', out)
        tally, n = self.groups(out)
        self.assertEqual(n, 40)
        self.assertEqual(tally.count("M1 26L33 8"), 40)
        self.assertIn('aria-label="已刻 200 天"', tally)


class RobustnessTests(LockoutTestBase):
    def test_bad_config_returns_empty(self):
        today = date(2026, 12, 24)
        with mock.patch("sys.stderr"):
            self.assertEqual(lockout.render_lockout(today, os.path.join(self.dir, "nope.json")), "")
            self.assertEqual(lockout.render_lockout(today, self.write("{bad json")), "")
            self.assertEqual(lockout.render_lockout(today, self.write({"start": "12/02/2026"})), "")
            self.assertEqual(lockout.render_lockout(today, self.write({"end": None})), "")
            self.assertEqual(lockout.render_lockout(today, self.write([1, 2])), "")

    def test_note_escaped(self):
        out = self.render(date(2026, 12, 24), note="<script>alert(1)</script>")
        self.assertNotIn("<script>", out)
        self.assertIn("&lt;script&gt;", out)

    def test_default_path_is_settings_file(self):
        self.assertTrue(lockout.LOCKOUT_PATH.endswith("lockout.json"))


class IndexIntegrationTests(LockoutTestBase):
    META = {"2026-12-20": {"date": "2026-12-20", "total_games": 0, "postponed": 0, "summary": "休賽季"}}

    def test_lockout_before_latest(self):
        block = self.render(date(2026, 12, 24))
        out = index_page.render_index(self.META, {"LOCKOUT": block})
        self.assertIn('class="section lockout"', out)
        self.assertLess(out.index("lockout-h"), out.index("2026-12-20"))
        imgs = re.findall(r'<img[^>]*src="([^"]*)"', out)
        self.assertTrue(imgs and all(s.startswith("assets/") for s in imgs))

    def test_no_lockout_slot_empty(self):
        out = index_page.render_index(self.META, {})
        self.assertNotIn("lockout", out)
        self.assertNotIn("SLOT:LOCKOUT", out)

    def test_render_failure_isolated(self):
        with mock.patch.object(lockout, "render_lockout", side_effect=RuntimeError("boom")), \
                mock.patch("sys.stderr"):
            extras = index_page.fallback_index_extras()
        self.assertEqual(extras["LOCKOUT"], "")
        out = index_page.render_index(self.META, extras)
        self.assertNotIn("lockout", out)
        self.assertIn("2026-12-20", out)


if __name__ == "__main__":
    unittest.main()
