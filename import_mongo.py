"""
DSCI44042 - NoSQL Databases Assignment
MongoDB Import Script — Online Food Delivery System

Collections:
  customers        → one document per customer
  restaurants      → one document per restaurant (with embedded menu items)
  orders           → one document per order (with embedded order_items array)
  delivery_agents  → one document per agent
  deliveries       → one document per delivery

Design Decisions:
  - Order items are EMBEDDED inside orders (read together, never queried alone)
  - Menu items are EMBEDDED inside restaurants (naturally owned, <100 per restaurant)
  - Deliveries REFERENCE orders by order_id (separate lifecycle, updated by agents)
"""

import os
import time
import pandas as pd
from pymongo import MongoClient, ASCENDING, DESCENDING
from pymongo import errors as mongo_errors
from tqdm import tqdm
from collections import defaultdict
from datetime import datetime

# ── Config ─────────────────────────────────────────────────────────────────────
DATA_DIR   = os.path.join(os.path.dirname(__file__), "data")
MONGO_URI  = "mongodb://localhost:27017/"
DB_NAME    = "food_delivery"
BATCH_SIZE = 1000

# ── Connection ─────────────────────────────────────────────────────────────────
print("Connecting to MongoDB...")
client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
client.admin.command("ping")
db = client[DB_NAME]
print(f"  Connected. Database: {DB_NAME}")

total_imported = 0

# ── Helper ─────────────────────────────────────────────────────────────────────
def batch_insert(collection, docs, desc=""):
    global total_imported
    inserted = 0
    for start in tqdm(range(0, len(docs), BATCH_SIZE), desc=desc, unit="batch"):
        batch = docs[start : start + BATCH_SIZE]
        try:
            collection.insert_many(batch, ordered=False)
            inserted += len(batch)
        except mongo_errors.BulkWriteError as bwe:
            inserted += bwe.details.get("nInserted", 0)
    total_imported += inserted
    return inserted

# ── 1. Customers ───────────────────────────────────────────────────────────────
def import_customers():
    print("\n[1/5] Importing Customers...")
    df   = pd.read_csv(os.path.join(DATA_DIR, "customers.csv"))
    docs = df.to_dict(orient="records")
    col  = db["customers"]
    col.drop()
    n = batch_insert(col, docs, desc="  customers")

    # Indexes: email (unique), city (frequent filter)
    col.create_index([("email", ASCENDING)], unique=True, name="idx_email")
    col.create_index([("city", ASCENDING)],              name="idx_city")
    col.create_index([("customer_id", ASCENDING)], unique=True, name="idx_customer_id")
    print(f"  -> {n:,} customers | indexes: customer_id, email, city")

# ── 2. Restaurants + embedded Menu Items ────────────────────────────────────────
def import_restaurants():
    print("\n[2/5] Importing Restaurants (with embedded Menu Items)...")
    rest_df = pd.read_csv(os.path.join(DATA_DIR, "restaurants.csv"))
    menu_df = pd.read_csv(os.path.join(DATA_DIR, "menu_items.csv"))

    # Build restaurant_id → list of menu items lookup
    menu_by_rest = defaultdict(list)
    for row in tqdm(menu_df.itertuples(index=False), total=len(menu_df),
                    desc="  indexing menu items", unit="rec"):
        menu_by_rest[row.restaurant_id].append({
            "item_id":       int(row.item_id),
            "item_name":     row.item_name,
            "category":      row.category,
            "price":         float(row.price),
            "is_available":  bool(row.is_available),
        })

    docs = []
    for row in tqdm(rest_df.itertuples(index=False), total=len(rest_df),
                    desc="  building restaurant docs", unit="rec"):
        docs.append({
            "restaurant_id": int(row.restaurant_id),
            "name":          row.name,
            "cuisine_type":  row.cuisine_type,
            "city":          row.city,
            "rating":        float(row.rating),
            "is_active":     bool(row.is_active),
            "menu_items":    menu_by_rest[row.restaurant_id],  # EMBEDDED
        })

    col = db["restaurants"]
    col.drop()
    n = batch_insert(col, docs, desc="  inserting restaurants")

    col.create_index([("restaurant_id", ASCENDING)], unique=True, name="idx_restaurant_id")
    col.create_index([("city", ASCENDING)],                        name="idx_city")
    col.create_index([("rating", DESCENDING)],                     name="idx_rating")
    col.create_index([("city", ASCENDING), ("rating", DESCENDING)],name="idx_city_rating")
    col.create_index([("menu_items.item_id", ASCENDING)],          name="idx_menu_item_id")
    print(f"  -> {n:,} restaurants (each with embedded menu items) | 5 indexes created")

