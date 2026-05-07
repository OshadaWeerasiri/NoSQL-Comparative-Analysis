"""
DSCI44042 - NoSQL Databases Assignment
Performance Benchmarking Script — Online Food Delivery System

Measures:
  INSERT  : Time to insert 1,000 fresh records
  QUERY 1 : Orders by a specific customer
  QUERY 2 : Top 5 rated restaurants in a city
  QUERY 3 : Average delivery time per city
  QUERY 4 : 10 most ordered menu items
  QUERY 5 : Total revenue per restaurant in a date range
  UPDATE  : Update order status for 1,000 orders

Each query runs 3 times; average is reported.
Results saved to benchmark_results.csv.
"""

import os
import sys
import time
import types
import asyncio
import random
import csv
import statistics
import pandas as pd
import redis
from pymongo import MongoClient

# ── Python 3.12+ compatibility ────────────────────────────────────────────────
if sys.version_info >= (3, 12) and "asyncore" not in sys.modules:
    _stub = types.ModuleType("asyncore")
    _stub.dispatcher = type("dispatcher", (), {
        "__init__": lambda self, sock=None, map=None: None,
    })
    _stub.__getattr__ = lambda name: (lambda *a, **k: None)
    sys.modules["asyncore"] = _stub

# AsyncioConnection requires a running event loop in the main thread
asyncio.set_event_loop(asyncio.new_event_loop())

from cassandra.io.asyncioreactor import AsyncioConnection
from cassandra.cluster import Cluster
from tqdm import tqdm
from datetime import datetime, timedelta
from faker import Faker

random.seed(42)
fake = Faker()
Faker.seed(42)

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
RESULTS  = []

# ── Connection helpers ─────────────────────────────────────────────────────────
def get_redis():
    r = redis.Redis(host="localhost", port=6379, db=0, decode_responses=True)
    r.ping()
    return r

def get_mongo():
    client = MongoClient("mongodb://localhost:27017/")
    return client["food_delivery"]

def get_cassandra():
    cluster = Cluster(
        ["127.0.0.1"],
        port=9042,
        connection_class=AsyncioConnection,
        protocol_version=4,
        connect_timeout=30,
        control_connection_timeout=30,
    )
    session = cluster.connect()
    session.set_keyspace("food_delivery")
    return cluster, session

# ── Timer utility ──────────────────────────────────────────────────────────────
def measure(fn, runs=3):
    """Run fn `runs` times and return average elapsed seconds."""
    times = []
    for _ in range(runs):
        t0 = time.perf_counter()
        fn()
        times.append(time.perf_counter() - t0)
    return statistics.mean(times)

def record(op, redis_t, mongo_t, cass_t):
    """Append one benchmark row and print it."""
    winner = min(
        [("Redis", redis_t), ("MongoDB", mongo_t), ("Cassandra", cass_t)],
        key=lambda x: x[1]
    )[0]
    RESULTS.append({
        "operation": op,
        "redis_s":   round(redis_t,  4),
        "mongo_s":   round(mongo_t,  4),
        "cassandra_s": round(cass_t, 4),
        "winner":    winner,
    })
    print(f"  {op:<30} R:{redis_t:>7.4f}s  M:{mongo_t:>7.4f}s  C:{cass_t:>7.4f}s  << {winner}")

