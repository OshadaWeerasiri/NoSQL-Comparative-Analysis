"""
DSCI44042 - NoSQL Databases Assignment
Cassandra Import Script — Online Food Delivery System

Query-First Design: 5 tables, each purpose-built for one access pattern.

Table 1: orders_by_customer     → Q1: orders by customer_id
Table 2: restaurants_by_city    → Q2: top-rated restaurants in a city
Table 3: deliveries_by_city     → Q3: avg delivery time per city
Table 4: order_items_by_item    → Q4: most popular menu items
Table 5: orders_by_restaurant   → Q5: revenue per restaurant in date range
"""

import os
import sys
import time
import types
import pandas as pd

# ── Python 3.12+ compatibility ────────────────────────────────────────────────
# asyncore was removed in Python 3.12. cassandra-driver's cluster.py tries to
# import it at module load time and raises DependencyException if it's missing.
# We inject a minimal stub so the import proceeds, then force AsyncioConnection.
if sys.version_info >= (3, 12) and "asyncore" not in sys.modules:
    _stub = types.ModuleType("asyncore")
    _stub.dispatcher = type("dispatcher", (), {
        "__init__": lambda self, sock=None, map=None: None,
    })
    _stub.__getattr__ = lambda name: (lambda *a, **k: None)
    sys.modules["asyncore"] = _stub

from cassandra.io.asyncioreactor import AsyncioConnection
from cassandra.cluster import Cluster
from cassandra.policies import ExponentialReconnectionPolicy
from cassandra import ConsistencyLevel
from cassandra.query import BatchStatement, SimpleStatement
from tqdm import tqdm
from datetime import datetime

# ── Config ─────────────────────────────────────────────────────────────────────
DATA_DIR       = os.path.join(os.path.dirname(__file__), "data")
CASSANDRA_HOST = "localhost"
CASSANDRA_PORT = 9042
KEYSPACE       = "food_delivery"
BATCH_SIZE     = 100    # Cassandra batches should be small to avoid warnings

# ── Connection ─────────────────────────────────────────────────────────────────
print("Connecting to Cassandra...")
cluster = Cluster(
    [CASSANDRA_HOST],
    port=CASSANDRA_PORT,
    connection_class=AsyncioConnection,
    reconnection_policy=ExponentialReconnectionPolicy(base_delay=1, max_delay=60),
    protocol_version=4,
)
session = cluster.connect()
print(f"  Connected to Cassandra at {CASSANDRA_HOST}:{CASSANDRA_PORT}")

total_imported = 0

# ── Keyspace & Tables ──────────────────────────────────────────────────────────
def setup_schema():
    print("\nCreating keyspace and tables...")

    session.execute(f"""
        CREATE KEYSPACE IF NOT EXISTS {KEYSPACE}
        WITH replication = {{'class': 'SimpleStrategy', 'replication_factor': 1}}
        AND durable_writes = true;
    """)
    session.set_keyspace(KEYSPACE)

    # Table 1: Query 1 — Get all orders for a customer (paginated)
    # Partition key: customer_id → all orders for one customer on same node
    # Clustering key: order_time DESC → naturally ordered most-recent-first
    session.execute("""
        CREATE TABLE IF NOT EXISTS orders_by_customer (
            customer_id      INT,
            order_time       TIMESTAMP,
            order_id         INT,
            restaurant_id    INT,
            status           TEXT,
            total_amount     DECIMAL,
            delivery_address TEXT,
            delivery_time    TIMESTAMP,
            PRIMARY KEY (customer_id, order_time, order_id)
        ) WITH CLUSTERING ORDER BY (order_time DESC, order_id ASC)
          AND compaction = {'class': 'TimeWindowCompactionStrategy',
                            'compaction_window_unit': 'DAYS',
                            'compaction_window_size': 30};
    """)

    # Table 2: Query 2 — Top restaurants in a city by rating
    # Partition key: city → all restaurants in same city on one partition
    # Clustering key: rating DESC → sorted by rating automatically
    session.execute("""
        CREATE TABLE IF NOT EXISTS restaurants_by_city (
            city           TEXT,
            rating         DECIMAL,
            restaurant_id  INT,
            name           TEXT,
            cuisine_type   TEXT,
            is_active      BOOLEAN,
            PRIMARY KEY (city, rating, restaurant_id)
        ) WITH CLUSTERING ORDER BY (rating DESC, restaurant_id ASC);
    """)

    # Table 3: Query 3 — Delivery stats per city (for avg delivery time)
    # Partition key: city → aggregation happens per city
    # Clustering key: delivery_id → unique row identifier
    session.execute("""
        CREATE TABLE IF NOT EXISTS deliveries_by_city (
            city         TEXT,
            delivery_id  INT,
            order_id     INT,
            agent_id     INT,
            pickup_time  TIMESTAMP,
            dropoff_time TIMESTAMP,
            distance_km  DECIMAL,
            delivery_fee DECIMAL,
            PRIMARY KEY (city, delivery_id)
        );
    """)

    # Table 4: Query 4 — Most ordered menu items globally
    # Partition key: item_id → all order rows for one item on same node
    # Clustering key: order_id → unique per order
    session.execute("""
        CREATE TABLE IF NOT EXISTS order_items_by_item (
            item_id        INT,
            order_id       INT,
            order_item_id  INT,
            quantity       INT,
            unit_price     DECIMAL,
            PRIMARY KEY (item_id, order_id, order_item_id)
        );
    """)

    # Table 5: Query 5 — Revenue per restaurant within date range
    # Partition key: restaurant_id → all orders for one restaurant together
    # Clustering key: order_time → enables range queries on time
    session.execute("""
        CREATE TABLE IF NOT EXISTS orders_by_restaurant (
            restaurant_id  INT,
            order_time     TIMESTAMP,
            order_id       INT,
            customer_id    INT,
            status         TEXT,
            total_amount   DECIMAL,
            PRIMARY KEY (restaurant_id, order_time, order_id)
        ) WITH CLUSTERING ORDER BY (order_time ASC, order_id ASC)
          AND compaction = {'class': 'TimeWindowCompactionStrategy',
                            'compaction_window_unit': 'DAYS',
                            'compaction_window_size': 30};
    """)

    print("  Schema created: 1 keyspace, 5 tables.")

