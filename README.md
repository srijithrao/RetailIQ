# RetailIQ — Retail Revenue & Profitability Intelligence System

RetailIQ is a recruiter-ready retail analytics dashboard built with Python, Pandas, NumPy, SQLAlchemy, SQLite/MySQL, Plotly, and Streamlit. The public-ready default is a populated, explicitly synthetic demonstration dataset; it does not redistribute real or third-party business data.

## Explore the public demo

The app starts with 2,388 synthetic order lines representing 1,200 fictional orders. No upload or database-import action is exposed in demo mode. The normalized SQLite database is initialized automatically, so SQL Analysis works on a fresh Streamlit Community Cloud launch without a manual setup step.

Synthetic source: [`data/synthetic_superstore.csv`](data/synthetic_superstore.csv)

Reproduce it: `python scripts/generate_demo_data.py --seed 42 --orders 1200`

The generator is deterministic. Its customers, products, order values, and `Demo ...` geographies are fictional. The file is generated from code and contains no copied retailer records.

## Dashboard features

- Executive KPIs: revenue, profit, profit margin, distinct orders, average order value, and supported YoY growth.
- Monthly revenue/profit, regional comparison, customer segments, categories, and category/region margin heatmap.
- Discount/profitability analysis, category profitability, loss-making products, and revenue Pareto analysis.
- Shared date, region, segment, and category filters with reset.
- Data quality, filtered CSV, summary report, and interactive SQL Analysis with five preset queries.
- SQL examples use dimension joins, aggregations, a CTE, and window functions.

## Synthetic demo findings

The following values were calculated from the committed synthetic CSV using the same tested analytics functions as the dashboard. They describe only the generated demonstration data; do not interpret them as real retailer findings.

- Revenue **$3,023,572.35**, profit **$292,626.99**, profit margin **9.68%**.
- **1,200** distinct orders; average order value **$2,519.64**.
- Latest represented year-to-date revenue is **2.81% lower** than its comparable prior-year period.
- Demo East has the highest regional revenue (**$797,346.65**); Furniture has the highest category margin (**10.66%**).
- The largest aggregate product loss is **$2,075.54**. Order lines at 40% discount have the lowest total profit (**−$21,518.04**) among the observed discount levels. These are descriptive associations, not evidence that discounting caused losses.

The dashboard recalculates insights for the active filters; the values above are the full synthetic dataset baseline.

## Architecture

```text
scripts/generate_demo_data.py ──> data/synthetic_superstore.csv
                                          |
                   Streamlit demo mode <─┘
                           |
                           v
               retailiq.cleaning (Pandas)
                           |
             +-------------+--------------+
             |                            |
   retailiq.analytics              SQLAlchemy loader
   KPIs, filters, exports          normalized SQLite schema
             |                     customers / products /
             v                     geographies / orders /
       Streamlit + Plotly           order_items
                                          |
                            retailiq.sql_analysis
                         five filter-bound SELECTs
```

The dataset grain is one row per order/product line. In the relational schema, `orders` stores order-level facts and references customer/geography dimensions; `order_items` stores product and financial measures. The dashboard calculates from cleaned Pandas rows; SQL Analysis executes predefined queries against the active database.

**KPI definitions:** revenue/profit are sums of line-level sales/profit; profit margin is total profit divided by revenue; orders count distinct order IDs; average order value is revenue divided by distinct orders. YoY compares the latest represented year-to-date in a multi-year selection to the same dates in the prior year (or a shorter selection to its one-year-prior span); it is unavailable without a comparable prior period. Zero denominators are handled as unavailable rather than fabricated values.

## Dataset provenance and redistribution

