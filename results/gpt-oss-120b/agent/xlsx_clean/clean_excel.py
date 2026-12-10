"""Clean messy.xlsx and save as clean.xlsx.

The source file has two title rows before the actual header, duplicate rows,
names with leading/trailing whitespace, and dates stored as text in various
formats. This script removes the extraneous rows, trims whitespace, parses the
date column into proper Excel dates, drops exact duplicate rows, and writes the
result to ``clean.xlsx`` with the header ``Name, Date, Amount`` in the first row.
"""

import pandas as pd

def main():
    # Load without a header to keep the title rows
    df = pd.read_excel("messy.xlsx", header=None, engine="openpyxl")

    # The real header is the third row (index 2)
    header = df.iloc[2]
    df = df[3:]  # data starts after the header row
    df.columns = header

    # Trim whitespace from string columns (Name column expected)
    if "Name" in df.columns:
        df["Name"] = df["Name"].astype(str).str.strip()

    # Convert Date column to datetime, coerce errors (e.g., "28 Oct 2025")
    if "Date" in df.columns:
        df["Date"] = pd.to_datetime(df["Date"], errors="coerce")

    # Drop rows where any of the key columns are missing (optional sanity)
    df = df.dropna(subset=["Name", "Date", "Amount"], how="any")

    # Remove exact duplicate rows
    df = df.drop_duplicates()

    # Write to Excel preserving date format
    df.to_excel("clean.xlsx", index=False, engine="openpyxl")

if __name__ == "__main__":
    main()

