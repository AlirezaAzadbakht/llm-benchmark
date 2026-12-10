#!/usr/bin/env python3

"""Convert `employees_fa.csv` to `employees.xlsx` with RTL sheet,
header row bold, and Salary column numeric formatted with thousand separator.

The CSV contains Persian digits; they are converted to Western digits before
writing to Excel.
"""

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, numbers
from pathlib import Path

# Mapping of Persian/Arabic-Indic digits to Western digits
PERSIAN_DIGITS = {
    "۰": "0",
    "۱": "1",
    "۲": "2",
    "۳": "3",
    "۴": "4",
    "۵": "5",
    "۶": "6",
    "۷": "7",
    "۸": "8",
    "۹": "9",
}

def persian_to_int(text: str) -> int:
    """Convert a string with Persian digits to an integer.

    Any non‑digit characters (such as commas) are ignored.
    """
    # Replace Persian digits with Western equivalents
    translated = "".join(PERSIAN_DIGITS.get(ch, ch) for ch in text)
    # Remove any commas or other grouping separators
    cleaned = translated.replace(",", "").strip()
    return int(cleaned)

def main():
    csv_path = Path("employees_fa.csv")
    excel_path = Path("employees.xlsx")

    # Read CSV; it uses Persian commas as separators already CSV default is comma
    df = pd.read_csv(csv_path)

    # Convert the Salary column (named "حقوق") to integers
    if "حقوق" in df.columns:
        df["حقوق"] = df["حقوق"].apply(persian_to_int)
    else:
        raise KeyError("Column 'حقوق' not found in CSV")

    # Write to Excel using pandas (engine openpyxl)
    df.to_excel(excel_path, index=False, sheet_name="Sheet1")

    # Load workbook to apply RTL and styling
    wb = load_workbook(excel_path)
    ws = wb.active

    # Set sheet direction right‑to‑left
    ws.sheet_view.rightToLeft = True

    # Make header row bold
    header_font = Font(bold=True)
    for cell in ws[1]:
        cell.font = header_font

    # Apply number format to the Salary column
    # Find the column index of "حقوق"
    salary_col = None
    for idx, cell in enumerate(ws[1], start=1):
        if cell.value == "حقوق":
            salary_col = idx
            break
    if salary_col is not None:
        number_format = "#,##0"
        for row in ws.iter_rows(min_row=2, min_col=salary_col, max_col=salary_col):
            for cell in row:
                cell.number_format = number_format
    else:
        raise KeyError("Salary column 'حقوق' not found in worksheet")

    wb.save(excel_path)


if __name__ == "__main__":
    main()

