# receipt-parser

Parse JSON-RPC transaction receipts, print gas used and log counts, and export
the rows to CSV. Standard library only: no node, no web3 client, no requests.

## Quick start

```sh
git clone https://github.com/ert1965/receipt-parser
cd receipt-parser
python -m receipt.cli receipts.json --failed-only
```

```text
tx_hash                block       gas_used  logs  status
0x9f2c4a1d..b1c9d0     18442011       51234     3  failed
0x1b7e0d9c..3e2d4f     18442044       21000     0  ok
2 receipts: 1 failed, 1 ok, gas total 72234, logs 3
```

## How it works

- Accepts a JSON file that is a list of receipts, a single receipt object, or
  an object with a `receipts` key.
- Decodes hex and decimal quantities (`0x5208`, `"21000"`) into integers.
- Counts the entries in `logs` and marks a receipt failed when `status` is
  `0x0` or `0`. A missing `status` counts as success, matching pre-Byzantium
  receipts that never carried the field.
- Fee per receipt is `gasUsed * effectiveGasPrice`, kept in wei.

## Options

| Flag | Default | Meaning |
| --- | --- | --- |
| `--failed-only` | off | keep only receipts whose status is failed |
| `--csv PATH` | off | write rows to PATH instead of the table |
| `--limit N` | 0 | stop after N rows, 0 means every receipt |
| `--sort gas` | input | order rows by gas used, highest first |

Exit codes: `0` parse ok, `1` unreadable or malformed input, `2` bad arguments.

## Output formats

`--csv out/rows.csv` writes a header and one row per receipt:

```text
tx_hash,block_number,gas_used,gas_price_wei,log_count,status
0x9f2c4a1d..b1c9d0,18442011,51234,12000000000,3,failed
```

## Project layout

```text
receipt/parser.py   decoding, normalization, filtering, summary
receipt/cli.py      argparse entry point, table and CSV writers
tests/              unittest coverage for both modules
```

## Development

```sh
python -m unittest discover -s tests -v
```

## Limits

Receipts come from a file, not a node. Everything is held in memory, so a few
hundred thousand rows is the practical ceiling for one run.

MIT licensed, see LICENSE.
