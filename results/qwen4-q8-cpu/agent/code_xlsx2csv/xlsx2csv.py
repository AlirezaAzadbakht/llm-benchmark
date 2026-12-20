#!/usr/bin/env python3
"""Convert each sheet of an .xlsx workbook to a UTF-8 CSV file."""

import argparse
import csv
import sys
from pathlib import Path

from openpyxl import load_workbook


def convert(xlsx_path: Path, out_dir: Path) -> None:
    wb = load_workbook(xlsx_path, read_only=True, data_only=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    for sheet in wb.sheetnames:
        ws = wb[sheet]
        out_path = out_dir / f"{sheet}.csv"
        with out_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            for row in ws.iter_rows(values_only=True):
                writer.writerow(["" if cell is None else cell for cell in row])
        print(f"{sheet} -> {out_path}")
    wb.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xlsx", type=Path, help="path to the .xlsx file")
    parser.add_argument("outdir", type=Path, help="output directory for CSV files")
    args = parser.parse_args()

    if not args.xlsx.is_file():
        parser.error(f"not a file: {args.xlsx}")
    try:
        convert(args.xlsx, args.outdir)
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
