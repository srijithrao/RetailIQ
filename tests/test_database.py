import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import create_mock_engine

from retailiq.cleaning import clean_superstore
from retailiq.database import load_frame, metadata, make_engine, read_frame
from retailiq.sql_analysis import query_definitions


def test_sqlite_round_trip_preserves_joined_analysis_rows():
    raw = pd.DataFrame({
        "Order ID": ["A", "A"], "Order Date": ["2023-01-05", "2023-01-05"],
        "Ship Date": ["2023-01-08", "2023-01-08"], "Ship Mode": ["Standard", "Standard"],
        "Customer ID": ["C1", "C1"], "Customer Name": ["One", "One"],
        "Segment": ["Consumer", "Consumer"], "Country": ["United States"] * 2,
        "City": ["Seattle"] * 2, "State": ["Washington"] * 2,
        "Postal Code": ["98101"] * 2, "Region": ["West"] * 2,
        "Product ID": ["P1", "P2"], "Category": ["Furniture", "Technology"],
        "Sub-Category": ["Chairs", "Phones"], "Product Name": ["Chair", "Phone"],
        "Sales": [100, 50.1234], "Quantity": [1, 1], "Discount": [0, 0.1],
        "Profit": [20, 10.1234],
    })
    source = clean_superstore(raw)
    engine = create_engine("sqlite://")
    load_frame(engine, source)
    loaded = read_frame(engine)
    assert len(loaded) == 2
    assert round(loaded["sales"].sum(), 4) == 150.1234
    assert loaded["customer_id"].nunique() == 1
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT COUNT(*) FROM products")) == 2


def test_all_predefined_sql_queries_execute_against_sqlite_with_filters():
    raw = pd.DataFrame({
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
    from retailiq.cleaning import clean_superstore

    engine = create_engine("sqlite://")
    load_frame(engine, clean_superstore(raw))
    params = {
        "start_date": "2023-01-01",
        "end_date": "2025-01-01",
        "region": "All",
        "segment": "All",
        "category": "All",
    }
    definitions = query_definitions("sqlite")
    assert {query["id"] for query in definitions} == {
        "regional", "monthly", "yearly", "pareto", "customers"
    }
    with engine.connect() as connection:
        for query in definitions:
            result = pd.read_sql_query(text(query["sql"]), connection, params=params)
            assert not result.empty, query["id"]
        west_results = pd.read_sql_query(
            text(definitions[0]["sql"]),
            connection,
            params={**params, "region": "West", "category": "Furniture"},
        )
    assert west_results["region"].tolist() == ["West"]


def test_query_definitions_support_mysql_without_claiming_server_validation():
    definitions = query_definitions("mysql")
    assert "DATE_FORMAT" in definitions[1]["sql"]
    assert "LAG(" in definitions[2]["sql"]
    assert "OVER (" in definitions[3]["sql"]


def test_mysql_schema_and_queries_compile_without_a_live_server():
    statements = []

    def capture(statement, *multiparams, **params):
        statements.append((statement, multiparams, params))

    engine = create_mock_engine(
        "mysql+pymysql://",
        capture,
    )
    metadata.create_all(engine)
    assert len(statements) == 5
    ddl = [
        str(item[0].compile(dialect=engine.dialect))
        for item in statements
    ]
    assert any("NUMERIC(14, 4)" in statement for statement in ddl)

    definitions = query_definitions("mysql")
    for query in definitions:
        compiled = text(query["sql"]).compile(dialect=engine.dialect)
        assert {"start_date", "end_date", "region", "segment", "category"} <= set(compiled.params)


def test_sqlite_engine_creates_database_parent_directory(tmp_path):
    database_path = tmp_path / "new" / "deployment" / "retailiq.sqlite"
    engine = make_engine(f"sqlite:///{database_path}")
    assert database_path.parent.is_dir()
    metadata.create_all(engine)
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT COUNT(*) FROM customers")) == 0
