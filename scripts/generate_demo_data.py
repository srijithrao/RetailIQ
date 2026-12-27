"""Generate a deterministic, explicitly synthetic retail demonstration dataset."""

import argparse
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "data" / "synthetic_superstore.csv"
CATEGORIES = ("Furniture", "Office Supplies", "Technology")
SUBCATEGORIES = {
    "Furniture": ("Chairs", "Tables", "Storage", "Furnishings"),
    "Office Supplies": ("Paper", "Binders", "Labels", "Envelopes"),
    "Technology": ("Phones", "Accessories", "Copiers", "Machines"),
}
SEGMENTS = ("Consumer", "Corporate", "Home Office")
REGIONS = ("Demo North", "Demo South", "Demo East", "Demo West")
DISCOUNTS = np.array([0.0, 0.05, 0.10, 0.20, 0.30, 0.40, 0.50, 0.70])
DISCOUNT_PROBABILITIES = np.array([0.32, 0.08, 0.13, 0.19, 0.11, 0.08, 0.06, 0.03])


def build_demo_data(seed: int = 42, order_count: int = 1200) -> pd.DataFrame:
    """Create fictional order lines from a seeded generator, never source business records."""
    if order_count < 1:
        raise ValueError("order_count must be positive")

    rng = np.random.default_rng(seed)
    customers = []
    for customer_number in range(1, 161):
        customers.append({
            "id": f"DEMO-C{customer_number:04d}",
            "name": f"Demo Customer {customer_number:04d}",
            "segment": SEGMENTS[(customer_number - 1) % len(SEGMENTS)],
        })

    products = []
    product_number = 1
    for category in CATEGORIES:
        for subcategory in SUBCATEGORIES[category]:
            for _ in range(8):
                products.append({
                    "id": f"DEMO-P{product_number:04d}",
                    "name": f"Demo {category} Product {product_number:03d}",
                    "category": category,
                    "subcategory": subcategory,
                    "price": int(rng.integers(28, 850)),
                    "margin": float(rng.uniform(0.10, 0.32)),
                })
                product_number += 1

    start_date = date(2022, 1, 1)
    rows = []
    row_number = 1
    for order_number in range(1, order_count + 1):
        order_date = start_date + timedelta(days=int(rng.integers(0, 1096)))
        ship_date = order_date + timedelta(days=int(rng.integers(1, 8)))
        customer = customers[int(rng.integers(0, len(customers)))]
        region = REGIONS[int(rng.integers(0, len(REGIONS)))]
        state = region.replace("Demo ", "Demo State ")
        city = f"Demo City {REGIONS.index(region) + 1:02d}"
        postal_code = f"D{REGIONS.index(region) + 1:02d}{int(rng.integers(100, 999))}"
        line_count = int(rng.integers(1, 4))
        chosen_products = rng.choice(len(products), size=line_count, replace=False)

        for product_index in chosen_products:
            product = products[int(product_index)]
            quantity = int(rng.integers(1, 7))
            discount = float(rng.choice(DISCOUNTS, p=DISCOUNT_PROBABILITIES))
            sales = product["price"] * quantity * (1.0 - discount)
            margin = product["margin"] - 0.85 * discount + float(rng.normal(0, 0.035))
            profit = sales * margin
            rows.append({
                "Row ID": row_number,
                "Order ID": f"DEMO-O{order_number:06d}",
                "Order Date": order_date.isoformat(),
                "Ship Date": ship_date.isoformat(),
                "Ship Mode": str(rng.choice(["Standard Class", "Second Class", "First Class"])),
                "Customer ID": customer["id"],
                "Customer Name": customer["name"],
                "Segment": customer["segment"],
                "Country": "Synthetic Demo",
                "City": city,
                "State": state,
                "Postal Code": postal_code,
                "Region": region,
                "Product ID": product["id"],
                "Category": product["category"],
                "Sub-Category": product["subcategory"],
                "Product Name": product["name"],
                "Sales": round(sales, 4),
                "Quantity": quantity,
                "Discount": discount,
                "Profit": round(profit, 4),
            })
            row_number += 1

    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--orders", type=int, default=1200)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    frame = build_demo_data(seed=args.seed, order_count=args.orders)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(args.output, index=False)
    print(
        f"Wrote {len(frame):,} synthetic order lines for {args.orders:,} orders "
        f"(seed {args.seed}) to {args.output}."
    )


if __name__ == "__main__":
    main()
