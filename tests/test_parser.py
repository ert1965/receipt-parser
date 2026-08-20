import json
import tempfile
import unittest
from pathlib import Path

from receipt.parser import (
    ReceiptError,
    decode_quantity,
    decode_status,
    filter_receipts,
    load_receipts,
    normalize_receipt,
    sort_by_gas,
    summarize,
)


def raw_receipt(**overrides):
    base = {
        "transactionHash": "0xabc123",
        "blockNumber": "0x10",
        "gasUsed": "0x5208",
        "effectiveGasPrice": "0x2faf080",
        "status": "0x1",
        "logs": [{"index": 0}, {"index": 1}],
    }
    base.update(overrides)
    return base


class DecodeQuantityTest(unittest.TestCase):
    def test_hex_string(self):
        self.assertEqual(decode_quantity("0x5208"), 21000)

    def test_decimal_string_with_space(self):
        self.assertEqual(decode_quantity(" 21000 "), 21000)

    def test_int_passthrough(self):
        self.assertEqual(decode_quantity(7), 7)

    def test_none_uses_default(self):
        self.assertEqual(decode_quantity(None, default=3), 3)

    def test_bool_rejected(self):
        with self.assertRaises(ReceiptError):
            decode_quantity(True)

    def test_bad_hex_rejected(self):
        with self.assertRaises(ReceiptError):
            decode_quantity("0xzz")


class DecodeStatusTest(unittest.TestCase):
    def test_missing_is_success(self):
        self.assertEqual(decode_status(None), 1)

    def test_zero_is_failure(self):
        self.assertEqual(decode_status("0x0"), 0)

    def test_one_is_success(self):
        self.assertEqual(decode_status("0x1"), 1)


class NormalizeReceiptTest(unittest.TestCase):
    def test_fields(self):
        receipt = normalize_receipt(raw_receipt())
        self.assertEqual(receipt.tx_hash, "0xabc123")
        self.assertEqual(receipt.block_number, 16)
        self.assertEqual(receipt.gas_used, 21000)
        self.assertEqual(receipt.log_count, 2)
        self.assertFalse(receipt.failed)

    def test_fee_uses_gas_price(self):
        receipt = normalize_receipt(raw_receipt())
        self.assertEqual(receipt.fee_wei, 21000 * 50000000)

    def test_reverted(self):
        receipt = normalize_receipt(raw_receipt(status="0x0"))
        self.assertTrue(receipt.failed)

    def test_missing_hash_rejected(self):
        payload = raw_receipt()
        payload.pop("transactionHash")
        with self.assertRaises(ReceiptError):
            normalize_receipt(payload)

    def test_logs_must_be_list(self):
        with self.assertRaises(ReceiptError):
            normalize_receipt(raw_receipt(logs="nope"))

    def test_alias_fields(self):
        receipt = normalize_receipt({"hash": "0xdead", "block": 5, "gasUsed": 1})
        self.assertEqual(receipt.block_number, 5)
        self.assertEqual(receipt.gas_price, 0)
        self.assertEqual(receipt.status, 1)


class LoadReceiptsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def write(self, payload):
        path = self.dir / "receipts.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_list_payload(self):
        path = self.write([raw_receipt(), raw_receipt(status="0x0")])
        self.assertEqual(len(load_receipts(path)), 2)

    def test_wrapped_payload(self):
        path = self.write({"receipts": [raw_receipt()]})
        self.assertEqual(len(load_receipts(path)), 1)

    def test_single_object_payload(self):
        path = self.write(raw_receipt())
        self.assertEqual(len(load_receipts(path)), 1)

    def test_bad_json(self):
        path = self.dir / "broken.json"
        path.write_text("{", encoding="utf-8")
        with self.assertRaises(ReceiptError):
            load_receipts(path)

    def test_missing_file(self):
        with self.assertRaises(ReceiptError):
            load_receipts(self.dir / "nope.json")


class SelectionTest(unittest.TestCase):
    def setUp(self):
        self.receipts = [
            normalize_receipt(raw_receipt(transactionHash="0xaaa", gasUsed="0x10")),
            normalize_receipt(raw_receipt(transactionHash="0xbbb", gasUsed="0x20", status="0x0")),
        ]

    def test_filter_failed(self):
        self.assertEqual([r.tx_hash for r in filter_receipts(self.receipts, True)], ["0xbbb"])

    def test_filter_keeps_all_by_default(self):
        self.assertEqual(len(filter_receipts(self.receipts)), 2)

    def test_sort_by_gas(self):
        self.assertEqual([r.tx_hash for r in sort_by_gas(self.receipts)], ["0xbbb", "0xaaa"])

    def test_summary(self):
        stats = summarize(self.receipts)
        self.assertEqual(stats["count"], 2)
        self.assertEqual(stats["failed"], 1)
        self.assertEqual(stats["gas_used"], 48)
        self.assertEqual(stats["logs"], 4)
