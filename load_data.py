"""Load a cleaned CSV/XLS/XLSX file into the configured SQLite or MySQL database."""

import argparse

from dotenv import load_dotenv

from retailiq.cleaning import load_source
from retailiq.database import database_url, load_frame, make_engine


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", default="data/Sample - Superstore.xls")
    parser.add_argument("--database-url", default=None)
    args = parser.parse_args()
    frame = load_source(args.input)
    url = args.database_url or database_url()
    engine = make_engine(url)
    load_frame(engine, frame)
    print(f"Imported {len(frame):,} cleaned order lines into {engine.dialect.name}.")


if __name__ == "__main__":
    main()
