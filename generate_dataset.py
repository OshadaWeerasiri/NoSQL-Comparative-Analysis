"""
DSCI44042 - NoSQL Databases Assignment
Dataset Generator for Online Food Delivery System
Generates exactly 1,000,000 records across 7 entities.

Record Distribution:
  Customers       :  50,000
  Restaurants     :   5,000
  Menu Items      :  50,000
  Orders          : 200,000
  Order Items     : 600,000  (avg 3 per order)
  Delivery Agents :  10,000
  Deliveries      :  85,000
  TOTAL           : 1,000,000
"""

import os
import csv
import random
from datetime import datetime, timedelta
from faker import Faker
from tqdm import tqdm

# ── Reproducibility ──────────────────────────────────────────────────────────
random.seed(42)
fake = Faker()
Faker.seed(42)

# ── Output directory ──────────────────────────────────────────────────────────
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(DATA_DIR, exist_ok=True)

# ── Domain constants ──────────────────────────────────────────────────────────
SRI_LANKAN_CITIES = [
    "Colombo", "Kandy", "Galle", "Negombo", "Jaffna",
    "Matara", "Kurunegala", "Ratnapura", "Badulla", "Anuradhapura",
    "Trincomalee", "Batticaloa", "Nuwara Eliya", "Kalutara", "Gampaha",
]

CUISINE_TYPES = [
    "Sri Lankan", "Indian", "Chinese", "Italian", "Thai",
    "Burger", "Pizza", "Seafood", "BBQ", "Vegan",
    "Desserts", "Fast Food", "Japanese", "Middle Eastern", "Korean",
]

MENU_CATEGORIES = [
    "Appetizer", "Main Course", "Dessert", "Beverage",
    "Side Dish", "Breakfast", "Combo Meal", "Snacks",
]

VEHICLE_TYPES = ["Motorcycle", "Bicycle", "Car", "Scooter", "Three-Wheeler"]

ORDER_STATUSES = ["Pending", "Confirmed", "Preparing", "Out for Delivery", "Delivered", "Cancelled"]

FOOD_ITEM_TEMPLATES = [
    "Chicken Rice", "Egg Fried Rice", "Fish Curry", "Dhal Curry", "Kottu Roti",
    "Hoppers", "String Hoppers", "Biryani", "Noodles", "Burger", "Pizza Slice",
    "Grilled Chicken", "Veggie Wrap", "Mutton Roll", "Crab Curry", "Prawn Masala",
    "Milk Rice", "Watalappan", "Ice Cream", "Mango Lassi", "Short Eats Platter",
    "Club Sandwich", "Pasta Arrabiata", "Caesar Salad", "Spring Rolls",
]

# ── Counts ────────────────────────────────────────────────────────────────────
N_CUSTOMERS       = 50_000
N_RESTAURANTS     = 5_000
N_MENU_ITEMS      = 50_000   # 10 per restaurant avg
N_ORDERS          = 200_000
N_ORDER_ITEMS     = 600_000  # 3 per order avg
N_DELIVERY_AGENTS = 10_000
N_DELIVERIES      = 85_000

# ── Helper functions ──────────────────────────────────────────────────────────

def random_date(start: datetime, end: datetime) -> datetime:
    delta = end - start
    return start + timedelta(seconds=random.randint(0, int(delta.total_seconds())))

def fmt_dt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")

def write_csv(filename: str, fieldnames: list, rows: list) -> str:
    path = os.path.join(DATA_DIR, filename)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    return path

# ── 1. Customers ──────────────────────────────────────────────────────────────

def generate_customers():
    print("\n[1/7] Generating Customers...")
    reg_start = datetime(2020, 1, 1)
    reg_end   = datetime(2024, 12, 31)
    rows = []
    for i in tqdm(range(1, N_CUSTOMERS + 1), unit="rec"):
        rows.append({
            "customer_id":         i,
            "name":                fake.name(),
            "email":               fake.unique.email(),
            "phone":               fake.numerify("+94 7# ### ####"),
            "address":             fake.street_address(),
            "city":                random.choice(SRI_LANKAN_CITIES),
            "registration_date":   fmt_dt(random_date(reg_start, reg_end)),
        })
    write_csv("customers.csv", list(rows[0].keys()), rows)
    print(f"  -> {len(rows):,} customers saved.")
    return [r["customer_id"] for r in rows]

