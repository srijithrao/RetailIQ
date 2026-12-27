"""Reusable, testable calculations for RetailIQ dashboard pages."""

import numpy as np
import pandas as pd


def filter_data(
    frame: pd.DataFrame,
    start_date=None,
    end_date=None,
    region: str | None = None,
    segment: str | None = None,
    category: str | None = None,
) -> pd.DataFrame:
    """Apply inclusive dates and optional exact category filters."""
    if frame.empty:
        return frame.copy()
    result = frame.copy()
    dates = pd.to_datetime(result["order_date"], errors="coerce")
    if start_date is not None:
        result = result.loc[dates >= pd.Timestamp(start_date)]
        dates = dates.loc[result.index]
    if end_date is not None:
        result = result.loc[dates < pd.Timestamp(end_date) + pd.Timedelta(days=1)]
    for column, selected in (("region", region), ("segment", segment), ("category", category)):
        if selected and selected != "All":
            result = result.loc[result[column] == selected]
    return result.copy()


def summarize(
    frame: pd.DataFrame,
    comparison_frame: pd.DataFrame | None = None,
) -> dict[str, float | int | None]:
    """Return revenue, profit, margin, distinct orders, AOV and safe YoY growth."""
    empty = frame.empty
    revenue = round(float(frame["sales"].sum()), 2) if not empty else 0.0
    profit = round(float(frame["profit"].sum()), 2) if not empty else 0.0
    orders = int(frame["order_id"].nunique()) if not empty else 0
    margin = profit / revenue if revenue else None
    average_order_value = revenue / orders if orders else None

    yoy_growth = None
    if not empty:
        current_dates = pd.to_datetime(frame["order_date"]).dt.normalize()
        current_start = current_dates.min()
        current_end = current_dates.max()
        if (current_end - current_start).days > 365:
            year_start = pd.Timestamp(year=current_end.year, month=1, day=1)
            current_start = max(current_start, year_start)
        current_period = frame.loc[
            (current_dates >= current_start) & (current_dates <= current_end)
        ]
        previous_start = current_start - pd.DateOffset(years=1)
        previous_end = current_end - pd.DateOffset(years=1)
        comparison = frame if comparison_frame is None else comparison_frame
        comparison_dates = pd.to_datetime(comparison["order_date"])
        previous_window = comparison.loc[
            (comparison_dates >= previous_start)
            & (comparison_dates <= previous_end)
        ]
        previous_revenue = round(float(previous_window["sales"].sum()), 2)
        if previous_revenue:
            current_revenue = round(float(current_period["sales"].sum()), 2)
            yoy_growth = float(np.divide(
                current_revenue - previous_revenue, previous_revenue
            ))

    return {
        "revenue": revenue,
        "profit": profit,
        "profit_margin": margin,
        "orders": orders,
        "average_order_value": average_order_value,
        "yoy_growth": yoy_growth,
    }


def build_insights(frame: pd.DataFrame) -> list[str]:
    """Derive concise observations from the selected rows, never fixed sample claims."""
    if frame.empty:
        return ["No rows match the current filters. Adjust the filters to see insights."]

    insights: list[str] = []
    by_region = frame.groupby("region", dropna=False).agg(
        sales=("sales", "sum"), profit=("profit", "sum")
    )
    if not by_region.empty:
        top = by_region["sales"].idxmax()
        insights.append(
            f"{top} leads selected-region revenue at {by_region.loc[top, 'sales']:,.2f}."
        )

    product = frame.groupby(["product_id", "product_name"], dropna=False).agg(
        sales=("sales", "sum"), profit=("profit", "sum")
    )
    losers = product.loc[product["profit"] < 0].sort_values("profit")
    if not losers.empty:
        name = losers.index[0][1]
        amount = abs(float(losers.iloc[0]["profit"]))
        insights.append(f"{name} has the largest product loss ({amount:,.2f}).")
        insights.append(
            f"Review price, discount, and fulfillment costs for {name}; "
            "it has the largest aggregate loss in these selected rows."
        )
    else:
        insights.append("No product has negative total profit in the selected rows.")

    segment_profit = frame.groupby("segment", dropna=False)["profit"].sum()
    if not segment_profit.empty and segment_profit.max() > 0:
        leader = segment_profit.idxmax()
        insights.append(
            f"Protect profitable demand in {leader} with retention and relevant "
            "cross-sell; it leads selected segments by total profit."
        )

    if frame["discount"].nunique() > 1:
        banded = frame.assign(
            discount_band=pd.cut(
                frame["discount"], bins=[-0.001, 0, 0.2, 0.5, 1],
                labels=["No discount", "1–20%", "21–50%", "Over 50%"],
                include_lowest=True,
            )
        ).groupby("discount_band", observed=True).agg(
            sales=("sales", "sum"), profit=("profit", "sum")
        )
        if len(banded) > 1:
            low = banded["profit"].idxmax()
            high = banded["profit"].idxmin()
            insights.append(
                f"Profit is highest in the {low} discount band and lowest in {high}."
            )
            insights.append(
                f"Review pricing and margin in the {high} discount band; it has "
                "the lowest aggregate profit here. This comparison is descriptive, not causal."
            )
    return insights