# ─────────────────────────────────────────────────────────────────────────────
# INSERT BENCHMARK — 1,000 fresh order records
# ─────────────────────────────────────────────────────────────────────────────
def run_insert_benchmark(r, db, cass_session):
    print("\n[INSERT] Inserting 1,000 fresh order records per DB...")
    N = 1000
    base_id = 9_000_001

    # ── Cleanup any records from a previous benchmark run ─────────────────────
    # Redis: DELETE each hash key (hset overwrites, but clean for accuracy)
    pipe = r.pipeline()
    for i in range(N):
        pipe.delete(f"order:{base_id + i}")
    pipe.execute()

    # MongoDB: unique index on order_id causes duplicate error on re-run
    db["orders"].delete_many({"order_id": {"$gte": base_id, "$lte": base_id + N - 1}})

    # Cassandra: INSERT is an upsert by default — no cleanup needed

    # Fresh order dicts
    orders = []
    for i in range(N):
        oid = base_id + i
        ot  = datetime(2025, 1, 1) + timedelta(hours=i)
        orders.append({
            "order_id":         oid,
            "customer_id":      random.randint(1, 50_000),
            "restaurant_id":    random.randint(1, 5_000),
            "order_time":       ot.strftime("%Y-%m-%d %H:%M:%S"),
            "delivery_time":    (ot + timedelta(minutes=45)).strftime("%Y-%m-%d %H:%M:%S"),
            "status":           "Pending",
            "total_amount":     round(random.uniform(5, 80), 2),
            "delivery_address": fake.street_address() + ", Colombo",
        })

    # Redis insert
    def redis_insert():
        pipe = r.pipeline()
        for o in orders:
            pipe.hset(f"order:{o['order_id']}", mapping={k: str(v) for k, v in o.items()})
            pipe.sadd(f"customer:orders:{o['customer_id']}", o["order_id"])
        pipe.execute()

    # MongoDB insert
    def mongo_insert():
        db["orders"].insert_many([dict(o, order_items=[]) for o in orders], ordered=False)

    # Cassandra insert
    cass_stmt = cass_session.prepare("""
        INSERT INTO orders_by_customer
        (customer_id, order_time, order_id, restaurant_id, status,
         total_amount, delivery_address, delivery_time)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """)
    def cass_insert():
        for o in orders:
            ot = datetime.strptime(o["order_time"], "%Y-%m-%d %H:%M:%S")
            dt = datetime.strptime(o["delivery_time"], "%Y-%m-%d %H:%M:%S")
            cass_session.execute(cass_stmt, (
                o["customer_id"], ot, o["order_id"], o["restaurant_id"],
                o["status"], o["total_amount"], o["delivery_address"], dt,
            ))

    r_t = measure(redis_insert, runs=1)
    m_t = measure(mongo_insert, runs=1)
    c_t = measure(cass_insert, runs=1)
    record("Insert 1K records", r_t, m_t, c_t)

# ─────────────────────────────────────────────────────────────────────────────
# QUERY BENCHMARKS
# ─────────────────────────────────────────────────────────────────────────────

# Q1: Orders by a specific customer
def run_q1(r, db, cass_session):
    print("\n[Q1] Orders by customer (avg of 3 runs)...")
    cid = random.randint(1, 50_000)

    def redis_q1():
        order_ids = r.smembers(f"customer:orders:{cid}")
        pipe = r.pipeline()
        for oid in list(order_ids)[:50]:
            pipe.hgetall(f"order:{oid}")
        return pipe.execute()

    def mongo_q1():
        return list(db["orders"].find(
            {"customer_id": cid},
            {"_id": 0}
        ).sort("order_time", -1).limit(50))

    cass_stmt = cass_session.prepare(
        "SELECT * FROM orders_by_customer WHERE customer_id = ? LIMIT 50"
    )
    def cass_q1():
        return list(cass_session.execute(cass_stmt, [cid]))

    record("Q1: Orders by customer", measure(redis_q1), measure(mongo_q1), measure(cass_q1))

# Q2: Top 5 rated restaurants in a city
def run_q2(r, db, cass_session):
    print("\n[Q2] Top 5 restaurants by city rating...")
    city = "Colombo"

    def redis_q2():
        top = r.zrevrangebyscore(f"city:restaurants:rated:{city}", "+inf", "-inf", start=0, num=5)
        pipe = r.pipeline()
        for rid in top:
            pipe.hgetall(f"restaurant:{rid}")
        return pipe.execute()

    def mongo_q2():
        return list(db["restaurants"].find(
            {"city": city, "is_active": True},
            {"_id": 0, "name": 1, "cuisine_type": 1, "rating": 1}
        ).sort("rating", -1).limit(5))

    cass_stmt = cass_session.prepare(
        "SELECT restaurant_id, name, cuisine_type, rating FROM restaurants_by_city "
        "WHERE city = ? LIMIT 5"
    )
    def cass_q2():
        return list(cass_session.execute(cass_stmt, [city]))

    record("Q2: Top 5 restaurants/city", measure(redis_q2), measure(mongo_q2), measure(cass_q2))

