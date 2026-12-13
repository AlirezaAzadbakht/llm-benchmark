#!/usr/bin/env python3
"""Convert every sheet of an .xlsx workbook into a UTF-8 CSV file.

Usage: python3 xlsx2csv.py <workbook.xlsx> <output-directory>

Each sheet is written to <output-directory>/<sheet name>.csv.
"""

import argparse
import csv
import re
import sys
from pathlib import Path

import openpyxl


def safe_filename(name: str) -> str:
    """Replace characters that are invalid in filenames on common OSes."""
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip() or "sheet"


def convert(xlsx_path: Path, out_dir: Path) -> int:
    if not xlsx_path.is_file():
        print(f"error: file not found: {xlsx_path}", file=sys.stderr)
        return 1

    # data_only=True so cached formula values are exported if present.
    workbook = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    for sheet in workbook.worksheets:
        out_path = out_dir / f"{safe_filename(sheet.title)}.csv"
        with open(out_path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            for row in sheet.iter_rows(values_only=True):
                writer.writerow(["" if cell is None else cell for cell in row])
        print(f"wrote {out_path}")

    workbook.close()
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xlsx", type=Path, help="path to the .xlsx workbook")
    parser.add_argument("outdir", type=Path, help="directory for the CSV files")
    args = parser.parse_args()
    sys.exit(convert(args.xlsx, args.outdir))


if __name__ == "__main__":
    main()
