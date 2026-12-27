CREATE TABLE IF NOT EXISTS customers (
  customer_id VARCHAR(40) PRIMARY KEY,
  customer_name VARCHAR(150) NOT NULL,
  segment VARCHAR(40) NOT NULL
);
CREATE TABLE IF NOT EXISTS products (
  product_id VARCHAR(60) PRIMARY KEY,
  product_name VARCHAR(255) NOT NULL,
  category VARCHAR(60) NOT NULL,
  sub_category VARCHAR(80) NOT NULL
);
CREATE TABLE IF NOT EXISTS geographies (
  geography_id INT PRIMARY KEY,
  country VARCHAR(100) NOT NULL,
  state VARCHAR(100) NOT NULL,
  city VARCHAR(100) NOT NULL,
  postal_code VARCHAR(30) NOT NULL,
  region VARCHAR(40) NOT NULL,
  UNIQUE KEY uq_geography (country, state, city, postal_code, region)
);
CREATE TABLE IF NOT EXISTS orders (
  order_id VARCHAR(40) PRIMARY KEY,
  order_date DATE NOT NULL,
  ship_date DATE,
  ship_mode VARCHAR(60) NOT NULL,
  customer_id VARCHAR(40) NOT NULL,
  geography_id INT NOT NULL,
  CONSTRAINT fk_order_customer FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
  CONSTRAINT fk_order_geography FOREIGN KEY (geography_id) REFERENCES geographies(geography_id)
);
CREATE TABLE IF NOT EXISTS order_items (
  item_id INT PRIMARY KEY,
  order_id VARCHAR(40) NOT NULL,
  product_id VARCHAR(60) NOT NULL,
  sales DECIMAL(14,4) NOT NULL,
  quantity INT NOT NULL,
  discount DECIMAL(5,4) NOT NULL,
  profit DECIMAL(14,4) NOT NULL,
  CONSTRAINT fk_item_order FOREIGN KEY (order_id) REFERENCES orders(order_id),
  CONSTRAINT fk_item_product FOREIGN KEY (product_id) REFERENCES products(product_id)
);
