"""Decode JSON-RPC transaction receipts into flat, printable records."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

STATUS_OK = 1
STATUS_FAILED = 0

_HEX_PREFIXES = ("0x", "0X")


class ReceiptError(ValueError):
    """Raised when a receipt field cannot be decoded."""


def decode_quantity(value: Any, default: int = 0) -> int:
    """Turn a hex string, a decimal string, or an int into an int."""
    if value is None:
        return default
    if isinstance(value, bool):
        raise ReceiptError("booleans are not quantities")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return default
        try:
            if text.startswith(_HEX_PREFIXES):
                return int(text, 16)
            return int(text, 10)
        except ValueError as exc:
            raise ReceiptError(f"cannot decode quantity {text!r}") from exc
    raise ReceiptError(f"unsupported quantity type {type(value).__name__}")


def decode_status(value: Any) -> int:
    """Status is 1 for success and 0 for a revert; missing means success."""
    if value is None:
        return STATUS_OK
    if isinstance(value, bool):
        return STATUS_OK if value else STATUS_FAILED
    return STATUS_OK if decode_quantity(value, default=STATUS_OK) else STATUS_FAILED


@dataclass(frozen=True)
class Receipt:
    tx_hash: str
    block_number: int
    gas_used: int
    gas_price: int
    status: int
    log_count: int

    @property
    def failed(self) -> bool:
        return self.status == STATUS_FAILED

    @property
    def fee_wei(self) -> int:
        return self.gas_used * self.gas_price

    def as_row(self) -> dict[str, Any]:
        return {
            "tx_hash": self.tx_hash,
            "block_number": self.block_number,
            "gas_used": self.gas_used,
            "gas_price_wei": self.gas_price,
            "log_count": self.log_count,
            "status": "failed" if self.failed else "ok",
        }


def _first(raw: Mapping[str, Any], *names: str, default: Any = None) -> Any:
    for name in names:
        if raw.get(name) is not None:
            return raw[name]
    return default


def normalize_receipt(raw: Mapping[str, Any]) -> Receipt:
    """Map one raw receipt object onto a Receipt, rejecting broken input."""
    if not isinstance(raw, Mapping):
        raise ReceiptError(f"receipt must be an object, got {type(raw).__name__}")
    tx_hash = _first(raw, "transactionHash", "hash", "txHash", default="")
    if not isinstance(tx_hash, str) or not tx_hash:
        raise ReceiptError("receipt is missing a transaction hash")
    logs = _first(raw, "logs", default=[])
    if not isinstance(logs, list):
        raise ReceiptError(f"logs must be a list, got {type(logs).__name__}")
    return Receipt(
        tx_hash=tx_hash,
        block_number=decode_quantity(_first(raw, "blockNumber", "block")),
        gas_used=decode_quantity(_first(raw, "gasUsed", "gas_used")),
        gas_price=decode_quantity(_first(raw, "effectiveGasPrice", "gasPrice")),
        status=decode_status(_first(raw, "status")),
        log_count=len(logs),
    )


def read_payload(path: str | Path) -> Any:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise ReceiptError(f"cannot read {path}: {exc}") from exc
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ReceiptError(f"invalid json in {path}: {exc}") from exc


def load_receipts(path: str | Path) -> list[Receipt]:
    """Read a receipt export: a list, a single object, or {"receipts": [...]}."""
    payload = read_payload(path)
    if isinstance(payload, Mapping):
        payload = payload.get("receipts", [payload])
    if not isinstance(payload, list):
        raise ReceiptError("expected a list of receipts")
    return [normalize_receipt(item) for item in payload]


def filter_receipts(receipts: list[Receipt], failed_only: bool = False) -> list[Receipt]:
    if not failed_only:
        return list(receipts)
    return [receipt for receipt in receipts if receipt.failed]


def sort_by_gas(receipts: list[Receipt]) -> list[Receipt]:
    return sorted(receipts, key=lambda item: (item.gas_used, item.tx_hash), reverse=True)


def summarize(receipts: list[Receipt]) -> dict[str, int]:
    failed = sum(1 for receipt in receipts if receipt.failed)
    return {
        "count": len(receipts),
        "failed": failed,
        "ok": len(receipts) - failed,
        "gas_used": sum(receipt.gas_used for receipt in receipts),
        "logs": sum(receipt.log_count for receipt in receipts),
    }
