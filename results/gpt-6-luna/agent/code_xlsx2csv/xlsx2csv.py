#!/usr/bin/env python3
import argparse
import csv
from pathlib import Path

from openpyxl import load_workbook


def convert_workbook(input_path: Path, output_dir: Path) -> None:
    workbook = load_workbook(input_path, read_only=True, data_only=False)
    output_dir.mkdir(parents=True, exist_ok=True)

    for worksheet in workbook.worksheets:
        output_path = output_dir / f"{worksheet.title}.csv"
        with output_path.open("w", encoding="utf-8", newline="") as csv_file:
            writer = csv.writer(csv_file)
            writer.writerows(worksheet.iter_rows(values_only=True))

    workbook.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Write one UTF-8 CSV file for each worksheet in an XLSX workbook."
    )
    parser.add_argument("xlsx_path", type=Path, help="Path to the input .xlsx workbook")
    parser.add_argument("output_directory", type=Path, help="Directory for the CSV files")
    arguments = parser.parse_args()

    convert_workbook(arguments.xlsx_path, arguments.output_directory)


if __name__ == "__main__":
    main()
