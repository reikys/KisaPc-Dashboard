import contextlib
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import dashboard as d


class TestDashboard(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / "점검결과.json"
        self.out = self.root / "result.html"
        self.data = {"Tool": "KisaPc 2.0.4", "Computer": "<secret>", "User": "PrivateUser",
                     "SavedAt": "2026-11-01 10:00:00", "Items": [
                         {"Id": "PC-01", "Status": "양호", "Check": {"Status": "양호"}},
                         {"Id": "PC-03", "Status": "취약", "Current": {"Error": "PrivateError", "Status": "취약"}}]}
        self.write()

    def write(self, path=None):
        (path or self.path).write_text(json.dumps(self.data), encoding="utf-8-sig")

    def test_bom_and_failed_lookup(self):
        self.assertEqual(d.count_states(d.read_snapshot(self.path)), {"양호": 1, "오류": 1, "미점검": 16})

    def test_safe_default(self):
        html = d.render(d.collect([self.path]), 1)
        for value in ["<secret>", "PrivateUser", "PrivateError", "<script", "https://"]:
            self.assertNotIn(value, html)
        self.assertIn("산출 불가", html)

    def test_escape_opt_in(self):
        self.assertIn("&lt;secret&gt;", d.render(d.collect([self.path]), 1, True))

    def test_duplicate_codes(self):
        self.data["Items"].append(self.data["Items"][0])
        self.write()
        with self.assertRaises(ValueError):
            d.collect([self.path])

    def test_backup_rejected(self):
        self.data["Items"] = {"PC-01": {}}
        self.write()
        with self.assertRaises(ValueError):
            d.collect([self.path])

    def test_latest_not_union(self):
        self.data.update(Computer="<SECRET>", SavedAt="2026-11-02 00:00:00")
        self.data["Items"].pop()
        other = self.root / "second.json"
        self.write(other)
        for pair in ([self.path, other], [other, self.path]):
            self.assertEqual([s.states for s in d.collect(pair)], [{"PC-01": "양호"}])

    def test_same_time_conflict(self):
        self.data["Items"].pop()
        other = self.root / "second.json"
        self.write(other)
        with self.assertRaisesRegex(ValueError, "충돌"):
            d.collect([self.path, other])

    def test_unknown_and_mismatch(self):
        self.assertEqual(d.status_of({"Status": "미점검"}), "미점검")
        self.assertEqual(d.status_of({"Status": "보류"}), "오류")
        self.assertEqual(d.status_of({"Status": "양호", "Current": {"Status": "취약"}}), "오류")

    def test_invalid_input_no_partial_report(self):
        self.path.write_bytes(b"oops")
        with contextlib.redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            d.main([str(self.root), "-o", str(self.out)])
        self.assertFalse(self.out.exists())

    def test_preserve_existing_file(self):
        self.out.write_bytes(b"original")
        with contextlib.redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            d.main([str(self.root), "-o", str(self.out)])
        self.assertEqual(self.out.read_bytes(), b"original")

    def test_examples(self):
        examples = Path(__file__).resolve().parents[1] / "examples"
        with contextlib.redirect_stdout(StringIO()):
            d.main([str(examples), "-o", str(self.out)])
        html = self.out.read_text(encoding="utf-8")
        for s in ("<dd>3</dd>", "<dd>4</dd>", "오류 1건 · 미점검 2건", "42.9%", "초기 취약 7건 중 양호 전환 3건"):
            self.assertIn(s, html)
        self.assertEqual(html.count('<th scope="row">'), 21)