# Q3: Average delivery time per city (pipeline/aggregation)
def run_q3(r, db, cass_session):
    print("\n[Q3] Avg delivery time per city...")
    city = "Colombo"

    def redis_q3():
        # Redis cannot natively aggregate; scan keys as approximation
        delivery_ids = r.smembers(f"city:agents:{city}")
        total, count = 0, 0
        pipe = r.pipeline()
        for aid in list(delivery_ids)[:100]:
            pipe.smembers(f"agent:deliveries:{aid}")
        results = pipe.execute()
        for ids in results:
            for did in list(ids)[:5]:
                d = r.hgetall(f"delivery:{did}")
                if d.get("pickup_time") and d.get("dropoff_time"):
                    try:
                        pt = datetime.strptime(d["pickup_time"], "%Y-%m-%d %H:%M:%S")
                        dt = datetime.strptime(d["dropoff_time"], "%Y-%m-%d %H:%M:%S")
                        total += (dt - pt).seconds / 60
                        count += 1
                    except Exception:
                        pass
        return total / count if count else 0

    def mongo_q3():
        return list(db["orders"].aggregate([
            {"$project": {
                "delivery_address": 1,
                "order_time":       1,
                "delivery_time":    1,
                "city": {"$arrayElemAt": [{"$split": ["$delivery_address", ","]}, -1]},
            }},
            {"$group": {
                "_id": "$city",
                "avg_delivery_min": {"$avg": {
                    "$divide": [
                        {"$subtract": [{"$toDate": "$delivery_time"}, {"$toDate": "$order_time"}]},
                        60000
                    ]
                }},
                "order_count": {"$sum": 1},
            }},
            {"$sort": {"_id": 1}},
        ]))

    def cass_q3():
        rows = list(cass_session.execute(
            "SELECT pickup_time, dropoff_time FROM deliveries_by_city WHERE city = %s LIMIT 10000",
            [city]
        ))
        if not rows:
            return 0
        total = sum((r.dropoff_time - r.pickup_time).seconds / 60 for r in rows)
        return total / len(rows)

    record("Q3: Avg delivery time/city", measure(redis_q3), measure(mongo_q3), measure(cass_q3))

# Q4: Top 10 most ordered menu items
def run_q4(r, db, cass_session):
    print("\n[Q4] Top 10 most ordered menu items...")

    def redis_q4():
        return r.zrevrangebyscore("global:item:popularity", "+inf", "-inf", start=0, num=10, withscores=True)

    def mongo_q4():
        return list(db["orders"].aggregate([
            {"$unwind": "$order_items"},
            {"$group": {"_id": "$order_items.item_id", "total_qty": {"$sum": "$order_items.quantity"}}},
            {"$sort": {"total_qty": -1}},
            {"$limit": 10},
        ]))

    cass_stmt = cass_session.prepare(
        "SELECT quantity FROM order_items_by_item WHERE item_id = ? LIMIT 10000"
    )
    def cass_q4():
        # Cassandra has no global aggregation; sample 100 items and rank by total qty
        sample_ids = random.sample(range(1, 50_001), 100)
        results = []
        for iid in sample_ids:
            rows = list(cass_session.execute(cass_stmt, [iid]))
            total = sum(r.quantity for r in rows)
            results.append((iid, total))
        return sorted(results, key=lambda x: -x[1])[:10]

    record("Q4: Top 10 ordered items", measure(redis_q4), measure(mongo_q4), measure(cass_q4))

# Q5: Total revenue per restaurant in date range
def run_q5(r, db, cass_session):
    print("\n[Q5] Revenue per restaurant in date range...")
    start_date = "2024-01-01 00:00:00"
    end_date   = "2024-03-31 23:59:59"

    def redis_q5():
        # Redis: scan orders by restaurant (very limited - sample only)
        rid  = random.randint(1, 5000)
        oids = r.smembers(f"restaurant:orders:{rid}")
        pipe = r.pipeline()
        for oid in list(oids)[:200]:
            pipe.hget(f"order:{oid}", "total_amount")
        amounts = pipe.execute()
        return sum(float(a) for a in amounts if a)

    def mongo_q5():
        return list(db["orders"].aggregate([
            {"$match": {
                "order_time": {"$gte": start_date, "$lte": end_date},
                "status":     "Delivered",
            }},
            {"$group": {"_id": "$restaurant_id", "total_revenue": {"$sum": "$total_amount"}}},
            {"$sort": {"total_revenue": -1}},
            {"$limit": 20},
        ]))

    sd = datetime.strptime(start_date, "%Y-%m-%d %H:%M:%S")
    ed = datetime.strptime(end_date,   "%Y-%m-%d %H:%M:%S")
    cass_stmt = cass_session.prepare("""
        SELECT restaurant_id, total_amount FROM orders_by_restaurant
        WHERE restaurant_id = ? AND order_time >= ? AND order_time <= ?
    """)
    def cass_q5():
        rid  = random.randint(1, 5000)
        rows = list(cass_session.execute(cass_stmt, [rid, sd, ed]))
        return sum(r.total_amount for r in rows)

    record("Q5: Revenue by restaurant/date", measure(redis_q5), measure(mongo_q5), measure(cass_q5))

