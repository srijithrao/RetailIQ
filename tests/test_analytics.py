from io import BytesIO

import pandas as pd
import pytest

from retailiq.analytics import (
    filter_data,
    filtered_csv_bytes,
    summarize,
    summary_markdown,
)
from retailiq.cleaning import clean_superstore, quality_metrics


def sample_frame():
    return pd.DataFrame({
        "Order ID": ["A", "A", "B", "C"],
        "Order Date": ["2023-01-05", "2023-01-05", "2023-01-10", "2024-01-05"],
        "Customer ID": ["C1", "C1", "C2", "C1"],
        "Customer Name": ["One", "One", "Two", "One"],
        "Segment": ["Consumer", "Consumer", "Corporate", "Consumer"],
        "Region": ["West", "West", "East", "West"],
        "Product ID": ["P1", "P2", "P1", "P1"],
        "Category": ["Furniture", "Technology", "Furniture", "Furniture"],
        "Sub-Category": ["Chairs", "Phones", "Chairs", "Chairs"],
        "Product Name": ["Chair", "Phone", "Chair", "Chair"],
        "Sales": [100, 50, 25, 200],
        "Quantity": [1, 1, 1, 2],
        "Discount": [0.0, 0.1, 0.2, 0.0],
        "Profit": [20, 10, -5, 40],
    })


def test_cleaning_normalizes_categories_and_drops_exact_duplicates():
    raw = sample_frame()
    raw.loc[0, "Region"] = " west "
    raw.loc[0, "Segment"] = " consumer "
    cleaned = clean_superstore(pd.concat([raw, raw.iloc[[0]]], ignore_index=True))
    assert len(cleaned) == 4
    assert set(cleaned["region"]) == {"West", "East"}
    assert set(cleaned["segment"]) == {"Consumer", "Corporate"}
    assert cleaned["order_date"].dtype.kind == "M"


def test_cleaning_drops_invalid_measures_and_non_integer_quantities():
    raw = sample_frame().iloc[:2].copy()
    raw["Quantity"] = raw["Quantity"].astype(float)
    raw["Sales"] = raw["Sales"].astype(object)
    raw.loc[0, "Quantity"] = 1.5
    raw.loc[1, "Sales"] = "not-a-number"
    assert clean_superstore(raw).empty


def test_quality_metrics_distinguish_missing_cells_duplicates_and_exclusions():
    raw = sample_frame()
    raw["City"] = "Seattle"
    raw.loc[0, "City"] = " "
    raw = pd.concat([raw, raw.iloc[[0]]], ignore_index=True)
    cleaned = clean_superstore(raw)
    quality = quality_metrics(raw, cleaned)
    assert quality["original_rows"] == 5
    assert quality["cleaned_rows"] == 4
    assert quality["missing_cells"] == 2
    assert quality["missing_by_column"] == {"City": 2}
    assert quality["duplicates_removed"] == 1
    assert quality["unusable_rows_removed"] == 0


def test_kpis_use_line_sales_and_distinct_order_count():
    frame = clean_superstore(sample_frame())
    result = summarize(frame)
    assert result["revenue"] == 375
    assert result["profit"] == 65
    assert result["profit_margin"] == pytest.approx(65 / 375)
    assert result["orders"] == 3
    assert result["average_order_value"] == 125
    assert result["yoy_growth"] == pytest.approx(1.5)


def test_multi_year_selection_compares_latest_year_to_prior_year():
    frame = clean_superstore(sample_frame().iloc[[0]].assign(
        **{"Order Date": "2022-01-05", "Sales": 50}
    ))
    current = clean_superstore(sample_frame().iloc[[0]].assign(
        **{"Order Date": "2023-01-05", "Sales": 100}
    ))
    latest = clean_superstore(sample_frame().iloc[[0]].assign(
        **{"Order Date": "2024-01-05", "Sales": 200}
    ))
    all_years = pd.concat([frame, current, latest], ignore_index=True)
    assert summarize(all_years)["yoy_growth"] == pytest.approx(1.0)


def test_filters_are_inclusive_and_combine_dimensions():
    frame = clean_superstore(sample_frame())
    selected = filter_data(frame, "2023-01-05", "2023-01-05", "West", "Consumer", "Furniture")
    assert selected["order_id"].tolist() == ["A"]
    assert selected["sales"].sum() == 100


def test_empty_and_zero_revenue_are_safe():
    empty = clean_superstore(sample_frame().iloc[0:0])
    assert summarize(empty) == {
        "revenue": 0.0, "profit": 0.0, "profit_margin": None,
        "orders": 0, "average_order_value": None, "yoy_growth": None,
    }
    frame = clean_superstore(sample_frame().iloc[[0]].assign(Sales=0, Profit=0))
    result = summarize(frame)
    assert result["profit_margin"] is None
    assert result["average_order_value"] == 0


def test_filtered_csv_and_markdown_exports_preserve_calculated_values():
    frame = clean_superstore(sample_frame())
    selected = filter_data(frame, "2023-01-05", "2023-01-05", "West", "Consumer", "All")
    exported = pd.read_csv(BytesIO(filtered_csv_bytes(selected)))
    assert len(exported) == 2
    assert exported["sales"].sum() == 150
    report = summary_markdown(selected)
    assert "- Rows: 2" in report
    assert "- Revenue: $150.00" in report
    assert "- Profit: $30.00" in report
    assert "- Distinct orders: 1" in report


def test_empty_summary_export_uses_clear_date_and_zero_division_labels():
    empty = clean_superstore(sample_frame().iloc[0:0])
    report = summary_markdown(empty)
    assert "- Date range: No matching dates" in report
    assert "- Profit margin: —" in report
    assert "- Average order value: —" in report