The original Tableau [Sample - Superstore workbook](https://public.tableau.com/app/sample-data/sample_-_superstore.xls) is **not included**. Tableau's [website terms](https://www.tableau.com/tos) and sample-data page did not establish a workbook-specific open redistribution license for this file. The official sample URL establishes provenance, not permission to republish it. The workbook remains excluded by `.gitignore`. If you want to analyze it privately, obtain it from [Tableau's sample data page](https://public.tableau.com/app/learn/sample-data) and use local/private mode; do not publish it unless you independently confirm applicable rights.

## Setup (Apple Silicon macOS and other Python platforms)

Python 3.10+ is supported. A native Apple Silicon Python environment works; there are no GPU or architecture-specific packages.

```bash
git clone <your-public-repository-url>
cd RetailIQ
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
streamlit run app.py
```

Open the localhost URL printed by Streamlit. Demo mode is on by default and requires no `.env`, credentials, MySQL server, dataset upload, or manual SQL initialization. VS Code is configured to use `.venv` and the package's `src` import path.

Run the deterministic generator when you want to recreate the committed demo CSV:

```bash
python scripts/generate_demo_data.py --seed 42 --orders 1200
```

## Streamlit Community Cloud

1. Publish the repository to GitHub without `.env`, `.venv`, database files, caches, or the Tableau workbook. The checked-in `.gitignore` excludes these.
2. In [Streamlit Community Cloud](https://share.streamlit.io/), create an app from the repository with `app.py` as the entry point. `requirements.txt` installs the project package and runtime dependencies.
3. Keep `RETAILIQ_DEMO_MODE=true` (the default). The checked-in synthetic CSV is the populated default; startup automatically creates/populates the normalized SQLite file. The SQL page uses that database immediately.

Demo mode forces the app onto its local SQLite demo file and hides confidential file uploads and manual imports. There are no visitor-accessible database mutation controls; the server performs its one-time seed operation at startup. The filesystem on Community Cloud is ephemeral, so the demo SQLite database is disposable and is recreated after a fresh process/redeploy. Do not treat it as persistent storage.

## Local/private database mode

Set `RETAILIQ_DEMO_MODE=false` in the ignored `.env` to reveal local file upload and explicit import controls. The app uses `DATABASE_URL` in this mode. SQLite is the no-server option:

```dotenv
DATABASE_URL=sqlite:///data/retailiq.db
```

Run the optional importer after loading/choosing a dataset:

```bash
python load_data.py
```

For MySQL, configure a private database URL and install/run a reachable MySQL 8.0+ server:

```dotenv
DATABASE_URL=mysql+pymysql://retailiq:YOUR_PASSWORD@localhost:3306/retailiq
```

Keep actual credentials only in `.env`; never commit them. The database loader and SQL definitions include MySQL support, and MySQL DDL/query compilation is checked by tests. **A live MySQL server connection and query execution have not been tested** in this environment. SQLite is the tested and deployment default. See `sql/schema_sqlite.sql`, `sql/schema_mysql.sql`, and `sql/analytics.sql`.

## Cleaning decisions

`src/retailiq/cleaning.py` accepts CSV/Excel headers with spaces or underscores, trims text, standardizes category casing/whitespace, parses dates, converts numeric measures explicitly, and preserves identifiers/postal codes as strings. It removes exact duplicate rows. Rows are excluded if required IDs, order date, sales, quantity, discount, or profit are missing/invalid, if a numeric measure is non-finite, or if quantity is fractional or not positive. Missing optional labels become `Unknown`. Missing sales/profit are not imputed. Data quality is displayed for the source and cleaned line data.

## Tests

```bash
python -m pytest -q
```

Tests cover deterministic synthetic generation, KPI arithmetic and edge cases, filters, data cleaning/quality, exports, normalized SQLite joins, all five SQL queries against SQLite, query parameters, and MySQL dialect compilation. MySQL compilation is not live-server integration testing.

## Limitations and security notes

- Synthetic output is for demonstrations and testing only, not a forecast or representation of any real retailer.
- Public demo data is fictional; public uploads and manual database writes are disabled.
- Community Cloud SQLite is ephemeral and intended for a single-instance demonstration, not confidential, persistent, or multi-tenant data.
- Tableau workbook-specific redistribution rights were not confirmed; the workbook is not bundled.
- The optional MySQL path needs a private server and credentials and has not been live-tested.
- No API keys or secrets are required in demo mode. `.env`, virtual environments, databases, and caches are Git-ignored.

## Project structure

- `app.py` — Streamlit routes, filters, dashboard, charts, and SQL results.
- `scripts/generate_demo_data.py` — deterministic synthetic data generator.
- `src/retailiq/cleaning.py` — loading, normalization, quality checks.
- `src/retailiq/analytics.py` — reusable KPI, insight, filter, and export calculations.
- `src/retailiq/database.py` — SQLAlchemy normalized schema and database round-trip helpers.
- `src/retailiq/sql_analysis.py` — SQLite/MySQL predefined analytics queries.
- `load_data.py` — optional private/local database import.
- `sql/` — database schema and example analytical SQL.
- `tests/` — focused validation of analytics, SQL, database, and demo generation.