# ── 3. Orders + embedded Order Items ──────────────────────────────────────────
def import_orders():
    print("\n[3/5] Importing Orders (with embedded Order Items)...")
    ord_df  = pd.read_csv(os.path.join(DATA_DIR, "orders.csv"))
    item_df = pd.read_csv(os.path.join(DATA_DIR, "order_items.csv"))

    # Build order_id → list of order items lookup
    items_by_order = defaultdict(list)
    for row in tqdm(item_df.itertuples(index=False), total=len(item_df),
                    desc="  indexing order items", unit="rec"):
        items_by_order[row.order_id].append({
            "order_item_id": int(row.order_item_id),
            "item_id":       int(row.item_id),
            "quantity":      int(row.quantity),
            "unit_price":    float(row.unit_price),
        })

    docs = []
    for row in tqdm(ord_df.itertuples(index=False), total=len(ord_df),
                    desc="  building order docs", unit="rec"):
        docs.append({
            "order_id":         int(row.order_id),
            "customer_id":      int(row.customer_id),
            "restaurant_id":    int(row.restaurant_id),
            "order_time":       row.order_time,
            "delivery_time":    row.delivery_time,
            "status":           row.status,
            "total_amount":     float(row.total_amount),
            "delivery_address": row.delivery_address,
            "order_items":      items_by_order[row.order_id],  # EMBEDDED
        })

    col = db["orders"]
    col.drop()
    n = batch_insert(col, docs, desc="  inserting orders")

    col.create_index([("order_id", ASCENDING)],     unique=True, name="idx_order_id")
    col.create_index([("customer_id", ASCENDING)],              name="idx_customer_id")
    col.create_index([("restaurant_id", ASCENDING)],            name="idx_restaurant_id")
    col.create_index([("status", ASCENDING)],                   name="idx_status")
    col.create_index([("order_time", DESCENDING)],              name="idx_order_time")
    col.create_index([("order_items.item_id", ASCENDING)],      name="idx_item_id")
    col.create_index(
        [("restaurant_id", ASCENDING), ("order_time", DESCENDING)],
        name="idx_rest_time"
    )
    print(f"  -> {n:,} orders (each with embedded order items) | 7 indexes created")

# ── 4. Delivery Agents ─────────────────────────────────────────────────────────
def import_delivery_agents():
    print("\n[4/5] Importing Delivery Agents...")
    df   = pd.read_csv(os.path.join(DATA_DIR, "delivery_agents.csv"))
    docs = df.to_dict(orient="records")
    col  = db["delivery_agents"]
    col.drop()
    n = batch_insert(col, docs, desc="  agents")

    col.create_index([("agent_id", ASCENDING)], unique=True, name="idx_agent_id")
    col.create_index([("city", ASCENDING)],                  name="idx_city")
    print(f"  -> {n:,} delivery agents | indexes: agent_id, city")

# ── 5. Deliveries ──────────────────────────────────────────────────────────────
def import_deliveries():
    print("\n[5/5] Importing Deliveries...")
    df   = pd.read_csv(os.path.join(DATA_DIR, "deliveries.csv"))
    docs = df.to_dict(orient="records")
    col  = db["deliveries"]
    col.drop()
    n = batch_insert(col, docs, desc="  deliveries")

    col.create_index([("delivery_id", ASCENDING)], unique=True, name="idx_delivery_id")
    col.create_index([("order_id", ASCENDING)],               name="idx_order_id")
    col.create_index([("agent_id", ASCENDING)],               name="idx_agent_id")
    print(f"  -> {n:,} deliveries | indexes: delivery_id, order_id, agent_id")

# ── Summary ─────────────────────────────────────────────────────────────────────
def print_summary(t_start):
    elapsed = time.time() - t_start
    print("\n" + "=" * 50)
    print(f"{'Collection':<25} {'Documents':>12}")
    print("-" * 50)
    for col_name in ["customers", "restaurants", "orders", "delivery_agents", "deliveries"]:
        count = db[col_name].count_documents({})
        print(f"  {col_name:<23} {count:>12,}")
    print("-" * 50)
    print(f"  {'Total records imported':<23} {total_imported:>12,}")
    print(f"  {'Total time':<23} {elapsed:>11.2f}s")
    print("=" * 50)

# ── Entry point ──────────────────────────────────────────────────────────────
if __name__ == "__main__":
    t_start = time.time()
    import_customers()
    import_restaurants()
    import_orders()
    import_delivery_agents()
    import_deliveries()
    print_summary(t_start)
    client.close()
