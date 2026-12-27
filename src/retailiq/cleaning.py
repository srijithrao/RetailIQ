"""Input loading and documented, repeatable Sample Superstore cleaning."""

from pathlib import Path
import re

import numpy as np
import pandas as pd


ALIASES = {
    "order id": "order_id",
    "order date": "order_date",
    "ship date": "ship_date",
    "ship mode": "ship_mode",
    "customer id": "customer_id",
    "customer name": "customer_name",
    "product id": "product_id",
    "product name": "product_name",
    "sub-category": "sub_category",
    "sub category": "sub_category",
    "postal code": "postal_code",
    "row id": "source_row_id",
}
REQUIRED_COLUMNS = {
    "order_id", "order_date", "customer_id", "customer_name", "segment",
    "region", "product_id", "category", "sub_category", "product_name",
    "sales", "quantity", "discount", "profit",
}
TEXT_COLUMNS = (
    "order_id", "ship_mode", "customer_id", "customer_name", "segment",
    "country", "city", "state", "postal_code", "region", "product_id",
    "category", "sub_category", "product_name",
)
NUMERIC_COLUMNS = ("sales", "quantity", "discount", "profit")
CATEGORY_COLUMNS = ("ship_mode", "segment", "region", "category", "sub_category")


def _column_name(value: object) -> str:
    """Convert source headers (including underscores and irregular spaces) consistently."""
    return re.sub(r"\s+", " ", str(value).strip().lower().replace("_", " "))


def clean_superstore(frame: pd.DataFrame) -> pd.DataFrame:
    """Standardize source fields and remove only unusable or exact duplicate rows.

    Required IDs/dates/measures are not safely inferable: rows missing them are
    excluded. Optional labels become "Unknown"; no sales or profit is imputed.
    """
    data = frame.copy()
    normalized = {_column_name(col): col for col in data.columns}
    rename = {}
    for normalized_name, original in normalized.items():
        target = ALIASES.get(normalized_name, normalized_name.replace(" ", "_"))
        rename[original] = target
    data = data.rename(columns=rename)
    if data.columns.duplicated().any():
        data = data.loc[:, ~data.columns.duplicated()]

    missing = REQUIRED_COLUMNS.difference(data.columns)
    if missing:
        raise ValueError(f"Dataset is missing required columns: {', '.join(sorted(missing))}")

    data = data.drop_duplicates().copy()
    data["order_date"] = pd.to_datetime(data["order_date"], errors="coerce")
    if "ship_date" in data.columns:
        data["ship_date"] = pd.to_datetime(data["ship_date"], errors="coerce")

    for column in TEXT_COLUMNS:
        if column in data.columns:
            data[column] = data[column].astype("string").str.strip()
            data[column] = data[column].replace("", pd.NA)

    for column in NUMERIC_COLUMNS:
        data[column] = pd.to_numeric(data[column], errors="coerce")

    # Category spelling/case inconsistencies are unified without guessing names.
    for column in CATEGORY_COLUMNS:
        if column in data.columns:
            data[column] = data[column].astype("string").str.strip()
            data[column] = data[column].str.replace(r"\s+", " ", regex=True)
            data[column] = data[column].str.title()
            data[column] = data[column].fillna("Unknown")
    for column in TEXT_COLUMNS:
        if column in data.columns:
            data[column] = data[column].fillna("Unknown")

    required_values = ["order_id", "customer_id", "product_id", "order_date",
                       "sales", "quantity", "discount", "profit"]
    data = data.dropna(subset=required_values)
    finite_rows = np.isfinite(data[list(NUMERIC_COLUMNS)]).all(axis=1)
    whole_quantities = data["quantity"].mod(1).eq(0)
    data = data.loc[finite_rows & whole_quantities & (data["quantity"] > 0)].copy()

    # Postal codes are identifiers, not measurements; preserve leading zeroes.
    if "postal_code" in data.columns:
        data["postal_code"] = data["postal_code"].fillna("Unknown")
    if "country" not in data.columns:
        data["country"] = "Unknown"
    if "ship_mode" not in data.columns:
        data["ship_mode"] = "Unknown"
    data["order_id"] = data["order_id"].astype(str)
    data["customer_id"] = data["customer_id"].astype(str)
    data["product_id"] = data["product_id"].astype(str)
    data["quantity"] = data["quantity"].astype("int64")
    data["sales"] = data["sales"].astype(float)
    data["discount"] = data["discount"].astype(float)
    data["profit"] = data["profit"].astype(float)
    return data.reset_index(drop=True)


def read_source(path: str | Path) -> pd.DataFrame:
    """Read CSV or Excel source without modifying it; choose Orders in Tableau's workbook."""
    source = Path(path)
    suffix = source.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(source, dtype="string")
    elif suffix in {".xls", ".xlsx"}:
        book = pd.ExcelFile(source)
        sheet = "Orders" if "Orders" in book.sheet_names else book.sheet_names[0]
        return pd.read_excel(book, sheet_name=sheet, dtype="string")
    else:
        raise ValueError("Choose a CSV, XLS, or XLSX file.")


def quality_metrics(source: pd.DataFrame, cleaned: pd.DataFrame) -> dict:
    """Summarize source missing cells and the rows removed by the cleaning pipeline."""
    missing_mask = source.isna()
    for column in source.select_dtypes(include=["object", "string"]).columns:
        missing_mask[column] |= source[column].astype("string").str.strip().eq("").fillna(False)
    duplicates = int(source.duplicated().sum())
    return {
        "original_rows": int(len(source)),
        "cleaned_rows": int(len(cleaned)),
        "missing_cells": int(missing_mask.sum().sum()),
        "duplicates_removed": duplicates,
        "unusable_rows_removed": max(0, int(len(source) - duplicates - len(cleaned))),
        "missing_by_column": (
            missing_mask.sum().loc[lambda values: values > 0]
            .sort_values(ascending=False)
            .astype(int)
            .to_dict()
        ),
    }


def load_source(path: str | Path) -> pd.DataFrame:
    """Load CSV or Excel source and return its cleaned order lines."""
    return clean_superstore(read_source(path))
