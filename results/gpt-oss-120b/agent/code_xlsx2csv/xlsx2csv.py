#!/usr/bin/env python3

"""Convert each sheet in an Excel .xlsx file to a separate UTF-8 CSV file.

Usage:
    python xlsx2csv.py <input.xlsx> <output_dir>

The script reads the workbook using pandas and writes one CSV per sheet
named ``<sheet name>.csv`` into the specified output directory. Sheet names
are sanitized to be safe as filenames (forward slashes and backslashes are
replaced with underscores). The CSV files are written without the pandas
index column and with UTF‑8 encoding.
"""

import sys
import os
import pathlib
import argparse
import pandas as pd


def sanitize_filename(name: str) -> str:
    """Return a filename‑safe version of ``name``.

    Replaces path separators and illegal characters with underscores.
    """
    # Basic sanitisation: replace directory separators and null characters
    return name.replace("/", "_").replace("\\", "_")


def xlsx_to_csv(input_path: pathlib.Path, output_dir: pathlib.Path) -> None:
    """Convert each sheet of *input_path* to CSV files in *output_dir*.

    Parameters
    ----------
    input_path: Path to the .xlsx file.
    output_dir: Directory where CSV files will be written.
    """
    # Ensure output directory exists
    output_dir.mkdir(parents=True, exist_ok=True)

    # Read all sheets
    try:
        sheets = pd.read_excel(input_path, sheet_name=None)
    except Exception as e:
        sys.exit(f"Failed to read '{input_path}': {e}")

    for sheet_name, df in sheets.items():
        safe_name = sanitize_filename(str(sheet_name)) or "sheet"
        csv_path = output_dir / f"{safe_name}.csv"
        try:
            df.to_csv(csv_path, index=False, encoding="utf-8")
        except Exception as e:
            sys.exit(f"Failed to write CSV for sheet '{sheet_name}': {e}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Convert .xlsx sheets to CSV files.")
    parser.add_argument("xlsx_path", type=pathlib.Path, help="Path to the input .xlsx file")
    parser.add_argument("out_dir", type=pathlib.Path, help="Directory to store CSV files")
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args()
    if not args.xlsx_path.is_file():
        sys.exit(f"Input file does not exist: {args.xlsx_path}")
    xlsx_to_csv(args.xlsx_path, args.out_dir)


if __name__ == "__main__":
    main()

