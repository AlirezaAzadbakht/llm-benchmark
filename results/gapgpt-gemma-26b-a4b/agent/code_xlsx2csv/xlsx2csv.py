import argparse
import pandas as pd
import os
import sys

def main():
    parser = argparse.ArgumentParser(description="Convert XLSX sheets to CSV files.")
    parser.add_argument("xlsx_path", help="Path to the input .xlsx file")
    parser.add_argument("output_dir", help="Directory to save the CSV files")

    args = parser.parse_args()

    if not os.path.exists(args.xlsx_path):
        print(f"Error: File {args.xlsx_path} not found.")
        sys.exit(1)

    if not os.path.exists(args.output_dir):
        os.makedirs(args.output_dir)

    try:
        xls = pd.ExcelFile(args.xlsx_path)
        for sheet_name in xls.sheet_names:
            df = pd.read_excel(xls, sheet_name=sheet_name)
            output_filename = f"{sheet_name}.csv"
            output_path = os.path.join(args.output_dir, output_filename)
            df.to_csv(output_path, index=False, encoding="utf-8")
            print(f"Saved: {output_path}")
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
