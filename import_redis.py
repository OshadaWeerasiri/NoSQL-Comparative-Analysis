"""
DSCI44042 - NoSQL Databases Assignment
Redis Import Script — Online Food Delivery System

Key naming convention:
  customer:{id}        → Hash of customer fields
  restaurant:{id}      → Hash of restaurant fields
  menu_item:{id}       → Hash of menu item fields
  order:{id}           → Hash of order fields
  order_item:{id}      → Hash of order item fields
  agent:{id}           → Hash of delivery agent fields
  delivery:{id}        → Hash of delivery fields

Secondary index Sets:
  city:customers:{city}          → Set of customer_ids in that city
  city:restaurants:{city}        → Set of restaurant_ids in that city
  customer:orders:{customer_id}  → Set of order_ids for that customer
  restaurant:orders:{rid}        → Set of order_ids for that restaurant
  order:items:{order_id}         → Set of order_item_ids for that order
"""

import os
import time
import pandas as pd
import redis
from tqdm import tqdm
from datetime import datetime

# ── Config ────────────────────────────────────────────────────────────────────
DATA_DIR    = os.path.join(os.path.dirname(__file__), "data")
REDIS_HOST  = "localhost"
REDIS_PORT  = 6379
REDIS_DB    = 0
BATCH_SIZE  = 1000

# ── Connection ─────────────────────────────────────────────────────────────────
print("Connecting to Redis...")
r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=REDIS_DB, decode_responses=True)
r.ping()
print(f"  Connected to Redis at {REDIS_HOST}:{REDIS_PORT}")

# ── Helper ─────────────────────────────────────────────────────────────────────
def flush_pipeline(pipe):
    pipe.execute()
    return r.pipeline()

total_imported = 0

# ── 1. Customers ───────────────────────────────────────────────────────────────
def import_customers():
    global total_imported
    print("\n[1/7] Importing Customers → Redis Hashes + city index Sets...")
    df   = pd.read_csv(os.path.join(DATA_DIR, "customers.csv"))
    pipe = r.pipeline()
    t0   = time.time()

    for i, row in enumerate(tqdm(df.itertuples(index=False), total=len(df), unit="rec")):
        key = f"customer:{row.customer_id}"
        pipe.hset(key, mapping={
            "customer_id":       row.customer_id,
            "name":              row.name,
            "email":             row.email,
            "phone":             row.phone,
            "address":           row.address,
            "city":              row.city,
            "registration_date": row.registration_date,
        })
        # Secondary index: customers in each city
        pipe.sadd(f"city:customers:{row.city}", row.customer_id)

        if (i + 1) % BATCH_SIZE == 0:
            pipe = flush_pipeline(pipe)

    pipe.execute()
    elapsed = time.time() - t0
    total_imported += len(df)
    print(f"  -> {len(df):,} customers imported in {elapsed:.2f}s")

# ── 2. Restaurants ─────────────────────────────────────────────────────────────
def import_restaurants():
    global total_imported
    print("\n[2/7] Importing Restaurants → Redis Hashes + city index Sets...")
    df   = pd.read_csv(os.path.join(DATA_DIR, "restaurants.csv"))
    pipe = r.pipeline()
    t0   = time.time()

    for i, row in enumerate(tqdm(df.itertuples(index=False), total=len(df), unit="rec")):
        key = f"restaurant:{row.restaurant_id}"
        pipe.hset(key, mapping={
            "restaurant_id": row.restaurant_id,
            "name":          row.name,
            "cuisine_type":  row.cuisine_type,
            "city":          row.city,
            "rating":        row.rating,
            "is_active":     str(row.is_active),
        })
        # Secondary index: restaurants per city
        pipe.sadd(f"city:restaurants:{row.city}", row.restaurant_id)
        # Sorted Set for top-rated restaurants per city (score = rating)
        pipe.zadd(f"city:restaurants:rated:{row.city}", {str(row.restaurant_id): float(row.rating)})

        if (i + 1) % BATCH_SIZE == 0:
            pipe = flush_pipeline(pipe)

    pipe.execute()
    elapsed = time.time() - t0
    total_imported += len(df)
    print(f"  -> {len(df):,} restaurants imported in {elapsed:.2f}s")

# ── 3. Menu Items ──────────────────────────────────────────────────────────────
def import_menu_items():
    global total_imported
    print("\n[3/7] Importing Menu Items → Redis Hashes + restaurant index Sets...")
    df   = pd.read_csv(os.path.join(DATA_DIR, "menu_items.csv"))
    pipe = r.pipeline()
    t0   = time.time()

    for i, row in enumerate(tqdm(df.itertuples(index=False), total=len(df), unit="rec")):
        key = f"menu_item:{row.item_id}"
        pipe.hset(key, mapping={
            "item_id":       row.item_id,
            "restaurant_id": row.restaurant_id,
            "item_name":     row.item_name,
            "category":      row.category,
            "price":         row.price,
            "is_available":  str(row.is_available),
        })
        # Secondary index: menu items per restaurant
        pipe.sadd(f"restaurant:menu:{row.restaurant_id}", row.item_id)

        if (i + 1) % BATCH_SIZE == 0:
            pipe = flush_pipeline(pipe)

    pipe.execute()
    elapsed = time.time() - t0
    total_imported += len(df)
    print(f"  -> {len(df):,} menu items imported in {elapsed:.2f}s")