# ── Prepared Statements ────────────────────────────────────────────────────────
def prepare_statements():
    stmts = {}

    stmts["orders_by_customer"] = session.prepare("""
        INSERT INTO orders_by_customer
        (customer_id, order_time, order_id, restaurant_id, status,
         total_amount, delivery_address, delivery_time)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """)

    stmts["restaurants_by_city"] = session.prepare("""
        INSERT INTO restaurants_by_city
        (city, rating, restaurant_id, name, cuisine_type, is_active)
        VALUES (?, ?, ?, ?, ?, ?)
    """)

    stmts["order_items_by_item"] = session.prepare("""
        INSERT INTO order_items_by_item
        (item_id, order_id, order_item_id, quantity, unit_price)
        VALUES (?, ?, ?, ?, ?)
    """)

    stmts["orders_by_restaurant"] = session.prepare("""
        INSERT INTO orders_by_restaurant
        (restaurant_id, order_time, order_id, customer_id, status, total_amount)
        VALUES (?, ?, ?, ?, ?, ?)
    """)

    return stmts

# ── Retry helper ───────────────────────────────────────────────────────────────
def execute_with_retry(session, stmt, max_retries=3):
    for attempt in range(max_retries):
        try:
            session.execute(stmt)
            return
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            time.sleep(2 ** attempt)

# ── Batch insert helper ─────────────────────────────────────────────────────────
def batch_execute(rows_iter, stmt, bind_fn, desc, total):
    global total_imported
    batch   = BatchStatement(consistency_level=ConsistencyLevel.LOCAL_QUORUM)
    batch_n = 0
    count   = 0

    for row in tqdm(rows_iter, total=total, desc=desc, unit="rec"):
        batch.add(stmt, bind_fn(row))
        batch_n += 1
        count   += 1

        if batch_n >= BATCH_SIZE:
            execute_with_retry(session, batch)
            batch   = BatchStatement(consistency_level=ConsistencyLevel.LOCAL_QUORUM)
            batch_n = 0

    if batch_n > 0:
        execute_with_retry(session, batch)

    total_imported += count
    return count

# ── 1. Table: orders_by_customer ───────────────────────────────────────────────
def import_orders_by_customer(stmts):
    print("\n[1/4] Importing orders_by_customer...")
    df = pd.read_csv(os.path.join(DATA_DIR, "orders.csv"),
                     parse_dates=["order_time", "delivery_time"])
    stmt = stmts["orders_by_customer"]

    def bind(row):
        return (
            int(row.customer_id), row.order_time.to_pydatetime(),
            int(row.order_id), int(row.restaurant_id), row.status,
            float(row.total_amount), row.delivery_address,
            row.delivery_time.to_pydatetime(),
        )

    n = batch_execute(df.itertuples(index=False), stmt, bind,
                      "  orders_by_customer", len(df))
    print(f"  -> {n:,} rows inserted into orders_by_customer")