# ── 2. Restaurants ────────────────────────────────────────────────────────────

def generate_restaurants():
    print("\n[2/7] Generating Restaurants...")
    rows = []
    for i in tqdm(range(1, N_RESTAURANTS + 1), unit="rec"):
        rows.append({
            "restaurant_id": i,
            "name":          fake.company() + " " + random.choice(["Kitchen", "Bistro", "House", "Corner", "Eats"]),
            "cuisine_type":  random.choice(CUISINE_TYPES),
            "city":          random.choice(SRI_LANKAN_CITIES),
            "rating":        round(random.uniform(2.5, 5.0), 1),
            "is_active":     random.choices([True, False], weights=[90, 10])[0],
        })
    write_csv("restaurants.csv", list(rows[0].keys()), rows)
    print(f"  -> {len(rows):,} restaurants saved.")
    return [r["restaurant_id"] for r in rows]

# ── 3. Menu Items ─────────────────────────────────────────────────────────────

def generate_menu_items(restaurant_ids: list):
    print("\n[3/7] Generating Menu Items...")
    rows = []
    # Distribute menu items across restaurants (roughly 10 each)
    item_id = 1
    rest_cycle = restaurant_ids * (N_MENU_ITEMS // N_RESTAURANTS)
    # Handle remainder
    rest_cycle += random.sample(restaurant_ids, N_MENU_ITEMS - len(rest_cycle))
    random.shuffle(rest_cycle)

    for rid in tqdm(rest_cycle, unit="rec"):
        base_name = random.choice(FOOD_ITEM_TEMPLATES)
        rows.append({
            "item_id":       item_id,
            "restaurant_id": rid,
            "item_name":     base_name,
            "category":      random.choice(MENU_CATEGORIES),
            "price":         round(random.uniform(1.99, 25.99), 2),
            "is_available":  random.choices([True, False], weights=[85, 15])[0],
        })
        item_id += 1

    write_csv("menu_items.csv", list(rows[0].keys()), rows)
    print(f"  -> {len(rows):,} menu items saved.")
    return [(r["item_id"], r["restaurant_id"], r["price"]) for r in rows]

# ── 4. Delivery Agents ────────────────────────────────────────────────────────

def generate_delivery_agents():
    print("\n[4/7] Generating Delivery Agents...")
    rows = []
    for i in tqdm(range(1, N_DELIVERY_AGENTS + 1), unit="rec"):
        rows.append({
            "agent_id":     i,
            "name":         fake.name(),
            "phone":        fake.numerify("+94 7# ### ####"),
            "vehicle_type": random.choice(VEHICLE_TYPES),
            "city":         random.choice(SRI_LANKAN_CITIES),
            "rating":       round(random.uniform(3.0, 5.0), 1),
        })
    write_csv("delivery_agents.csv", list(rows[0].keys()), rows)
    print(f"  -> {len(rows):,} delivery agents saved.")
    return [r["agent_id"] for r in rows]

# ── 5. Orders ─────────────────────────────────────────────────────────────────

def generate_orders(customer_ids: list, restaurant_ids: list):
    print("\n[5/7] Generating Orders...")
    rows = []
    ord_start = datetime(2022, 1, 1)
    ord_end   = datetime(2024, 12, 31)
    statuses  = ORDER_STATUSES

    for i in tqdm(range(1, N_ORDERS + 1), unit="rec"):
        order_time    = random_date(ord_start, ord_end)
        delivery_mins = random.randint(20, 90)
        delivery_time = order_time + timedelta(minutes=delivery_mins)
        status        = random.choices(
            statuses,
            weights=[5, 5, 10, 10, 65, 5]
        )[0]

        rows.append({
            "order_id":          i,
            "customer_id":       random.choice(customer_ids),
            "restaurant_id":     random.choice(restaurant_ids),
            "order_time":        fmt_dt(order_time),
            "delivery_time":     fmt_dt(delivery_time),
            "status":            status,
            "total_amount":      round(random.uniform(3.99, 89.99), 2),
            "delivery_address":  fake.street_address() + ", " + random.choice(SRI_LANKAN_CITIES),
        })

    write_csv("orders.csv", list(rows[0].keys()), rows)
    print(f"  -> {len(rows):,} orders saved.")
    return [r["order_id"] for r in rows]

# ── 6. Order Items ────────────────────────────────────────────────────────────

def generate_order_items(order_ids: list, menu_items: list):
    """
    Distribute N_ORDER_ITEMS across orders. Each order gets at least 1 item;
    remainder is distributed randomly. This preserves referential integrity
    and ensures the correct total record count.
    """
    print("\n[6/7] Generating Order Items...")

    # Build distribution: every order gets 1, then distribute remaining
    base   = [1] * N_ORDERS
    extra  = N_ORDER_ITEMS - N_ORDERS          # 400,000 extra
    for _ in range(extra):
        base[random.randint(0, N_ORDERS - 1)] += 1

    rows      = []
    item_id   = 1
    menu_len  = len(menu_items)

    for ord_idx, count in enumerate(tqdm(base, unit="order")):
        order_id = order_ids[ord_idx]
        for _ in range(count):
            mi_tuple   = menu_items[random.randint(0, menu_len - 1)]
            mi_id, _, unit_price = mi_tuple
            rows.append({
                "order_item_id": item_id,
                "order_id":      order_id,
                "item_id":       mi_id,
                "quantity":      random.randint(1, 5),
                "unit_price":    unit_price,
            })
            item_id += 1

    write_csv("order_items.csv", list(rows[0].keys()), rows)
    print(f"  -> {len(rows):,} order items saved.")

# ── 7. Deliveries ─────────────────────────────────────────────────────────────

def generate_deliveries(order_ids: list, agent_ids: list):
    """
    Only 'Delivered' and 'Out for Delivery' orders have a delivery record.
    We cap at N_DELIVERIES to hit the target total.
    """
    print("\n[7/7] Generating Deliveries...")
    sampled_orders = random.sample(order_ids, N_DELIVERIES)
    rows = []
    for i, oid in enumerate(tqdm(sampled_orders, unit="rec"), start=1):
        pickup_time  = random_date(datetime(2022, 1, 1), datetime(2024, 12, 31))
        dropoff_time = pickup_time + timedelta(minutes=random.randint(15, 75))
        rows.append({
            "delivery_id":  i,
            "order_id":     oid,
            "agent_id":     random.choice(agent_ids),
            "pickup_time":  fmt_dt(pickup_time),
            "dropoff_time": fmt_dt(dropoff_time),
            "distance_km":  round(random.uniform(0.5, 25.0), 2),
            "delivery_fee": round(random.uniform(1.50, 8.99), 2),
        })
    write_csv("deliveries.csv", list(rows[0].keys()), rows)
    print(f"  -> {len(rows):,} deliveries saved.")

# ── Summary ───────────────────────────────────────────────────────────────────

def print_summary():
    files = [
        "customers.csv", "restaurants.csv", "menu_items.csv",
        "orders.csv", "order_items.csv", "delivery_agents.csv",
        "deliveries.csv",
    ]
    print("\n" + "=" * 55)
    print(f"{'File':<25} {'Records':>12} {'Size (MB)':>12}")
    print("-" * 55)
    total_records = 0
    total_bytes   = 0
    for fname in files:
        path = os.path.join(DATA_DIR, fname)
        with open(path, encoding="utf-8") as f:
            count = sum(1 for _ in f) - 1           # subtract header
        size  = os.path.getsize(path)
        total_records += count
        total_bytes   += size
        print(f"  {fname:<23} {count:>12,} {size/1_048_576:>11.2f}MB")
    print("-" * 55)
    print(f"  {'TOTAL':<23} {total_records:>12,} {total_bytes/1_048_576:>11.2f}MB")
    print("=" * 55)

# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    start = datetime.now()

    customer_ids   = generate_customers()
    restaurant_ids = generate_restaurants()
    menu_items     = generate_menu_items(restaurant_ids)
    agent_ids      = generate_delivery_agents()
    order_ids      = generate_orders(customer_ids, restaurant_ids)
    generate_order_items(order_ids, menu_items)
    generate_deliveries(order_ids, agent_ids)

    elapsed = (datetime.now() - start).total_seconds()
    print(f"\nGeneration complete in {elapsed:.1f}s")
    print_summary()
