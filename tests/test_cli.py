import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from receipt.cli import main


def sample_payload():
    return {
        "receipts": [
            {
                "transactionHash": "0xaaa",
                "blockNumber": "0x1",
                "gasUsed": "0x5208",
                "status": "0x1",
                "logs": [],
            },
            {
                "transactionHash": "0xbbb",
                "blockNumber": "0x2",
                "gasUsed": "0x7d0",
                "status": "0x0",
                "logs": [{}],
            },
        ]
    }


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.path = self.dir / "receipts.json"
        self.path.write_text(json.dumps(sample_payload()), encoding="utf-8")

    def run_cli(self, *args):
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = main([str(self.path), *args])
        return code, buffer.getvalue()

    def test_prints_table(self):
        code, out = self.run_cli()
        self.assertEqual(code, 0)
        self.assertIn("0xaaa", out)
        self.assertIn("2 receipts", out)

    def test_failed_only(self):
        code, out = self.run_cli("--failed-only")
        self.assertEqual(code, 0)
        self.assertNotIn("0xaaa", out)
        self.assertIn("0xbbb", out)

    def test_limit(self):
        _, out = self.run_cli("--limit", "1")
        self.assertIn("1 receipts", out)

    def test_csv_export(self):
        target = self.dir / "out" / "rows.csv"
        code, out = self.run_cli("--csv", str(target))
        self.assertEqual(code, 0)
        with target.open(encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["status"], "failed")
        self.assertIn("wrote 2 rows", out)

    def test_missing_file(self):
        self.assertEqual(main([str(self.dir / "nope.json")]), 1)

    def test_negative_limit(self):
        self.assertEqual(main([str(self.path), "--limit", "-1"]), 2)