def executive_highlights(frame: pd.DataFrame) -> list[dict[str, str]]:
    """Create short, numerically supported highlights from the current selection."""
    if frame.empty:
        return []

    highlights: list[dict[str, str]] = []
    regions = frame.groupby("region", dropna=False).agg(
        revenue=("sales", "sum"), profit=("profit", "sum")
    )
    if not regions.empty:
        leader = regions["revenue"].idxmax()
        highlights.append({
            "title": "Revenue leader",
            "value": str(leader),
            "detail": f"${regions.loc[leader, 'revenue']:,.2f} revenue · "
                      f"${regions.loc[leader, 'profit']:,.2f} profit",
        })

    categories = frame.groupby("category", dropna=False).agg(
        revenue=("sales", "sum"), profit=("profit", "sum")
    )
    categories["margin"] = categories["profit"].div(
        categories["revenue"].where(categories["revenue"] != 0)
    )
    viable_categories = categories.dropna(subset=["margin"])
    if not viable_categories.empty:
        leader = viable_categories["margin"].idxmax()
        highlights.append({
            "title": "Highest category margin",
            "value": str(leader),
            "detail": f"{viable_categories.loc[leader, 'margin']:.1%} margin · "
                      f"${viable_categories.loc[leader, 'revenue']:,.2f} revenue",
        })

    segments = frame.groupby("segment", dropna=False)["profit"].sum()
    if not segments.empty:
        leader = segments.idxmax()
        highlights.append({
            "title": "Profit-leading segment",
            "value": str(leader),
            "detail": f"${segments.loc[leader]:,.2f} total profit",
        })

    products = frame.groupby(["product_id", "product_name"], dropna=False)["profit"].sum()
    loss_products = products.loc[products < 0].sort_values()
    if not loss_products.empty:
        product_name = loss_products.index[0][1]
        highlights.append({
            "title": "Largest product loss",
            "value": str(product_name),
            "detail": f"${abs(float(loss_products.iloc[0])):,.2f} aggregate loss",
        })
    else:
        highlights.append({
            "title": "Loss-making products",
            "value": "None identified",
            "detail": "No product has negative aggregate profit in this selection.",
        })

    discount_profit = frame.groupby("discount", dropna=False)["profit"].sum()
    if discount_profit.nunique() > 1:
        weakest = discount_profit.idxmin()
        weakest_profit = float(discount_profit.loc[weakest])
        money = (
            f"-${abs(weakest_profit):,.2f}"
            if weakest_profit < 0 else f"${weakest_profit:,.2f}"
        )
        highlights.append({
            "title": "Lowest-profit discount level",
            "value": f"{float(weakest):.0%} discount",
            "detail": f"{money} aggregate profit; "
                      "descriptive, not causal.",
        })
    return highlights


def profit_margin_matrix(frame: pd.DataFrame) -> pd.DataFrame:
    """Return category-by-region profit margins, excluding zero-revenue cells."""
    if frame.empty:
        return pd.DataFrame()
    grouped = frame.groupby(["category", "region"], dropna=False).agg(
        sales=("sales", "sum"), profit=("profit", "sum")
    )
    grouped["margin"] = grouped["profit"].div(grouped["sales"].where(grouped["sales"] != 0))
    return grouped["margin"].unstack("region")


def filtered_csv_bytes(frame: pd.DataFrame) -> bytes:
    """Serialize exactly the filtered order lines used by the dashboard."""
    return frame.to_csv(index=False).encode("utf-8")


def summary_markdown(
    frame: pd.DataFrame,
    comparison_frame: pd.DataFrame | None = None,
) -> str:
    """Build the downloadable KPI summary from the same filtered rows as the dashboard."""
    summary = summarize(frame, comparison_frame)
    if frame.empty:
        date_range = "No matching dates"
    else:
        dates = pd.to_datetime(frame["order_date"])
        date_range = f"{dates.min().date()} to {dates.max().date()}"
    margin = (
        "—" if summary["profit_margin"] is None
        else f"{summary['profit_margin']:.1%}"
    )
    aov = (
        "—" if summary["average_order_value"] is None
        else f"${summary['average_order_value']:,.2f}"
    )
    yoy = "—" if summary["yoy_growth"] is None else f"{summary['yoy_growth']:.1%}"
    highlights = executive_highlights(frame)
    return "\n".join([
        "# RetailIQ filtered summary",
        "",
        f"- Rows: {len(frame):,}",
        f"- Date range: {date_range}",
        f"- Revenue: ${summary['revenue']:,.2f}",
        f"- Profit: ${summary['profit']:,.2f}",
        f"- Profit margin: {margin}",
        f"- Distinct orders: {summary['orders']:,}",
        f"- Average order value: {aov}",
        f"- Year-over-year revenue growth: {yoy}",
        "",
        "## Data-led highlights",
        *[
            f"- {item['title']}: {item['value']} — {item['detail']}"
            for item in highlights
        ],
    ])


def pareto_table(frame: pd.DataFrame) -> pd.DataFrame:
    """Rank products by revenue and calculate cumulative revenue share."""
    if frame.empty:
        return pd.DataFrame(columns=["product_id", "product_name", "sales", "profit",
                                     "revenue_share", "cumulative_share"])
    result = (
        frame.groupby(["product_id", "product_name"], as_index=False, dropna=False)
        .agg(sales=("sales", "sum"), profit=("profit", "sum"))
        .sort_values("sales", ascending=False)
    )
    total_sales = float(result["sales"].sum())
    result["revenue_share"] = result["sales"] / total_sales if total_sales else 0.0
    result["cumulative_share"] = result["revenue_share"].cumsum()
    return result
