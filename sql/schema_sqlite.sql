PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS customers (
  customer_id TEXT PRIMARY KEY,
  customer_name TEXT NOT NULL,
  segment TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS products (
  product_id TEXT PRIMARY KEY,
  product_name TEXT NOT NULL,
  category TEXT NOT NULL,
  sub_category TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS geographies (
  geography_id INTEGER PRIMARY KEY,
  country TEXT NOT NULL,
  state TEXT NOT NULL,
  city TEXT NOT NULL,
  postal_code TEXT NOT NULL,
  region TEXT NOT NULL,
  UNIQUE(country, state, city, postal_code, region)
);
CREATE TABLE IF NOT EXISTS orders (
  order_id TEXT PRIMARY KEY,
  order_date DATE NOT NULL,
  ship_date DATE,
  ship_mode TEXT NOT NULL,
  customer_id TEXT NOT NULL REFERENCES customers(customer_id),
  geography_id INTEGER NOT NULL REFERENCES geographies(geography_id)
);
CREATE TABLE IF NOT EXISTS order_items (
  item_id INTEGER PRIMARY KEY,
  order_id TEXT NOT NULL REFERENCES orders(order_id),
  product_id TEXT NOT NULL REFERENCES products(product_id),
  sales REAL NOT NULL,
  quantity INTEGER NOT NULL,
  discount REAL NOT NULL,
  profit REAL NOT NULL
);
