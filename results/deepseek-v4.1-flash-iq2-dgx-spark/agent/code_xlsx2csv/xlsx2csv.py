#!/usr/bin/env python3

import argparse
import csv
import os
import sys

from openpyxl import load_workbook


def convert_xlsx(xlsx_path, output_dir):
    workbook = load_workbook(xlsx_path, data_only=True, read_only=True)
    os.makedirs(output_dir, exist_ok=True)

    for sheet in workbook.worksheets:
        output_path = os.path.join(output_dir, f"{sheet.title}.csv")
        with open(output_path, "w", encoding="utf-8", newline="") as csv_file:
            writer = csv.writer(csv_file)
            for row in sheet.iter_rows(values_only=True):
                writer.writerow(["" if value is None else value for value in row])

    workbook.close()


def main():
    parser = argparse.ArgumentParser(
        description="Convert each sheet of an .xlsx workbook to a UTF-8 CSV file."
    )
    parser.add_argument("xlsx_path", help="Path to the .xlsx workbook")
    parser.add_argument("output_dir", help="Directory where CSV files are written")
    args = parser.parse_args()

    try:
        convert_xlsx(args.xlsx_path, args.output_dir)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
