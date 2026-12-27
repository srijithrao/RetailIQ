from pathlib import Path

from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[1]


def test_public_demo_has_populated_read_only_sql_analysis(monkeypatch):
    monkeypatch.setenv("RETAILIQ_DEMO_MODE", "true")
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()

    assert not app.exception
    assert len(app.file_uploader) == 0
    assert not any("Import cleaned data" in button.label for button in app.sidebar.button)
    assert any("Synthetic public demo" in item.value for item in app.sidebar.info)

    app.sidebar.radio[0].set_value("SQL analysis").run()
    assert not app.exception
    assert any(item.value == "Query results" for item in app.subheader)

    query_picker = app.selectbox(key="sql_query")
    for query in query_picker.options:
        query_picker.select(query).run()
        assert not app.exception

    app.sidebar.selectbox(key="filter_region").set_value("Demo North").run()
    assert not app.exception
    app.sidebar.button[0].click().run()
    assert app.sidebar.selectbox(key="filter_region").value == "All"

    for page in ("Executive overview", "Product & discounts", "Data & export", "About project"):
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception, page
