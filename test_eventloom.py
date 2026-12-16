import json
from pathlib import Path
import unittest

from eventloom import analyze, parse

KEY = b"synthetic-test-only"
DATA = Path(__file__).with_name("example.jsonl").read_text().splitlines()


class TimelineTests(unittest.TestCase):
    def test_sort_normalize_and_deduplicate(self):
        rows = parse(reversed(DATA))
        self.assertEqual(len(rows), 7)
        self.assertEqual(rows[1][1], "a2")

    def test_two_independent_accounts(self):
        found = analyze(parse(DATA), KEY)
        self.assertEqual([r["severity"] for r in found], ["high", "medium"])
        self.assertNotIn("lab-", json.dumps(found))

    def test_new_key_changes_alias(self):
        self.assertNotEqual(analyze(parse(DATA), KEY), analyze(parse(DATA), b"x" * 20))

    def test_inclusive_boundary(self):
        self.assertEqual(len(analyze(parse(DATA), KEY, window=299)), 1)
        self.assertEqual(len(analyze(parse(DATA), KEY, window=300)), 2)

    def test_delayed_approval_does_not_upgrade(self):
        rows = [row.replace("09:05:", "09:12:") for row in DATA]
        self.assertEqual(analyze(parse(rows), KEY)[0]["severity"], "medium")

    def test_error_does_not_echo_raw_account(self):
        for item in [DATA[0].replace("Z", ""), DATA[0].replace("blue", "pink"), "[]"]:
            with self.assertRaisesRegex(ValueError, "line 2") as err:
                parse([DATA[0], item])
            self.assertNotIn("lab-", str(err.exception))

    def test_window_resets_after_acceptance(self):
        rows = DATA + [r.replace('id":"a', 'id":"z').replace("09:", "11:").replace("10:", "12:")
                       for r in DATA if "lab-blue" in r]
        self.assertEqual(len(analyze(parse(rows), KEY)), 3)
