import argparse
import csv
import os

from openpyxl import load_workbook


def main():
    parser = argparse.ArgumentParser(description='Convert an .xlsx workbook to one CSV per sheet.')
    parser.add_argument('xlsx_path', help='Path to the input .xlsx file')
    parser.add_argument('output_dir', help='Directory where CSV files will be written')
    args = parser.parse_args()

    os.makedirs(args.output_dir, exist_ok=True)
    wb = load_workbook(args.xlsx_path, read_only=True, data_only=True)

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        csv_path = os.path.join(args.output_dir, f'{sheet_name}.csv')
        with open(csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            for row in ws.rows:
                writer.writerow([cell.value if cell.value is not None else '' for cell in row])
        print(f'Wrote {csv_path}')

    wb.close()


if __name__ == '__main__':
    main()
