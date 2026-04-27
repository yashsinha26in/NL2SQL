"""
database.py - Sets up and manages the SQLite sample database
"""
import sqlite3
import os
import random
from datetime import datetime, timedelta

DB_PATH = os.environ.get("DB_PATH", "/app/data/retail.db")


def get_connection():
    """Get a database connection."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_schema(allowed_tables: list[str] | None = None) -> str:
    """
    Return the database schema as a string for LLM context.
    If allowed_tables is provided, only those tables are included.
    """
    schema_parts = []
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
    tables = cursor.fetchall()
    for (table_name,) in tables:
        if allowed_tables is not None and table_name not in allowed_tables:
            continue
        cursor.execute(f"PRAGMA table_info({table_name})")
        columns = cursor.fetchall()
        col_defs = ", ".join([f"{col[1]} {col[2]}" for col in columns])
        schema_parts.append(f"CREATE TABLE {table_name} ({col_defs});")
        # Add sample rows for context
        cursor.execute(f"SELECT * FROM {table_name} LIMIT 2")
        rows = cursor.fetchall()
        if rows:
            schema_parts.append(f"-- Sample rows: {[dict(zip([col[1] for col in columns], row)) for row in rows]}")
    conn.close()
    return "\n".join(schema_parts)


def initialize_database():
    """Create tables and populate with sample retail data."""
    conn = get_connection()
    cursor = conn.cursor()

    # Drop and recreate for fresh demo data
    cursor.executescript("""
        DROP TABLE IF EXISTS order_items;
        DROP TABLE IF EXISTS orders;
        DROP TABLE IF EXISTS products;
        DROP TABLE IF EXISTS customers;
        DROP TABLE IF EXISTS categories;
        DROP TABLE IF EXISTS regions;
    """)

    cursor.executescript("""
        CREATE TABLE regions (
            region_id   INTEGER PRIMARY KEY,
            region_name TEXT NOT NULL,
            country     TEXT NOT NULL DEFAULT 'India'
        );

        CREATE TABLE categories (
            category_id   INTEGER PRIMARY KEY,
            category_name TEXT NOT NULL,
            description   TEXT
        );

        CREATE TABLE customers (
            customer_id   INTEGER PRIMARY KEY,
            name          TEXT NOT NULL,
            email         TEXT UNIQUE NOT NULL,
            phone         TEXT,
            city          TEXT,
            region_id     INTEGER REFERENCES regions(region_id),
            joined_date   DATE,
            tier          TEXT CHECK(tier IN ('Bronze','Silver','Gold','Platinum'))
        );

        CREATE TABLE products (
            product_id    INTEGER PRIMARY KEY,
            product_name  TEXT NOT NULL,
            category_id   INTEGER REFERENCES categories(category_id),
            unit_price    REAL NOT NULL,
            stock_qty     INTEGER DEFAULT 0,
            supplier      TEXT
        );

        CREATE TABLE orders (
            order_id      INTEGER PRIMARY KEY,
            customer_id   INTEGER REFERENCES customers(customer_id),
            order_date    DATE NOT NULL,
            status        TEXT CHECK(status IN ('Pending','Processing','Shipped','Delivered','Cancelled')),
            total_amount  REAL,
            region_id     INTEGER REFERENCES regions(region_id)
        );

        CREATE TABLE order_items (
            item_id       INTEGER PRIMARY KEY,
            order_id      INTEGER REFERENCES orders(order_id),
            product_id    INTEGER REFERENCES products(product_id),
            quantity      INTEGER NOT NULL,
            unit_price    REAL NOT NULL,
            discount      REAL DEFAULT 0
        );
    """)

    # --- Seed Data ---
    regions = [
        (1, "North", "India"), (2, "South", "India"),
        (3, "East", "India"),  (4, "West", "India"),
        (5, "Central", "India"),
    ]
    cursor.executemany("INSERT INTO regions VALUES (?,?,?)", regions)

    categories = [
        (1, "Electronics", "Consumer electronics and gadgets"),
        (2, "Clothing",    "Apparel and accessories"),
        (3, "Furniture",   "Home and office furniture"),
        (4, "Books",       "Books and educational material"),
        (5, "Food & Bev",  "Food products and beverages"),
        (6, "Sports",      "Sports and fitness equipment"),
    ]
    cursor.executemany("INSERT INTO categories VALUES (?,?,?)", categories)

    customer_data = [
        ("Arjun Sharma", "arjun@example.com", "9876543210", "Delhi", 1, "2022-01-15", "Gold"),
        ("Priya Patel", "priya@example.com", "9876543211", "Mumbai", 4, "2021-06-20", "Platinum"),
        ("Ravi Kumar", "ravi@example.com", "9876543212", "Bangalore", 2, "2023-03-10", "Silver"),
        ("Anita Singh", "anita@example.com", "9876543213", "Kolkata", 3, "2022-08-05", "Bronze"),
        ("Vikram Nair", "vikram@example.com", "9876543214", "Chennai", 2, "2021-11-22", "Gold"),
        ("Sneha Gupta", "sneha@example.com", "9876543215", "Hyderabad", 2, "2023-01-18", "Silver"),
        ("Karan Mehta", "karan@example.com", "9876543216", "Pune", 4, "2022-05-30", "Gold"),
        ("Deepa Reddy", "deepa@example.com", "9876543217", "Ahmedabad", 4, "2021-09-14", "Platinum"),
        ("Rahul Joshi", "rahul@example.com", "9876543218", "Jaipur", 1, "2023-07-01", "Bronze"),
        ("Meena Iyer",  "meena@example.com", "9876543219", "Kochi", 2, "2022-12-25", "Silver"),
        ("Suresh Bose", "suresh@example.com", "9876543220", "Lucknow", 5, "2021-04-11", "Gold"),
        ("Kavita Verma", "kavita@example.com", "9876543221", "Nagpur", 5, "2023-02-28", "Bronze"),
        ("Amit Tiwari", "amit@example.com", "9876543222", "Bhopal", 5, "2022-10-07", "Silver"),
        ("Pooja Rao",   "pooja@example.com", "9876543223", "Surat", 4, "2021-07-19", "Platinum"),
        ("Neeraj Das",  "neeraj@example.com", "9876543224", "Patna", 3, "2023-05-15", "Bronze"),
    ]
    cursor.executemany(
        "INSERT INTO customers(name,email,phone,city,region_id,joined_date,tier) VALUES (?,?,?,?,?,?,?)",
        customer_data,
    )

    products = [
        ("iPhone 15",         1, 79999,  45,  "Apple Inc"),
        ("Samsung Galaxy S24",1, 69999,  60,  "Samsung"),
        ("Dell Laptop 15",    1, 55000,  30,  "Dell"),
        ("Sony Headphones",   1, 8999,   120, "Sony"),
        ("Men's Polo Shirt",  2, 1299,   500, "Raymond"),
        ("Women's Kurti",     2, 899,    600, "FabIndia"),
        ("Running Shoes",     2, 3499,   200, "Nike"),
        ("Office Chair",      3, 12999,  25,  "Godrej"),
        ("Study Table",       3, 8500,   15,  "Durian"),
        ("Python Programming",4, 499,    300, "O'Reilly"),
        ("Data Science Guide",4, 599,    250, "Packt"),
        ("Organic Green Tea", 5, 349,    400, "Tata Tea"),
        ("Protein Powder",    6, 2999,   100, "MuscleBlaze"),
        ("Yoga Mat",          6, 1299,   180, "Decathlon"),
        ("Cricket Bat",       6, 2499,   75,  "SG Sports"),
    ]
    cursor.executemany(
        "INSERT INTO products(product_name,category_id,unit_price,stock_qty,supplier) VALUES (?,?,?,?,?)",
        products,
    )

    # Generate realistic orders over the past 12 months
    statuses = ["Delivered", "Delivered", "Delivered", "Shipped", "Processing", "Cancelled"]
    random.seed(42)
    order_id = 1
    item_id = 1
    base_date = datetime(2024, 4, 1)

    for day_offset in range(365):
        order_date = (base_date + timedelta(days=day_offset)).strftime("%Y-%m-%d")
        num_orders = random.randint(1, 5)
        for _ in range(num_orders):
            cust_id = random.randint(1, 15)
            region_id = random.randint(1, 5)
            status = random.choice(statuses)
            # Pick 1-3 items
            num_items = random.randint(1, 3)
            chosen_products = random.sample(range(1, 16), num_items)
            total = 0
            items_for_order = []
            for pid in chosen_products:
                qty = random.randint(1, 4)
                price = products[pid - 1][2]
                discount = random.choice([0, 0, 0.05, 0.10, 0.15])
                line_total = qty * price * (1 - discount)
                total += line_total
                items_for_order.append((item_id, order_id, pid, qty, price, discount))
                item_id += 1

            cursor.execute(
                "INSERT INTO orders VALUES (?,?,?,?,?,?)",
                (order_id, cust_id, order_date, status, round(total, 2), region_id),
            )
            cursor.executemany(
                "INSERT INTO order_items VALUES (?,?,?,?,?,?)", items_for_order
            )
            order_id += 1

    conn.commit()
    conn.close()
    print(f"✅ Database initialized with {order_id-1} orders and {item_id-1} order items.")


if __name__ == "__main__":
    initialize_database()