# ── 4. Delivery Agents ─────────────────────────────────────────────────────────
def import_delivery_agents():
    global total_imported
    print("\n[4/7] Importing Delivery Agents → Redis Hashes...")
    df   = pd.read_csv(os.path.join(DATA_DIR, "delivery_agents.csv"))
    pipe = r.pipeline()
    t0   = time.time()

    for i, row in enumerate(tqdm(df.itertuples(index=False), total=len(df), unit="rec")):
        key = f"agent:{row.agent_id}"
        pipe.hset(key, mapping={
            "agent_id":     row.agent_id,
            "name":         row.name,
            "phone":        row.phone,
            "vehicle_type": row.vehicle_type,
            "city":         row.city,
            "rating":       row.rating,
        })
        pipe.sadd(f"city:agents:{row.city}", row.agent_id)

        if (i + 1) % BATCH_SIZE == 0:
            pipe = flush_pipeline(pipe)

    pipe.execute()
    elapsed = time.time() - t0
    total_imported += len(df)
    print(f"  -> {len(df):,} delivery agents imported in {elapsed:.2f}s")

# ── 5. Orders ──────────────────────────────────────────────────────────────────
def import_orders():
    global total_imported
    print("\n[5/7] Importing Orders → Redis Hashes + customer/restaurant index Sets...")
    df   = pd.read_csv(os.path.join(DATA_DIR, "orders.csv"))
    pipe = r.pipeline()
    t0   = time.time()

    for i, row in enumerate(tqdm(df.itertuples(index=False), total=len(df), unit="rec")):
        key = f"order:{row.order_id}"
        pipe.hset(key, mapping={
            "order_id":          row.order_id,
            "customer_id":       row.customer_id,
            "restaurant_id":     row.restaurant_id,
            "order_time":        row.order_time,
            "delivery_time":     row.delivery_time,
            "status":            row.status,
            "total_amount":      row.total_amount,
            "delivery_address":  row.delivery_address,
        })
        # Secondary indexes for relationship traversal
        pipe.sadd(f"customer:orders:{row.customer_id}", row.order_id)
        pipe.sadd(f"restaurant:orders:{row.restaurant_id}", row.order_id)

        if (i + 1) % BATCH_SIZE == 0:
            pipe = flush_pipeline(pipe)

    pipe.execute()
    elapsed = time.time() - t0
    total_imported += len(df)
    print(f"  -> {len(df):,} orders imported in {elapsed:.2f}s")

# ── 6. Order Items ─────────────────────────────────────────────────────────────
def import_order_items():
    global total_imported
    print("\n[6/7] Importing Order Items → Redis Hashes + order index Sets...")
    df   = pd.read_csv(os.path.join(DATA_DIR, "order_items.csv"))
    pipe = r.pipeline()
    t0   = time.time()

    for i, row in enumerate(tqdm(df.itertuples(index=False), total=len(df), unit="rec")):
        key = f"order_item:{row.order_item_id}"
        pipe.hset(key, mapping={
            "order_item_id": row.order_item_id,
            "order_id":      row.order_id,
            "item_id":       row.item_id,
            "quantity":      row.quantity,
            "unit_price":    row.unit_price,
        })
        # Secondary index: items per order
        pipe.sadd(f"order:items:{row.order_id}", row.order_item_id)
        # Sorted Set for item popularity (score = count of orders)
        pipe.zincrby("global:item:popularity", 1, str(row.item_id))

        if (i + 1) % BATCH_SIZE == 0:
            pipe = flush_pipeline(pipe)

    pipe.execute()
    elapsed = time.time() - t0
    total_imported += len(df)
    print(f"  -> {len(df):,} order items imported in {elapsed:.2f}s")

# ── 7. Deliveries ──────────────────────────────────────────────────────────────
def import_deliveries():
    global total_imported
    print("\n[7/7] Importing Deliveries → Redis Hashes + agent index Sets...")
    df   = pd.read_csv(os.path.join(DATA_DIR, "deliveries.csv"))
    pipe = r.pipeline()
    t0   = time.time()

    for i, row in enumerate(tqdm(df.itertuples(index=False), total=len(df), unit="rec")):
        key = f"delivery:{row.delivery_id}"
        pipe.hset(key, mapping={
            "delivery_id":  row.delivery_id,
            "order_id":     row.order_id,
            "agent_id":     row.agent_id,
            "pickup_time":  row.pickup_time,
            "dropoff_time": row.dropoff_time,
            "distance_km":  row.distance_km,
            "delivery_fee": row.delivery_fee,
        })
        pipe.sadd(f"agent:deliveries:{row.agent_id}", row.delivery_id)
        pipe.sadd(f"order:delivery:{row.order_id}", row.delivery_id)

        if (i + 1) % BATCH_SIZE == 0:
            pipe = flush_pipeline(pipe)

    pipe.execute()
    elapsed = time.time() - t0
    total_imported += len(df)
    print(f"  -> {len(df):,} deliveries imported in {elapsed:.2f}s")

# ── Summary ─────────────────────────────────────────────────────────────────────
def print_summary(total_start):
    elapsed = time.time() - total_start
    info    = r.info("keyspace")
    total_keys = r.dbsize()
    print("\n" + "=" * 50)
    print(f"  Total records imported : {total_imported:>12,}")
    print(f"  Total Redis keys       : {total_keys:>12,}")
    print(f"  Total time             : {elapsed:>11.2f}s")
    print("=" * 50)

# ── Entry point ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    t_start = time.time()
    import_customers()
    import_restaurants()
    import_menu_items()
    import_delivery_agents()
    import_orders()
    import_order_items()
    import_deliveries()
    print_summary(t_start)
