"""SQLAlchemy schema and load helpers for SQLite and MySQL."""

import os
from pathlib import Path

import pandas as pd
from sqlalchemy import (
    Column, Date, ForeignKey, Integer, MetaData, String, Table,
    Numeric, UniqueConstraint, create_engine, insert, select,
)
from sqlalchemy.engine import Engine, make_url


metadata = MetaData()
customers = Table(
    "customers", metadata,
    Column("customer_id", String(40), primary_key=True),
    Column("customer_name", String(150), nullable=False),
    Column("segment", String(40), nullable=False),
)
products = Table(
    "products", metadata,
    Column("product_id", String(60), primary_key=True),
    Column("product_name", String(255), nullable=False),
    Column("category", String(60), nullable=False),
    Column("sub_category", String(80), nullable=False),
)
geographies = Table(
    "geographies", metadata,
    Column("geography_id", Integer, primary_key=True, autoincrement=True),
    Column("country", String(100), nullable=False),
    Column("state", String(100), nullable=False),
    Column("city", String(100), nullable=False),
    Column("postal_code", String(30), nullable=False),
    Column("region", String(40), nullable=False),
    UniqueConstraint("country", "state", "city", "postal_code", "region"),
)
orders = Table(
    "orders", metadata,
    Column("order_id", String(40), primary_key=True),
    Column("order_date", Date, nullable=False),
    Column("ship_date", Date),
    Column("ship_mode", String(60), nullable=False),
    Column("customer_id", String(40), ForeignKey("customers.customer_id"), nullable=False),
    Column("geography_id", Integer, ForeignKey("geographies.geography_id"), nullable=False),
)
order_items = Table(
    "order_items", metadata,
    Column("item_id", Integer, primary_key=True),
    Column("order_id", String(40), ForeignKey("orders.order_id"), nullable=False),
    Column("product_id", String(60), ForeignKey("products.product_id"), nullable=False),
    Column("sales", Numeric(14, 4), nullable=False),
    Column("quantity", Integer, nullable=False),
    Column("discount", Numeric(5, 4), nullable=False),
    Column("profit", Numeric(14, 4), nullable=False),
)


def database_url() -> str:
    """Read the database URL, defaulting to a local, zero-configuration SQLite file."""
    return os.getenv("DATABASE_URL", "sqlite:///data/retailiq.db")


def make_engine(url: str | None = None) -> Engine:
    resolved_url = url or database_url()
    parsed_url = make_url(resolved_url)
    if parsed_url.get_backend_name() == "sqlite" and parsed_url.database not in {
        None, "", ":memory:"
    }:
        Path(parsed_url.database).expanduser().parent.mkdir(parents=True, exist_ok=True)
    return create_engine(resolved_url, future=True)


def load_frame(engine: Engine, frame: pd.DataFrame) -> None:
    """Replace the five related tables in FK-safe order with cleaned workbook rows."""
    metadata.create_all(engine)
    geography_keys = ["country", "state", "city", "postal_code", "region"]
    source = frame.copy()
    for column in geography_keys:
        if column not in source:
            source[column] = "Unknown"
        source[column] = source[column].fillna("Unknown").astype(str)

    customer_rows = source[["customer_id", "customer_name", "segment"]].drop_duplicates(
        "customer_id"
    )
    product_rows = source[
        ["product_id", "product_name", "category", "sub_category"]
    ].drop_duplicates("product_id")
    geography_rows = source[geography_keys].drop_duplicates().reset_index(drop=True)
    geography_rows["geography_id"] = range(1, len(geography_rows) + 1)
    geo_map = geography_rows.set_index(geography_keys)["geography_id"]
    source["geography_id"] = pd.MultiIndex.from_frame(source[geography_keys]).map(geo_map)
    order_rows = source[
        ["order_id", "order_date", "ship_mode", "customer_id", "geography_id"]
        + (["ship_date"] if "ship_date" in source else [])
    ].drop_duplicates("order_id").copy()
    if "ship_date" not in order_rows:
        order_rows["ship_date"] = None
    for date_column in ("order_date", "ship_date"):
        order_rows[date_column] = pd.to_datetime(
            order_rows[date_column], errors="coerce"
        ).dt.date
        order_rows[date_column] = order_rows[date_column].astype(object).where(
            pd.notna(order_rows[date_column]), None
        )
    items = source[
        ["order_id", "product_id", "sales", "quantity", "discount", "profit"]
    ].copy()
    items.insert(0, "item_id", range(1, len(items) + 1))

    with engine.begin() as connection:
        for table in (order_items, orders, geographies, products, customers):
            connection.execute(table.delete())
        for table, rows in (
            (customers, customer_rows), (products, product_rows),
            (geographies, geography_rows), (orders, order_rows), (order_items, items),
        ):
            records = rows.to_dict(orient="records")
            if records:
                connection.execute(insert(table), records)


def read_frame(engine: Engine) -> pd.DataFrame:
    """Read order-line analysis fields through the normalized dimension joins."""
    statement = (
        select(
            orders.c.order_id, orders.c.order_date, orders.c.ship_date,
            orders.c.ship_mode, customers.c.customer_id, customers.c.customer_name,
            customers.c.segment, geographies.c.country, geographies.c.city,
            geographies.c.state, geographies.c.postal_code, geographies.c.region,
            products.c.product_id, products.c.category, products.c.sub_category,
            products.c.product_name, order_items.c.sales, order_items.c.quantity,
            order_items.c.discount, order_items.c.profit,
        )
        .select_from(
            order_items.join(orders, order_items.c.order_id == orders.c.order_id)
            .join(customers, orders.c.customer_id == customers.c.customer_id)
            .join(geographies, orders.c.geography_id == geographies.c.geography_id)
            .join(products, order_items.c.product_id == products.c.product_id)
        )
    )
    with engine.connect() as connection:
        result = pd.read_sql(statement, connection)
    for date_column in ("order_date", "ship_date"):
        result[date_column] = pd.to_datetime(result[date_column], errors="coerce")
    for measure in ("sales", "discount", "profit"):
        result[measure] = pd.to_numeric(result[measure], errors="coerce")
    return result


def active_database_label(url: str) -> str:
    if url.startswith("mysql"):
        return "MySQL"
    if url.startswith("sqlite"):
        return "SQLite"
    return "Configured SQL database"
