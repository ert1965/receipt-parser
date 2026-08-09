"""Command line entry point for the receipt parser."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from .parser import (
    Receipt,
    ReceiptError,
    filter_receipts,
    load_receipts,
    sort_by_gas,
    summarize,
)

COLUMNS = ("tx_hash", "block_number", "gas_used", "gas_price_wei", "log_count", "status")


def _short_hash(value: str) -> str:
    if len(value) <= 18:
        return value
    return value[:10] + ".." + value[-6:]


def format_table(rows: list[dict]) -> str:
    if not rows:
        return "no receipts matched"
    display = [{**row, "tx_hash": _short_hash(row["tx_hash"])} for row in rows]
    widths = {col: max(len(col), *(len(str(row[col])) for row in display)) for col in COLUMNS}
    lines = ["  ".join(col.ljust(widths[col]) for col in COLUMNS)]
    lines.append("  ".join("-" * widths[col] for col in COLUMNS))
    for row in display:
        lines.append("  ".join(str(row[col]).ljust(widths[col]) for col in COLUMNS))
    return "\n".join(lines)


def format_summary(receipts: list[Receipt]) -> str:
    stats = summarize(receipts)
    return (
        f"{stats['count']} receipts: {stats['failed']} failed, {stats['ok']} ok, "
        f"gas total {stats['gas_used']}, logs {stats['logs']}"
    )


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="receipt",
        description="Summarize transaction receipts: gas used, logs, status.",
    )
    parser.add_argument("receipts", type=Path, help="JSON export of receipts")
    parser.add_argument("--failed-only", action="store_true", help="keep only failed receipts")
    parser.add_argument("--csv", type=Path, default=None, help="write rows to this CSV file")
    parser.add_argument("--limit", type=int, default=0, help="stop after N rows, 0 means all")
    parser.add_argument("--sort", choices=("input", "gas"), default="input", help="row order")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.limit < 0:
        print("limit must be zero or positive", file=sys.stderr)
        return 2
    try:
        receipts = load_receipts(args.receipts)
    except ReceiptError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    selected = filter_receipts(receipts, failed_only=args.failed_only)
    if args.sort == "gas":
        selected = sort_by_gas(selected)
    if args.limit:
        selected = selected[: args.limit]
    rows = [receipt.as_row() for receipt in selected]
    if args.csv:
        write_csv(args.csv, rows)
        print(f"wrote {len(rows)} rows to {args.csv}")
    else:
        print(format_table(rows))
    print(format_summary(selected))
    return 0
