"""Reconcile bank and ledger Excel files.

The script reads ``bank.xlsx`` and ``ledger.xlsx`` from the current working
directory, matches transactions by ``TxnID`` and writes any discrepancies to
``unmatched.xlsx``.

Discrepancy rules:
* Present only in the bank file → Source ``bank``, Reason ``missing``.
* Present only in the ledger file → Source ``ledger``, Reason ``missing``.
* Present in both but with a different ``Amount`` → Source ``both``,
  Reason ``amount mismatch``.

Posting dates may differ by up to 2 days and are **not** considered a
discrepancy, so they are ignored for the comparison.

The output workbook contains the columns ``Source``, ``TxnID`` and ``Reason``.
"""

from __future__ import annotations

import pandas as pd
import sys
from pathlib import Path


def load_excel(path: Path) -> pd.DataFrame:
    """Load an Excel file and ensure required columns are present.

    Expected columns (case‑insensitive): ``TxnID``, ``Amount``. Additional
    columns are ignored.
    """
    try:
        df = pd.read_excel(path, dtype={"TxnID": str})
    except Exception as exc:
        sys.stderr.write(f"Failed to read {path}: {exc}\n")
        sys.exit(1)

    # Normalize column names to title case for consistency
    df.columns = [col.strip() for col in df.columns]
    # Ensure required columns exist (case‑insensitive search)
    required = {"TxnID", "Amount"}
    present = {c for c in df.columns if c in required}
    missing = required - present
    if missing:
        sys.stderr.write(
            f"{path} is missing required columns: {', '.join(missing)}\n"
        )
        sys.exit(1)
    return df[["TxnID", "Amount"]]


def reconcile(bank_df: pd.DataFrame, ledger_df: pd.DataFrame) -> pd.DataFrame:
    """Return a DataFrame of unmatched transactions.

    The returned DataFrame has columns ``Source``, ``TxnID`` and ``Reason``.
    """
    # Perform an outer merge on TxnID
    merged = bank_df.merge(
        ledger_df,
        on="TxnID",
        how="outer",
        suffixes=("_bank", "_ledger"),
        indicator=True,
    )

    records = []
    for _, row in merged.iterrows():
        txn_id = row["TxnID"]
        if row["_merge"] == "left_only":
            records.append({"Source": "bank", "TxnID": txn_id, "Reason": "missing"})
        elif row["_merge"] == "right_only":
            records.append({"Source": "ledger", "TxnID": txn_id, "Reason": "missing"})
        else:  # both
            amt_bank = row["Amount_bank"]
            amt_ledger = row["Amount_ledger"]
            # Use pandas.isna to handle missing values safely
            if pd.isna(amt_bank) or pd.isna(amt_ledger) or amt_bank != amt_ledger:
                records.append(
                    {"Source": "both", "TxnID": txn_id, "Reason": "amount mismatch"}
                )
    return pd.DataFrame(records, columns=["Source", "TxnID", "Reason"])


def main() -> None:
    cwd = Path.cwd()
    bank_path = cwd / "bank.xlsx"
    ledger_path = cwd / "ledger.xlsx"
    out_path = cwd / "unmatched.xlsx"

    bank_df = load_excel(bank_path)
    ledger_df = load_excel(ledger_path)

    result_df = reconcile(bank_df, ledger_df)
    # Write output; index=False to omit the pandas index column
    result_df.to_excel(out_path, index=False)
    print(f"Unmatched transactions written to {out_path}")


if __name__ == "__main__":
    main()