# ── 2. Table: restaurants_by_city ─────────────────────────────────────────────
def import_restaurants_by_city(stmts):
    print("\n[2/4] Importing restaurants_by_city...")
    df   = pd.read_csv(os.path.join(DATA_DIR, "restaurants.csv"))
    stmt = stmts["restaurants_by_city"]

    def bind(row):
        return (
            row.city, float(row.rating), int(row.restaurant_id),
            row.name, row.cuisine_type, bool(row.is_active),
        )

    n = batch_execute(df.itertuples(index=False), stmt, bind,
                      "  restaurants_by_city", len(df))
    print(f"  -> {n:,} rows inserted into restaurants_by_city")

# ── 3. Table: deliveries_by_city ──────────────────────────────────────────────
def import_deliveries_by_city():
    """
    Requires joining deliveries → orders to get city.
    We compute city from delivery_address or use a simplified approach
    by joining on order's restaurant city (approximation for demonstration).
    """
    print("\n[3/4] Importing deliveries_by_city...")
    del_df = pd.read_csv(os.path.join(DATA_DIR, "deliveries.csv"),
                         parse_dates=["pickup_time", "dropoff_time"])
    ord_df = pd.read_csv(os.path.join(DATA_DIR, "orders.csv"))

    # Extract city from delivery_address (last comma-separated token)
    ord_df["city"] = ord_df["delivery_address"].apply(lambda x: x.split(",")[-1].strip())
    city_map = dict(zip(ord_df["order_id"], ord_df["city"]))

    stmt = session.prepare("""
        INSERT INTO deliveries_by_city
        (city, delivery_id, order_id, agent_id,
         pickup_time, dropoff_time, distance_km, delivery_fee)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """)

    def bind(row):
        city = city_map.get(int(row.order_id), "Unknown")
        return (
            city, int(row.delivery_id), int(row.order_id), int(row.agent_id),
            row.pickup_time.to_pydatetime(), row.dropoff_time.to_pydatetime(),
            float(row.distance_km), float(row.delivery_fee),
        )

    n = batch_execute(del_df.itertuples(index=False), stmt, bind,
                      "  deliveries_by_city", len(del_df))
    print(f"  -> {n:,} rows inserted into deliveries_by_city")

# ── 4. Tables: order_items_by_item + orders_by_restaurant ─────────────────────
def import_order_items_and_restaurant_orders(stmts):
    print("\n[4/4] Importing order_items_by_item + orders_by_restaurant...")
    item_df = pd.read_csv(os.path.join(DATA_DIR, "order_items.csv"))
    ord_df  = pd.read_csv(os.path.join(DATA_DIR, "orders.csv"),
                          parse_dates=["order_time", "delivery_time"])

    # ── order_items_by_item ──
    stmt_items = stmts["order_items_by_item"]
    def bind_item(row):
        return (int(row.item_id), int(row.order_id),
                int(row.order_item_id), int(row.quantity), float(row.unit_price))

    n1 = batch_execute(item_df.itertuples(index=False), stmt_items, bind_item,
                       "  order_items_by_item", len(item_df))
    print(f"  -> {n1:,} rows inserted into order_items_by_item")

    # ── orders_by_restaurant ──
    stmt_rest = stmts["orders_by_restaurant"]
    def bind_order(row):
        return (
            int(row.restaurant_id), row.order_time.to_pydatetime(),
            int(row.order_id), int(row.customer_id),
            row.status, float(row.total_amount),
        )

    n2 = batch_execute(ord_df.itertuples(index=False), stmt_rest, bind_order,
                       "  orders_by_restaurant", len(ord_df))
    print(f"  -> {n2:,} rows inserted into orders_by_restaurant")

# ── Summary ─────────────────────────────────────────────────────────────────────
def print_summary(t_start):
    elapsed = time.time() - t_start
    tables = [
        "orders_by_customer", "restaurants_by_city",
        "deliveries_by_city", "order_items_by_item", "orders_by_restaurant",
    ]
    print("\n" + "=" * 55)
    print(f"{'Table':<30} {'Est. Rows':>12}")
    print("-" * 55)
    for tbl in tables:
        # Cassandra COUNT(*) is expensive; use approximation for large tables
        try:
            row = session.execute(f"SELECT COUNT(*) FROM {tbl} LIMIT 1").one()
            count = row[0]
        except Exception:
            count = -1
        print(f"  {tbl:<28} {count:>12,}")
    print("-" * 55)
    print(f"  {'Total records imported':<28} {total_imported:>12,}")
    print(f"  {'Total time':<28} {elapsed:>11.2f}s")
    print("=" * 55)

# ── Entry point ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    t_start = time.time()
    setup_schema()
    stmts = prepare_statements()
    import_orders_by_customer(stmts)
    import_restaurants_by_city(stmts)
    import_deliveries_by_city()
    import_order_items_and_restaurant_orders(stmts)
    print_summary(t_start)
    cluster.shutdown()
