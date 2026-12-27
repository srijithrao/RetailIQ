"""Streamlit entry point for RetailIQ."""

import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv
from plotly.subplots import make_subplots
from sqlalchemy.engine import Engine
from sqlalchemy import inspect, text
from sqlalchemy.exc import SQLAlchemyError

ROOT = Path(__file__).parent
from retailiq.analytics import (
    executive_highlights,
    filter_data,
    filtered_csv_bytes,
    pareto_table,
    profit_margin_matrix,
    summarize,
    summary_markdown,
)
from retailiq.cleaning import clean_superstore, quality_metrics, read_source
from retailiq.database import active_database_label, database_url, load_frame, make_engine
from retailiq.sql_analysis import query_definitions


DEMO_DATA = ROOT / "data" / "synthetic_superstore.csv"
DEMO_DATABASE_URL = "sqlite:///data/retailiq_demo.db"
NAVY = "#142B4A"
TEAL = "#0F766E"
SLATE = "#475569"
COLORS = [NAVY, TEAL, "#3B82A0", "#8AA6B8", "#D59B38"]

load_dotenv(ROOT / ".env")
DEMO_MODE = os.getenv("RETAILIQ_DEMO_MODE", "true").strip().lower() not in {
    "0", "false", "no", "off"
}
st.set_page_config(
    page_title="RetailIQ | Retail Intelligence",
    page_icon="R",
    layout="wide",
    initial_sidebar_state="auto",
)
st.markdown(
    """
    <style>
    html, body, [class*="css"] {
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      color: #172B45;
    }
    .block-container { max-width: 1540px; padding-top: 1.15rem; padding-bottom: 1.4rem; }
    h1, h2, h3 { letter-spacing: -.025em; color: #142B4A; }
    h1 { font-size: clamp(1.7rem, 3vw, 2.25rem); }
    [data-testid="stMetric"] {
      box-sizing: border-box; height: 100%; min-height: 98px;
      padding: .8rem 1rem; border: 1px solid #E1E8EF;
      border-radius: 12px; background: #FFFFFF; overflow-wrap: anywhere;
    }
    [data-testid="stMetricLabel"] { color: #475569; font-size: .82rem; }
    [data-testid="stMetricValue"] { color: #142B4A; font-size: clamp(1.15rem, 2.1vw, 1.75rem); }
    [data-testid="stMetricDelta"] { font-size: .8rem; }
    [data-testid="stSidebar"] { border-right: 1px solid #E1E8EF; }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { margin-bottom: .35rem; }
    [data-testid="stRadio"] label { padding-top: .16rem; padding-bottom: .16rem; }
    div.stButton > button, div.stDownloadButton > button {
      border-radius: 8px; border-color: #CBD5E1; font-weight: 600;
    }
    div.stButton > button[kind="primary"] { background: #0F766E; border-color: #0F766E; }
    [data-testid="stVerticalBlockBorderWrapper"] { border-color: #E1E8EF; border-radius: 12px; }
    [data-testid="stDataFrame"] { border: 1px solid #E1E8EF; border-radius: 8px; }
    .stHorizontalBlock { gap: .85rem; }
    @media (max-width: 760px) {
      .block-container { padding: .8rem .7rem 1rem; }
      .stHorizontalBlock { flex-wrap: wrap; gap: .7rem; }
      .stHorizontalBlock > [data-testid="column"] { min-width: min(100%, 270px); }
      [data-testid="stMetric"] { min-height: 86px; padding: .7rem; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def load_default():
    raw = read_source(DEMO_DATA)
    cleaned = clean_superstore(raw)
    return cleaned, quality_metrics(raw, cleaned)


@st.cache_resource(show_spinner="Preparing the read-only demo database...")
def initialize_demo_database() -> Engine:
    data, _ = load_default()
    engine = make_engine(DEMO_DATABASE_URL)
    load_frame(engine, data)
    return engine


def compact_money(value):
    if value is None or pd.isna(value):
        return "—"
    amount = float(value)
    sign = "-" if amount < 0 else ""
    amount = abs(amount)
    for threshold, suffix in ((1_000_000_000, "B"), (1_000_000, "M"), (1_000, "K")):
        if abs(amount) >= threshold:
            return f"{sign}${amount / threshold:,.2f}{suffix}"
    return f"{sign}${amount:,.2f}"


def percentage(value):
    return "—" if value is None or pd.isna(value) else f"{value:.1%}"


def chart_layout(fig, height=350, currency_axis=None):
    fig.update_layout(
        height=height,
        autosize=True,
        margin=dict(l=12, r=12, t=42, b=22),
        font=dict(family="Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
                  color=SLATE, size=12),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        legend_title_text="",
        hoverlabel=dict(
            bgcolor="#142B4A", bordercolor="#142B4A",
            font=dict(color="#FFFFFF", family="Inter, sans-serif", size=12),
            namelength=-1,
        ),
    )
    fig.update_xaxes(showgrid=False, automargin=True, color=SLATE, title_font_color=NAVY)
    fig.update_yaxes(
        gridcolor="#E8EDF2", zerolinecolor="#B8C6D3", automargin=True,
        color=SLATE, title_font_color=NAVY,
    )
    if currency_axis == "x":
        fig.update_xaxes(tickprefix="$", tickformat="~s")
    elif currency_axis == "y":
        fig.update_yaxes(tickprefix="$", tickformat="~s")
    return fig


def show_kpis(frame, comparison_frame):
    kpi = summarize(frame, comparison_frame)
    items = [
        ("Revenue", compact_money(kpi["revenue"]), "Sum of order-line sales"),
        ("Profit", compact_money(kpi["profit"]), "Sum of order-line profit"),
        ("Profit margin", percentage(kpi["profit_margin"]), "Profit divided by revenue"),
        ("Orders", f"{kpi['orders']:,}", "Distinct order IDs"),
        ("Average order value", compact_money(kpi["average_order_value"]),
         "Revenue divided by distinct orders"),
        ("YoY revenue", percentage(kpi["yoy_growth"]),
         "Comparable prior-year period; unavailable when no prior revenue exists"),
    ]
    for start in range(0, len(items), 3):
        columns = st.columns(3)
        for column, (label, value, help_text) in zip(columns, items[start:start + 3]):
            column.metric(label, value, help=help_text)


def show_executive_overview(frame):
    st.subheader("Executive summary")
    highlights = executive_highlights(frame)
    for start in range(0, len(highlights), 3):
        columns = st.columns(3)
        for column, item in zip(columns, highlights[start:start + 3]):
            with column.container(border=True):
                st.caption(item["title"])
                st.markdown(f"**{item['value']}**")
                st.caption(item["detail"])

    monthly = frame.assign(
        month=pd.to_datetime(frame["order_date"]).dt.to_period("M").dt.to_timestamp()
    ).groupby("month", as_index=False).agg(
        Revenue=("sales", "sum"), Profit=("profit", "sum")
    )
    left, right = st.columns(2)
    with left:
        st.subheader("Monthly revenue")
        fig = px.line(monthly, x="month", y="Revenue", markers=True,
                      color_discrete_sequence=[TEAL])
        fig.update_traces(
            line_width=2.5,
            hovertemplate="%{x|%b %Y}<br>Revenue: $%{y:,.2f}<extra></extra>",
        )
        st.plotly_chart(chart_layout(fig, currency_axis="y"),
                        width="stretch", config={"responsive": True})
    with right:
        st.subheader("Monthly profit")
        fig = px.bar(monthly, x="month", y="Profit", color_discrete_sequence=[NAVY])
        fig.update_traces(hovertemplate="%{x|%b %Y}<br>Profit: $%{y:,.2f}<extra></extra>")
        fig.add_hline(y=0, line_color="#64748B", line_width=1)
        st.plotly_chart(chart_layout(fig, currency_axis="y"),
                        width="stretch", config={"responsive": True})

    regions = frame.groupby("region", as_index=False).agg(
        Revenue=("sales", "sum"), Profit=("profit", "sum"),
        Orders=("order_id", "nunique")
    )
    regions["Profit margin"] = regions["Profit"].div(
        regions["Revenue"].where(regions["Revenue"] != 0)
    )
    left, right = st.columns(2)
    with left:
        st.subheader("Regional performance comparison")
        fig = px.bar(
            regions.sort_values("Revenue"), x="Revenue", y="region", orientation="h",
            color="Profit margin", color_continuous_scale=["#B4534B", "#F8FAFC", TEAL],
            color_continuous_midpoint=0,
            hover_data={"Revenue": ":$,.2f", "Profit": ":$,.2f",
                        "Profit margin": ":.1%", "Orders": ":,"},
        )
        st.plotly_chart(chart_layout(fig, currency_axis="x"),
                        width="stretch", config={"responsive": True})
    with right:
        st.subheader("Customer segments")
        segments = frame.groupby("segment", as_index=False).agg(
            Revenue=("sales", "sum"), Profit=("profit", "sum"),
            Customers=("customer_id", "nunique")
        )
        segments["Profit margin"] = segments["Profit"].div(
            segments["Revenue"].where(segments["Revenue"] != 0)
        )
        fig = px.bar(
            segments, x="segment", y="Revenue", color="Profit margin",
            color_continuous_scale=["#B4534B", "#F8FAFC", TEAL],
            color_continuous_midpoint=0,
            hover_data={"Revenue": ":$,.2f", "Profit": ":$,.2f",
                        "Profit margin": ":.1%", "Customers": ":,"},
        )
        st.plotly_chart(chart_layout(fig, currency_axis="y"),
                        width="stretch", config={"responsive": True})

    left, right = st.columns(2)
    with left:
        st.subheader("Revenue by category")
        categories = frame.groupby("category", as_index=False).agg(
            Revenue=("sales", "sum"), Profit=("profit", "sum")
        ).sort_values("Revenue")
        fig = px.bar(
            categories, x="Revenue", y="category", orientation="h",
            color="Profit", color_continuous_scale=["#B4534B", "#F8FAFC", TEAL],
            color_continuous_midpoint=0,
            hover_data={"Revenue": ":$,.2f", "Profit": ":$,.2f"},
        )
        st.plotly_chart(chart_layout(fig, currency_axis="x"),
                        width="stretch", config={"responsive": True})
    with right:
        st.subheader("Profit by sub-category")
        subcategories = frame.groupby(
            ["category", "sub_category"], as_index=False
        ).agg(Profit=("profit", "sum"), Revenue=("sales", "sum")).sort_values("Profit")
        fig = px.bar(
            subcategories, x="Profit", y="sub_category", orientation="h",
            color="category", color_discrete_sequence=COLORS,
            hover_data={"Profit": ":$,.2f", "Revenue": ":$,.2f"},
        )
        fig.add_vline(x=0, line_color="#64748B", line_width=1)
        st.plotly_chart(chart_layout(fig, height=450, currency_axis="x"),
                        width="stretch", config={"responsive": True})

    st.subheader("Profit margin by category and region")
    margin_matrix = profit_margin_matrix(frame)
    if not margin_matrix.empty:
        finite = margin_matrix.stack().dropna()
        limit = max(float(finite.abs().max()), 0.01) if not finite.empty else 0.01
        fig = px.imshow(
            margin_matrix,
            text_auto=".1%",
            aspect="auto",
            color_continuous_scale=["#B4534B", "#F8FAFC", TEAL],
            zmin=-limit,
            zmax=limit,
            color_continuous_midpoint=0,
            labels=dict(x="Region", y="Category", color="Profit margin"),
        )
        fig.update_traces(
            hovertemplate="Category: %{y}<br>Region: %{x}<br>Margin: %{z:.1%}<extra></extra>"
        )
        st.plotly_chart(chart_layout(fig, height=310),
                        width="stretch", config={"responsive": True})


def show_product_analysis(frame):
    st.subheader("Discount versus profitability")
    discount = frame.groupby("discount", as_index=False).agg(
        Revenue=("sales", "sum"), Profit=("profit", "sum"),
        Orders=("order_id", "nunique")
    )
    discount["Profit margin"] = discount["Profit"].div(
        discount["Revenue"].where(discount["Revenue"] != 0)
    )
    if discount.empty:
        st.info("No discount observations for the selected filters.")
    else:
        fig = px.scatter(
            discount, x="discount", y="Profit margin", size="Revenue",
            color="Profit", color_continuous_scale=["#B4534B", "#F8FAFC", TEAL],
            color_continuous_midpoint=0,
            hover_data={"discount": ":.0%", "Revenue": ":$,.2f",
                        "Profit": ":$,.2f", "Profit margin": ":.1%", "Orders": ":,"},
            labels={"discount": "Order-line discount", "Profit margin": "Profit margin"},
        )
        fig.update_xaxes(tickformat=".0%")
        fig.update_yaxes(tickformat=".1%")
        fig.add_hline(y=0, line_dash="dash", line_color="#64748B")
        st.plotly_chart(chart_layout(fig, height=390),
                        width="stretch", config={"responsive": True})
        st.caption("Each point aggregates rows at an observed discount level. The comparison is descriptive and does not establish causation.")

    st.subheader("Profitability by category and sub-category")
    subcategories = frame.groupby(
        ["category", "sub_category"], as_index=False
    ).agg(Profit=("profit", "sum"), Revenue=("sales", "sum")).sort_values("Profit")
    breakdown = px.bar(
        subcategories, x="Profit", y="sub_category", orientation="h",
        color="category", color_discrete_sequence=COLORS,
        hover_data={"Profit": ":$,.2f", "Revenue": ":$,.2f"},
    )
    breakdown.add_vline(x=0, line_color="#64748B", line_width=1)
    st.plotly_chart(chart_layout(breakdown, height=450, currency_axis="x"),
                    width="stretch", config={"responsive": True})

    pareto = pareto_table(frame)
    st.subheader("Revenue concentration (Pareto)")
    if pareto.empty:
        st.info("No products match the current filters.")
        return
    top = pareto.head(30)
    combo = make_subplots(specs=[[{"secondary_y": True}]])
    combo.add_trace(
        go.Bar(
            x=top["product_name"], y=top["sales"], name="Revenue",
            marker_color=TEAL,
            hovertemplate="%{x}<br>Revenue: $%{y:,.2f}<extra></extra>",
        ),
        secondary_y=False,
    )
    combo.add_trace(
        go.Scatter(
            x=top["product_name"], y=top["cumulative_share"], name="Cumulative revenue share",
            mode="lines+markers", line=dict(color=NAVY, width=2),
            hovertemplate="%{x}<br>Cumulative share: %{y:.1%}<extra></extra>",
        ),
        secondary_y=True,
    )
    combo.update_xaxes(tickangle=-55, showgrid=False, automargin=True, title_text="Product")
    combo.update_yaxes(title_text="Revenue", tickprefix="$", tickformat="~s",
                       gridcolor="#E8EDF2", secondary_y=False)
    combo.update_yaxes(title_text="Cumulative revenue share", tickformat=".0%",
                       range=[0, 1], showgrid=False, secondary_y=True)
    st.plotly_chart(chart_layout(combo, height=440), width="stretch",
                    config={"responsive": True})
    st.caption("Bars show the top 30 products; cumulative share is calculated against all filtered products.")

    st.subheader("Loss-making products")
    losses = pareto.loc[pareto["profit"] < 0].sort_values("profit")
    if losses.empty:
        st.success("No products have negative aggregate profit in the current selection.")
    else:
        losses = losses.assign(
            revenue_share=losses["revenue_share"].map(percentage),
            cumulative_share=losses["cumulative_share"].map(percentage),
        )
        losses = losses.rename(columns={
            "product_name": "Product", "sales": "Revenue", "profit": "Profit",
            "revenue_share": "Revenue share", "cumulative_share": "Cumulative share",
        })
        st.dataframe(
            losses[["Product", "Revenue", "Profit", "Revenue share", "Cumulative share"]],
            width="stretch", hide_index=True,
            column_config={
                "Revenue": st.column_config.NumberColumn(format="$%.2f"),
                "Profit": st.column_config.NumberColumn(format="$%.2f"),
            },
        )


def show_quality_and_exports(frame, original_quality, comparison_frame):
    st.subheader("Data quality")
    columns = st.columns(4)
    metrics = [
        ("Original rows", f"{original_quality['original_rows']:,}"),
        ("Cleaned rows", f"{original_quality['cleaned_rows']:,}"),
        ("Missing source cells", f"{original_quality['missing_cells']:,}"),
        ("Exact duplicates removed", f"{original_quality['duplicates_removed']:,}"),
    ]
    for column, (label, value) in zip(columns, metrics):
        column.metric(label, value)
    st.caption(
        f"{original_quality['unusable_rows_removed']:,} additional rows were excluded "
        "because required fields were missing/invalid or quantity was not positive and whole."
    )
    missing = original_quality["missing_by_column"]
    if missing:
        st.dataframe(
            pd.DataFrame([{"Source field": key, "Missing values": value}
                          for key, value in missing.items()]),
            width="stretch", hide_index=True,
        )
    else:
        st.success("No missing source cells were detected.")

    st.subheader("Filtered data and downloads")
    st.caption(f"{len(frame):,} order lines · {frame['order_id'].nunique():,} distinct orders")
    st.dataframe(
        frame.head(500),
        width="stretch",
        hide_index=True,
        column_config={
            "sales": st.column_config.NumberColumn(format="$%.2f"),
            "profit": st.column_config.NumberColumn(format="$%.2f"),
            "discount": st.column_config.NumberColumn(format="%.0%%"),
        },
    )
    if len(frame) > 500:
        st.caption("Preview capped at 500 rows; the CSV download contains every filtered row.")
    st.download_button(
        "Download filtered rows (CSV)",
        filtered_csv_bytes(frame),
        "retailiq_filtered.csv",
        "text/csv",
        type="primary",
    )
    st.download_button(
        "Download summary report (Markdown)",
        summary_markdown(frame, comparison_frame),
        "retailiq_summary.md",
        "text/markdown",
    )


def show_sql_analysis(engine, database_name, demo_mode, date_start, date_end,
                      selected_region, selected_segment, selected_category):
    st.subheader("SQL analysis")
    dialect = engine.dialect.name
    label = database_name
    if dialect not in {"sqlite", "mysql"}:
        st.error(f"SQL examples are not yet available for the configured {dialect} backend.")
        return

    st.caption(f"Configured backend: **{label}** · SQL results are read from this database.")
    try:
        table_names = set(inspect(engine).get_table_names())
    except SQLAlchemyError as error:
        st.error(f"Could not connect to configured {label}: {error}")
        return
    required = {"customers", "products", "geographies", "orders", "order_items"}
    if not required.issubset(table_names):
        st.warning("The active database does not contain the RetailIQ tables yet.")
        if demo_mode:
            st.info("The demo database is rebuilt from the bundled synthetic data when the app restarts.")
        else:
            st.info("Use **Import cleaned data into database** in the sidebar, then reopen this page.")
        return

    definitions = query_definitions(dialect)
    selected = st.selectbox(
        "Analytical query",
        definitions,
        format_func=lambda query: query["label"],
        key="sql_query",
    )
    st.caption(selected["description"])
    st.code(selected["sql"], language="sql")
    params = {
        "start_date": pd.Timestamp(date_start).date().isoformat(),
        "end_date": (pd.Timestamp(date_end) + pd.Timedelta(days=1)).date().isoformat(),
        "region": selected_region,
        "segment": selected_segment,
        "category": selected_category,
    }
    try:
        with engine.connect() as connection:
            results = pd.read_sql_query(text(selected["sql"]), connection, params=params)
        st.subheader("Query results")
        st.caption(f"{len(results):,} result rows · filters applied from the sidebar")
        st.dataframe(results, width="stretch", hide_index=True)
        st.download_button(
            "Download query results (CSV)",
            results.to_csv(index=False).encode("utf-8"),
            f"retailiq_{selected['id']}.csv",
            "text/csv",
        )
    except SQLAlchemyError as error:
        st.error(f"Query could not run against {label}: {error}")


def show_about(demo_mode, database_name):
    st.subheader("About RetailIQ")
    st.markdown(
        "RetailIQ is a retail revenue and profitability intelligence dashboard built "
        "to make analytical decisions inspectable and reproducible."
    )
    with st.container(border=True):
        st.markdown("#### Dataset provenance")
        if demo_mode:
            st.markdown(
                "The public demo uses `data/synthetic_superstore.csv`, generated by "
                "`scripts/generate_demo_data.py` with a fixed seed. All orders, values, "
                "customer/product IDs, names, and geographies are fictional and "
                "reproducible; this file contains no source business records."
            )
            st.markdown(
                "The Tableau [Sample - Superstore workbook](https://public.tableau.com/app/sample-data/sample_-_superstore.xls) "
                "is not included: workbook-specific redistribution permission was not "
                "confirmed. Its official source is [Tableau's sample data page]"
                "(https://public.tableau.com/app/learn/sample-data)."
            )
        else:
            st.markdown(
                "The default data is a reproducible synthetic demonstration dataset. "
                "Local/private mode may load a compatible CSV/XLSX file. Tableau's "
                "[Sample - Superstore workbook](https://public.tableau.com/app/sample-data/sample_-_superstore.xls) "
                "is not bundled because workbook-specific redistribution permission "
                "was not confirmed."
            )
    with st.container(border=True):
        st.markdown("#### Architecture")
        st.markdown(
            "Synthetic CSV (public demo) or a local/private uploaded CSV/XLSX → "
            "Pandas cleaning → reusable KPI and analysis calculations → Plotly visualizations. SQLAlchemy loads and "
            "queries a normalized schema: customers, products, geographies, orders, "
            "and order items."
        )
        if demo_mode:
            st.caption(
                f"Active backend: {database_name} · SQLite database is automatically "
                "seeded from synthetic data; visitors have no upload or import controls."
            )
        elif database_name == "MySQL":
            st.caption(
                "Configured backend: MySQL. SQLite is the locally validated path; "
                "MySQL requires a reachable server and credentials and has not been integration-tested here."
            )
        else:
            st.caption(f"Active backend: {database_name} (local/private mode).")
    with st.container(border=True):
        st.markdown("#### KPI definitions")
        st.markdown(
            "- **Revenue / profit:** sums of source order-line sales / profit.\n"
            "- **Profit margin:** total profit ÷ total revenue; shown as unavailable at zero revenue.\n"
            "- **Orders:** distinct order IDs, not line count.\n"
            "- **Average order value:** revenue ÷ distinct orders.\n"
            "- **Year-over-year:** latest represented year-to-date versus the same prior-year dates "
            "for selections spanning over a year; shorter selections compare the selected period "
            "with its one-year-prior period. It is unavailable without prior revenue."
        )
    with st.container(border=True):
        st.markdown("#### Technology")
        st.markdown(
            "**Python · Pandas · NumPy · SQLAlchemy · SQLite / MySQL · Plotly · Streamlit**"
        )
    st.caption(
        "Data source associations are descriptive, not evidence of causation. "
        "Cleaning decisions and setup instructions are documented in README.md."
    )


@st.cache_data(show_spinner=False)
def load_uploaded_file(file_bytes, file_name):
    from io import BytesIO

    source = BytesIO(file_bytes)
    if file_name.lower().endswith(".csv"):
        raw = pd.read_csv(source, dtype="string")
    else:
        workbook = pd.ExcelFile(source)
        sheet = "Orders" if "Orders" in workbook.sheet_names else workbook.sheet_names[0]
        raw = pd.read_excel(workbook, sheet_name=sheet, dtype="string")
    cleaned = clean_superstore(raw)
    return cleaned, quality_metrics(raw, cleaned)


st.sidebar.markdown("## RetailIQ")
st.sidebar.caption("REVENUE  ·  MARGIN  ·  PERFORMANCE")
st.sidebar.divider()
if DEMO_MODE:
    try:
        data, quality = load_default()
    except (ValueError, ImportError, OSError) as error:
        st.error(f"Could not load the bundled synthetic dataset: {error}")
        st.stop()
    source_label = "Synthetic demonstration data · seed 42"
    url = DEMO_DATABASE_URL
    try:
        engine = initialize_demo_database()
    except (SQLAlchemyError, ValueError, OSError) as error:
        st.error(f"Could not initialize the synthetic SQLite database: {error}")
        st.stop()
    st.sidebar.info("Synthetic public demo · read-only queries · no file uploads")
else:
    try:
        data, quality = load_default()
    except (ValueError, ImportError, OSError) as error:
        st.error(f"Could not load the bundled synthetic dataset: {error}")
        st.stop()
    source_label = "Synthetic demonstration data · seed 42"
    uploaded = st.sidebar.file_uploader(
        "Load a local data file", type=["csv", "xls", "xlsx"],
        help="Local/private mode only. Uploaded files are processed in this session."
    )
    if uploaded is not None:
        try:
            data, quality = load_uploaded_file(uploaded.getvalue(), uploaded.name)
            source_label = uploaded.name
        except (ValueError, KeyError, ImportError, UnicodeDecodeError, pd.errors.ParserError) as error:
            st.sidebar.error(f"Could not load this file: {error}")
            st.stop()
    url = database_url()
    engine = make_engine(url)

database_name = active_database_label(url)
if DEMO_MODE:
    database_name = "SQLite (synthetic demo)"
st.sidebar.caption(f"**Active database**  \n{database_name}")
if not DEMO_MODE and engine.dialect.name == "mysql":
    st.sidebar.caption("MySQL is configured; live MySQL integration has not been verified.")
st.sidebar.caption(f"**Source**  \n{source_label} · {len(data):,} cleaned order lines")

if not data.empty:
    date_min = pd.to_datetime(data["order_date"]).min().date()
    date_max = pd.to_datetime(data["order_date"]).max().date()
else:
    date_min = date_max = pd.Timestamp.today().date()

def reset_filters():
    st.session_state["filter_date_range"] = (date_min, date_max)
    st.session_state["filter_region"] = "All"
    st.session_state["filter_segment"] = "All"
    st.session_state["filter_category"] = "All"


st.sidebar.divider()
page = st.sidebar.radio(
    "Workspace",
    ["Executive overview", "Product & discounts", "Data & export", "SQL analysis", "About project"],
    label_visibility="collapsed",
)
st.sidebar.markdown("**Filters**")
stored_dates = st.session_state.get("filter_date_range")
if (
    not isinstance(stored_dates, tuple)
    or len(stored_dates) != 2
    or stored_dates[0] < date_min
    or stored_dates[1] > date_max
):
    st.session_state["filter_date_range"] = (date_min, date_max)
regions = ["All", *sorted(data["region"].dropna().unique())] if not data.empty else ["All"]
segments = ["All", *sorted(data["segment"].dropna().unique())] if not data.empty else ["All"]
categories = ["All", *sorted(data["category"].dropna().unique())] if not data.empty else ["All"]
if st.session_state.get("filter_region") not in regions:
    st.session_state["filter_region"] = "All"
if st.session_state.get("filter_segment") not in segments:
    st.session_state["filter_segment"] = "All"
if st.session_state.get("filter_category") not in categories:
    st.session_state["filter_category"] = "All"

date_range = st.sidebar.date_input(
    "Order date", min_value=date_min, max_value=date_max, key="filter_date_range"
)
selected_region = st.sidebar.selectbox("Region", regions, key="filter_region")
selected_segment = st.sidebar.selectbox("Segment", segments, key="filter_segment")
selected_category = st.sidebar.selectbox("Category", categories, key="filter_category")
st.sidebar.button("Reset filters", on_click=reset_filters, width="stretch")
st.sidebar.divider()
if not DEMO_MODE and st.sidebar.button("Import cleaned data into database", width="stretch"):
    try:
        with st.spinner(f"Loading normalized tables into {database_name}..."):
            load_frame(engine, data)
        st.sidebar.success(f"{database_name} tables refreshed.")
    except (SQLAlchemyError, ValueError, OSError) as error:
        st.sidebar.error(f"Database import failed: {error}")
st.sidebar.caption("Data and insights update with the current filters.")

if isinstance(date_range, tuple) and len(date_range) == 2:
    date_start, date_end = date_range
else:
    date_start = date_end = date_range

st.title("Retail intelligence")
if DEMO_MODE:
    st.caption("A reproducible, fictional dataset powers this read-only public demonstration.")
else:
    st.caption("A clear view of revenue performance, customer value, and product profitability.")
if data.empty:
    st.warning("This source has no valid order lines. Upload a compatible dataset to continue.")
    st.stop()

filtered = filter_data(
    data, date_start, date_end, selected_region, selected_segment, selected_category
)
comparison_frame = filter_data(
    data, region=selected_region, segment=selected_segment, category=selected_category
)
show_kpis(filtered, comparison_frame)
st.markdown("")

if filtered.empty and page not in {"Data & export", "About project"}:
    st.info("No records match the current filters. Expand the date range or reset the filters.")
elif page == "Executive overview":
    show_executive_overview(filtered)
elif page == "Product & discounts":
    show_product_analysis(filtered)
elif page == "Data & export":
    show_quality_and_exports(filtered, quality, comparison_frame)
elif page == "SQL analysis":
    show_sql_analysis(
        engine, database_name, DEMO_MODE, date_start, date_end, selected_region,
        selected_segment, selected_category
    )
else:
    show_about(DEMO_MODE, database_name)

st.divider()
st.caption(
    f"{database_name} · {source_label} · {len(filtered):,} filtered order lines. "
    "Demo values are deterministically generated and do not represent a real business."
)