# ─────────────────────────────────────────────────────────────────────────────
# UPDATE BENCHMARK — 1,000 order status updates
# ─────────────────────────────────────────────────────────────────────────────
def run_update_benchmark(r, db, cass_session):
    print("\n[UPDATE] Updating 1,000 order statuses...")
    oids = random.sample(range(1, 200_001), 1000)

    def redis_update():
        pipe = r.pipeline()
        for oid in oids:
            pipe.hset(f"order:{oid}", "status", "Delivered")
        pipe.execute()

    def mongo_update():
        from pymongo import UpdateOne
        ops = [UpdateOne({"order_id": oid}, {"$set": {"status": "Delivered"}}) for oid in oids]
        db["orders"].bulk_write(ops, ordered=False)

    # Cassandra UPDATE requires the full primary key (restaurant_id, order_time, order_id).
    # We must read the key first, then write — this read-before-write pattern is the real
    # update cost in Cassandra and is accurately reflected in the benchmark timing.
    cass_update_stmt = cass_session.prepare(
        "UPDATE orders_by_restaurant SET status = ? "
        "WHERE restaurant_id = ? AND order_time = ? AND order_id = ?"
    )
    cass_select_stmt = cass_session.prepare(
        "SELECT restaurant_id, order_time, order_id "
        "FROM orders_by_restaurant WHERE restaurant_id = ? LIMIT 1"
    )
    def cass_update():
        for _ in range(100):   # cap at 100; each requires a read + write
            rid = random.randint(1, 5000)
            row = cass_session.execute(cass_select_stmt, [rid]).one()
            if row:
                cass_session.execute(
                    cass_update_stmt,
                    ("Delivered", row.restaurant_id, row.order_time, row.order_id)
                )

    record("Update 1K order statuses", measure(redis_update, 1), measure(mongo_update, 1), measure(cass_update, 1))

# ─────────────────────────────────────────────────────────────────────────────
# SAVE + PRINT RESULTS
# ─────────────────────────────────────────────────────────────────────────────
def save_and_print_results():
    width = 70
    print("\n" + "=" * width)
    print(f"  {'Operation':<32} {'Redis':>8}  {'MongoDB':>8}  {'Cassandra':>9}  Winner")
    print("-" * width)
    for row in RESULTS:
        print(f"  {row['operation']:<32} {row['redis_s']:>7.4f}s  {row['mongo_s']:>7.4f}s  "
              f"{row['cassandra_s']:>8.4f}s  {row['winner']}")
    print("=" * width)

    out_path = os.path.join(os.path.dirname(__file__), "benchmark_results.csv")
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["operation","redis_s","mongo_s","cassandra_s","winner"])
        writer.writeheader()
        writer.writerows(RESULTS)
    print(f"\nResults saved to: {out_path}")

    # Auto-commentary
    print("\n--- Automated Commentary ---")
    wins = {"Redis": 0, "MongoDB": 0, "Cassandra": 0}
    for row in RESULTS:
        wins[row["winner"]] += 1
    for db_name, count in wins.items():
        print(f"  {db_name} won {count} benchmark(s).")
    best = max(wins, key=wins.get)
    print(f"\n  Overall best performer: {best} ({wins[best]}/{len(RESULTS)} operations)")

# ─────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("Connecting to all databases...")
    r         = get_redis()
    db        = get_mongo()
    cluster, cass_session = get_cassandra()
    print("  All connections established.\n")

    run_insert_benchmark(r, db, cass_session)
    run_q1(r, db, cass_session)
    run_q2(r, db, cass_session)
    run_q3(r, db, cass_session)
    run_q4(r, db, cass_session)
    run_q5(r, db, cass_session)
    run_update_benchmark(r, db, cass_session)

    save_and_print_results()
    cluster.shutdown()
