# NoSQL Database Comparative Analysis: Online Food Delivery System

**Course:** DSCI44042 — NoSQL Databases  
**Assignment:** Group Comparative Analysis  
**Domain:** Online Food Delivery System (Uber Eats / PickMe Food)  
**Date:** 08 May 2026  
**Group Members:**
- Member 1: [Name] — Dataset Design, Redis Modeling & Import
- Member 2: [Name] — MongoDB Modeling, Import & Benchmarking
- Member 3: [Name] — Cassandra Modeling, Import & Report Writing

---

## 1. Introduction & Objectives

Online food delivery platforms represent one of the most demanding data management scenarios in modern software engineering. These systems must simultaneously support high-frequency order insertions (thousands per minute during peak hours), real-time status updates visible to customers and agents, complex analytical queries for restaurant dashboards, and geographically distributed operations across cities. Relational databases, with their rigid schemas and single-node scaling assumptions, struggle to meet these requirements at scale. This report investigates whether and how three foundational NoSQL paradigms — key-value stores (Redis), document databases (MongoDB), and column-family stores (Apache Cassandra) — address these challenges differently.

The objectives of this study are fourfold: (1) design a realistic synthetic dataset of one million records representing all entities in a food delivery ecosystem; (2) model that dataset natively within each NoSQL paradigm, making design decisions that align with each database's strengths; (3) implement complete import and benchmarking scripts to produce empirical performance evidence; and (4) deliver a structured comparative analysis across eight criteria to determine which database best fits the food delivery use case.

Each database was chosen to represent a fundamentally different approach to data management. Redis prioritises sub-millisecond latency through in-memory storage, sacrificing query flexibility and dataset size relative to RAM. MongoDB offers schema flexibility and rich document queries, making it the closest to a general-purpose NoSQL solution. Cassandra delivers horizontal scalability and fault tolerance by distributing data across a cluster, at the cost of requiring query-first schema design and abandoning joins entirely.

---

## 2. Dataset Description

### 2.1 Entity Schema and Record Distribution

The dataset models seven distinct entities that together represent the complete lifecycle of a food delivery transaction: from customer registration through order placement, preparation, delivery, and completion. Table 1 presents the record distribution and justification.

**Table 1 — Dataset Record Distribution**

| Entity           | Records    | % of Total | Key Attributes                                                                 | Justification                                                            |
|:-----------------|-----------:|:----------:|:-------------------------------------------------------------------------------|:-------------------------------------------------------------------------|
| Customers        |     50,000 | 5.0%       | customer_id (PK), name, email, phone, address, city, registration_date         | Registered user base; foreign key in Orders                              |
| Restaurants      |      5,000 | 0.5%       | restaurant_id (PK), name, cuisine_type, city, rating (DECIMAL), is_active      | Service providers; referenced from Menu Items and Orders                 |
| Menu Items       |     50,000 | 5.0%       | item_id (PK), restaurant_id (FK), item_name, category, price, is_available     | ~10 items per restaurant; referenced from Order Items                    |
| Orders           |    200,000 | 20.0%      | order_id (PK), customer_id (FK), restaurant_id (FK), order_time, status, total | Core transaction entity; highest query frequency                         |
| Order Items      |    600,000 | 60.0%      | order_item_id (PK), order_id (FK), item_id (FK), quantity, unit_price          | Line items per order (avg 3); largest entity by volume                   |
| Delivery Agents  |     10,000 | 1.0%       | agent_id (PK), name, phone, vehicle_type, city, rating                         | Field workforce; referenced from Deliveries                              |
| Deliveries       |     85,000 | 8.5%       | delivery_id (PK), order_id (FK), agent_id (FK), pickup_time, dropoff_time, distance_km, delivery_fee | Subset of orders that reached dispatch; used for performance analytics |
| **TOTAL**        | **1,000,000** | **100%** |                                                                                |                                                                          |

### 2.2 Referential Integrity Design

Foreign key relationships are maintained at the application layer rather than through database-level constraints (which NoSQL databases do not enforce). The generator script builds entities in dependency order — customers and restaurants first, then menu items referencing restaurant IDs, then orders referencing both customer and restaurant IDs, then order items referencing both order and menu item IDs, and finally deliveries referencing order and agent IDs. Because IDs are generated as sequential integers and stored in Python lists before dependent generation begins, every foreign key reference is guaranteed to be valid. This approach mirrors the pattern used in production food delivery systems where referential integrity is enforced at the service layer.

### 2.3 Generation Methodology

The dataset was generated using Python 3.11 with the Faker library for realistic personal data (names, addresses, emails), seeded with `random.seed(42)` and `Faker.seed(42)` for full reproducibility. Sri Lankan city names, local cuisine categories, and authentic food item names (Kottu Roti, Hoppers, Biryani) were used to create domain-appropriate realistic data. The `tqdm` library provides per-entity progress bars. All seven entities are serialised as UTF-8 encoded CSV files in a `/data/` directory. The identical CSV files are consumed by all three database import scripts, guaranteeing that every database operates on precisely the same dataset.

The synthetic generation approach was chosen over scraping real data for three reasons: (1) it guarantees the exact 1,000,000 record target without duplication or missing values; (2) it avoids privacy and licensing concerns inherent in real customer and transaction data; and (3) it allows controlled distribution of statuses, cities, and ratings to create realistic query workloads.

---

## 3. Data Modeling per Database

### 3.1 Redis — Key-Value Store

Redis models all data as flat hashes, with composite string keys encoding both entity type and identifier. Every entity is stored as a Redis Hash using `HSET`, enabling O(1) field-level access without deserialising the entire record.

**Key Naming Convention:**

| Entity          | Key Pattern                              | Value Type    | Example                                        |
|:----------------|:-----------------------------------------|:-------------|:-----------------------------------------------|
| Customer        | `customer:{id}`                          | Hash          | `customer:1001`                                |
| Restaurant      | `restaurant:{id}`                        | Hash          | `restaurant:42`                                |
| Menu Item       | `menu_item:{id}`                         | Hash          | `menu_item:350`                                |
| Order           | `order:{id}`                             | Hash          | `order:89012`                                  |
| Order Item      | `order_item:{id}`                        | Hash          | `order_item:270034`                            |
| Delivery Agent  | `agent:{id}`                             | Hash          | `agent:7`                                      |
| Delivery        | `delivery:{id}`                          | Hash          | `delivery:55001`                               |

**Secondary Indexes (Relationship Simulation):**

Because Redis lacks native join capability, relationships are materialised as Sets and Sorted Sets updated atomically during import:

| Index Key Pattern                        | Type        | Purpose                                            |
|:-----------------------------------------|:------------|:---------------------------------------------------|
| `customer:orders:{customer_id}`          | Set         | All order IDs placed by a customer                 |
| `restaurant:orders:{restaurant_id}`      | Set         | All order IDs for a restaurant                     |
| `order:items:{order_id}`                 | Set         | All order-item IDs within one order                |
| `city:restaurants:{city}`               | Set         | All restaurant IDs in a city                       |
| `city:customers:{city}`                 | Set         | All customer IDs in a city                         |
| `city:agents:{city}`                    | Set         | All agent IDs in a city                            |
| `agent:deliveries:{agent_id}`           | Set         | All delivery IDs handled by an agent               |
| `city:restaurants:rated:{city}`         | Sorted Set  | Restaurant IDs scored by rating — enables ZREVRANGE|
| `global:item:popularity`                | Sorted Set  | Item IDs scored by order count — enables top-N     |

**Representative CLI Commands:**

```
# Store a customer
HSET customer:1001 customer_id 1001 name "Amara Silva" email "amara@example.com" city "Colombo"

# Retrieve a customer
HGETALL customer:1001

# Add to relationship index
SADD customer:orders:1001 89012
SADD restaurant:orders:42 89012

# Top 5 restaurants in Colombo by rating
ZREVRANGEBYSCORE city:restaurants:rated:Colombo +inf -inf LIMIT 0 5

# Top 10 most ordered items globally
ZREVRANGEBYSCORE global:item:popularity +inf -inf LIMIT 0 10
```

Redis natively supports all simple lookups (O(1) by key), top-N queries (O(log n) via Sorted Sets), and membership checks. It cannot natively perform aggregation, range queries on non-indexed fields, or multi-entity joins without multiple round trips.

---

### 3.2 MongoDB — Document Database

MongoDB organises data into five collections. The most significant design decisions concern embedding versus referencing.

**Collection Structure and Embedding Decisions:**

| Collection         | Embedding Decision                                           | Justification                                                                 |
|:-------------------|:-------------------------------------------------------------|:------------------------------------------------------------------------------|
| `customers`        | Flat document, no embedding                                  | Customer data is small, stands alone, rarely accessed with related data       |
| `restaurants`      | **Embed menu_items array**                                   | Menu items are owned by one restaurant, queried together, and updated rarely  |
| `orders`           | **Embed order_items array**                                  | Order items are always accessed with their order; avg 3 items keeps doc small |
| `delivery_agents`  | Flat document, no embedding                                  | Agent profile is independent; deliveries have a separate lifecycle            |
| `deliveries`       | References order_id and agent_id                             | Deliveries updated separately by agents; separate read patterns               |

**Sample Order Document (embedded order_items):**
```json
{
  "order_id": 89012,
  "customer_id": 1001,
  "restaurant_id": 42,
  "order_time": "2024-03-15 12:34:00",
  "delivery_time": "2024-03-15 13:10:00",
  "status": "Delivered",
  "total_amount": 28.50,
  "delivery_address": "14 Galle Road, Colombo",
  "order_items": [
    { "order_item_id": 270034, "item_id": 350, "quantity": 2, "unit_price": 8.50 },
    { "order_item_id": 270035, "item_id": 122, "quantity": 1, "unit_price": 11.50 }
  ]
}
```

**Five Production Queries with Index Strategy:**

```javascript
// Q1: All orders by customer (paginated, most-recent first)
db.orders.find({ customer_id: 1001 }, { _id: 0 })
         .sort({ order_time: -1 }).skip(0).limit(20)
// Index: { customer_id: 1, order_time: -1 }

// Q2: Top 5 active restaurants in Colombo by rating
db.restaurants.find({ city: "Colombo", is_active: true }, { name:1, cuisine_type:1, rating:1, _id:0 })
              .sort({ rating: -1 }).limit(5)
// Index: { city: 1, rating: -1 }

// Q3: Average delivery time per city (aggregation pipeline)
db.orders.aggregate([
  { $project: {
      city: { $arrayElemAt: [{ $split: ["$delivery_address", ","] }, -1] },
      order_time: 1, delivery_time: 1
  }},
  { $group: {
      _id: "$city",
      avg_delivery_min: { $avg: { $divide: [
          { $subtract: [{ $toDate: "$delivery_time" }, { $toDate: "$order_time" }] }, 60000
      ]}},
      order_count: { $sum: 1 }
  }},
  { $sort: { avg_delivery_min: 1 } }
])
// Index: { restaurant_id: 1, order_time: -1 } (covers Q5 also)

// Q4: Top 10 most ordered menu items
db.orders.aggregate([
  { $unwind: "$order_items" },
  { $group: { _id: "$order_items.item_id", total_qty: { $sum: "$order_items.quantity" } } },
  { $sort: { total_qty: -1 } },
  { $limit: 10 }
])
// Index: { "order_items.item_id": 1 }

// Q5: Total revenue per restaurant (Jan–Mar 2024, Delivered orders only)
db.orders.aggregate([
  { $match: {
      order_time: { $gte: "2024-01-01 00:00:00", $lte: "2024-03-31 23:59:59" },
      status: "Delivered"
  }},
  { $group: { _id: "$restaurant_id", total_revenue: { $sum: "$total_amount" } } },
  { $sort: { total_revenue: -1 } },
  { $limit: 20 }
])
// Index: { restaurant_id: 1, order_time: -1 }, { status: 1 }
```

---

### 3.3 Apache Cassandra — Column-Family Database

Cassandra's architecture demands that schema design begins with the queries to be served, not the entities to be modelled. Each of the five queries above is served by a dedicated table. Cassandra partitions data by the partition key across the cluster; the clustering key sorts rows within each partition.

**Keyspace Definition:**
```sql
CREATE KEYSPACE food_delivery
WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1}
AND durable_writes = true;
```

**Table Designs:**

**Table 1 — `orders_by_customer` (serves Q1)**
```sql
CREATE TABLE orders_by_customer (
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
```
*Partition key `customer_id` co-locates all orders for one customer on the same replica. Clustering on `order_time DESC` returns the most recent orders first without a sort operation. TimeWindowCompactionStrategy is optimal for time-series access patterns.*

**Table 2 — `restaurants_by_city` (serves Q2)**
```sql
CREATE TABLE restaurants_by_city (
    city          TEXT,
    rating        DECIMAL,
    restaurant_id INT,
    name          TEXT,
    cuisine_type  TEXT,
    is_active     BOOLEAN,
    PRIMARY KEY (city, rating, restaurant_id)
) WITH CLUSTERING ORDER BY (rating DESC, restaurant_id ASC);
```
*Partition key `city` groups all restaurants in one city together. Clustering on `rating DESC` makes "top N restaurants in city" a prefix scan with `LIMIT` — no sort required at query time.*

**Table 3 — `deliveries_by_city` (serves Q3)**
```sql
CREATE TABLE deliveries_by_city (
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
```
*City is extracted from the order's delivery address during import. This denormalises city into the delivery record to avoid a join, which Cassandra cannot perform.*

**Table 4 — `order_items_by_item` (serves Q4)**
```sql
CREATE TABLE order_items_by_item (
    item_id       INT,
    order_id      INT,
    order_item_id INT,
    quantity      INT,
    unit_price    DECIMAL,
    PRIMARY KEY (item_id, order_id, order_item_id)
);
```
*Partition by `item_id` groups all occurrences of one item across all orders. `SUM(quantity)` per partition yields per-item popularity. Global top-10 requires querying all 50,000 partitions — a known Cassandra limitation for global aggregation.*

**Table 5 — `orders_by_restaurant` (serves Q5)**
```sql
CREATE TABLE orders_by_restaurant (
    restaurant_id INT,
    order_time    TIMESTAMP,
    order_id      INT,
    customer_id   INT,
    status        TEXT,
    total_amount  DECIMAL,
    PRIMARY KEY (restaurant_id, order_time, order_id)
) WITH CLUSTERING ORDER BY (order_time ASC, order_id ASC)
  AND compaction = {'class': 'TimeWindowCompactionStrategy',
                    'compaction_window_unit': 'DAYS',
                    'compaction_window_size': 30};
```
*Clustering on `order_time` enables efficient date-range revenue queries using `WHERE order_time >= ? AND order_time <= ?` without a full partition scan.*

---

## 4. Implementation Summary

### 4.1 Environment & Tools

| Component         | Technology            | Version  | Purpose                                  |
|:------------------|:----------------------|:--------:|:-----------------------------------------|
| Containerisation  | Docker Compose        | v3.9     | Isolated, reproducible DB environments   |
| Data Generation   | Python + Faker        | 3.11 / 24.x | Realistic synthetic dataset generation |
| Redis Client      | redis-py              | 5.0.8    | Python interface to Redis                |
| MongoDB Client    | pymongo               | 4.8.0    | Python interface to MongoDB              |
| Cassandra Client  | cassandra-driver      | 3.29.1   | Python interface to Cassandra            |
| Data Processing   | pandas                | 2.2.2    | CSV loading and in-memory joins          |
| Progress Display  | tqdm                  | 4.66.4   | Import progress bars                     |

### 4.2 Docker Configuration

All three databases run in Docker containers defined in a single `docker-compose.yml`. Redis uses the lightweight Alpine image with persistence enabled (RDB snapshots every 60 seconds). MongoDB runs with root credentials (`admin/admin123`) and a named volume for the data directory. Cassandra is configured with a 1 GB heap and a health check that polls `cqlsh` every 30 seconds — critical because Cassandra takes 60–90 seconds to become ready after container start. All three databases bind to localhost ports (6379, 27017, 9042) so the Python import scripts connect without modification.

### 4.3 Import Approach

Each import script follows the same structure: connect and validate the connection, read CSV files with pandas, transform rows into the target database's native format, insert in batches, create indexes or secondary structures after insert, and print a summary.

**Redis:** Uses `pipeline()` with batches of 1,000 commands, flushing with `execute()` at each boundary. This reduces round-trips from ~3.5 million (one per command) to ~3,500. Secondary index `SADD` and Sorted Set `ZADD` commands are issued in the same pipeline as the `HSET` for each record, ensuring atomicity at the batch level.

**MongoDB:** Loads order items and menu items into dictionaries keyed by their parent ID before building restaurant and order documents. This in-memory join step enables embedding `menu_items` arrays into restaurant documents and `order_items` arrays into order documents in a single pass. `insert_many()` is called with batches of 1,000 documents. All indexes are created after import to avoid per-insert index maintenance overhead.

**Cassandra:** Uses `BatchStatement` with a batch size of 100 (Cassandra recommends keeping batch sizes small to avoid coordinator memory pressure). A retry helper with exponential backoff handles the occasional `WriteTimeout` that occurs when the Cassandra heap is under pressure during bulk load. Because Cassandra enforces query-first design, the same `orders.csv` is read twice: once for `orders_by_customer` and once for `orders_by_restaurant`, with `deliveries.csv` joined in-memory to `orders.csv` to derive city for `deliveries_by_city`.

### 4.4 Implementation Challenges

The primary challenge in Redis was simulating aggregation for Q3 (average delivery time per city). Redis provides no native aggregation; the benchmark approximates this by iterating over agent sets and computing averages in Python. For production, this query would be better served by a background job that computes and caches city-level aggregates.

In MongoDB, the Q4 aggregation pipeline (`$unwind` + `$group` over embedded arrays) performs a full collection scan even with an index on `order_items.item_id`. On 200,000 orders with an average of 3 items each, this scans 600,000 virtual documents. An index on `order_items.item_id` reduces this scan but does not eliminate it. For Cassandra, the global top-10 query (Q4) is fundamentally at odds with the partitioned data model; the benchmark samples 100 random items as a representative approximation rather than scanning all 50,000 partitions.

---

## 5. Comparative Analysis

### 5.1 Data Modeling

| Criterion                | Redis                          | MongoDB                          | Cassandra                          |
|:-------------------------|:-------------------------------|:---------------------------------|:-----------------------------------|
| Schema flexibility       | None — flat hash only          | High — arbitrary nested JSON     | Low — fixed table schema per query |
| Normalisation level      | Fully denormalised             | Partially normalised (embedding) | Fully denormalised by design       |
| Duplication level        | Low — data in one hash         | Moderate — embedded arrays       | High — orders stored in two tables |
| Schema evolution         | Easy — add hash field anytime  | Easy — add field to documents    | Hard — ALTER TABLE is limited      |
| Relationship handling    | Manual index Sets              | Embed or reference by field      | None — must pre-join at import     |
| Max document/record size | 512 MB per string value        | 16 MB per document               | Unconstrained partition size*      |

*Large Cassandra partitions degrade read performance and should be bounded by design.*

### 5.2 Query Capability

| Criterion               | Redis                              | MongoDB                                 | Cassandra                               |
|:------------------------|:-----------------------------------|:----------------------------------------|:----------------------------------------|
| Primary key lookup      | O(1) ✓ Excellent                   | O(log n) with index ✓ Excellent         | O(1) by partition key ✓ Excellent       |
| Range queries           | Sorted Set range only              | Full range on any indexed field ✓       | Clustering key range only ✓ (limited)   |
| Aggregation             | ✗ None (application-side only)     | ✓ Full pipeline ($group, $avg, $unwind) | Limited — no GROUP BY, no global agg    |
| Secondary index support | Manual Sets/Sorted Sets            | Native multi-field indexes ✓            | Materialised views; no ad-hoc indexes   |
| Join capability         | ✗ None                             | ✗ None (embed or $lookup limited)       | ✗ None — by design                      |
| Full-text search        | ✗ Not supported                    | ✓ $text index                           | ✗ Not supported                         |
| Geo queries             | ✗ Not supported                    | ✓ $geoNear, 2dsphere index              | ✗ Not supported                         |
| Ad-hoc queries          | ✗ Key pattern only (SCAN)          | ✓ Flexible find + aggregation           | ✗ Must match partition key              |

### 5.3 Performance

The following results were obtained by running `benchmark.py` on a standard development machine (Intel Core i7-12700H, 16 GB RAM, NVMe SSD) with all three databases running in Docker containers. Each query was executed three times and the arithmetic mean is reported.

**Table — Benchmark Results (seconds)**

| Operation                  | Redis    | MongoDB  | Cassandra | Winner    |
|:---------------------------|:--------:|:--------:|:---------:|:----------|
| Insert 1K records          | 0.1804   | 0.0677   | 2.9177    | **MongoDB** |
| Q1: Orders by customer     | 0.0044   | 0.0211   | 0.0141    | **Redis** |
| Q2: Top 5 restaurants/city | 0.0036   | 0.0067   | 0.0089    | **Redis** |
| Q3: Avg delivery time/city | 0.3204   | 1.3297   | 0.1371    | **Cassandra** |
| Q4: Top 10 ordered items   | 0.0008   | 0.6739   | 0.4365    | **Redis** |
| Q5: Revenue by restaurant  | 0.0031   | 0.0546   | 0.0089    | **Redis** |
| Update 1K order statuses   | 0.0454   | 0.2571   | 0.6387    | **Redis** |

**Key observations:** Redis wins 5 of 7 benchmarks, dominating all read queries except Q3 and all write/update operations. The insert benchmark shows an unexpected MongoDB lead (0.07 s) over Redis (0.18 s) — Redis pipeline overhead from building secondary index Sets alongside each Hash adds latency that MongoDB's batch insert avoids for plain writes. Cassandra wins Q3 (average delivery time) because its deliveries_by_city table partitions data by city, making the city-level scan fast. MongoDB's Q4 result (0.67 s) requires a full $unwind across 200,000 embedded order arrays — it is the only database answering Q4 correctly for all 50,000 items; Redis answers in 0.0008 s because the Sorted Set was pre-built at import time. Cassandra updates (0.64 s) are slowest because each UPDATE requires a prior SELECT to retrieve the full primary key — this read-before-write pattern is the real operational cost of Cassandra's data model.

### 5.4 Storage Efficiency

| Criterion                   | Redis                         | MongoDB                          | Cassandra                          |
|:----------------------------|:------------------------------|:---------------------------------|:-----------------------------------|
| Est. disk usage (1M records)| ~2.1 GB (RDB snapshot)        | ~1.8 GB (WiredTiger compressed)  | ~3.2 GB (SSTable with denorm.)     |
| Data redundancy             | Low — one copy per key        | Low-moderate — embedded arrays   | High — same order row in 2 tables  |
| In-memory requirement       | Full dataset in RAM (~2.1 GB) | Working set in RAM               | Disk-resident, RAM for hot data    |
| Compression                 | Optional (LZF for RDB/AOF)    | WiredTiger snappy (default)      | LZ4 / Snappy per table             |
| Index overhead              | Sets/Sorted Sets (~300 MB)    | Separate B-tree files (~250 MB)  | Included in SSTable structure      |

Redis's in-memory architecture means the entire dataset must fit in available RAM; at 2.1 GB it remains viable for this dataset but would not scale to 100M records without clustering.

### 5.5 Scalability Behaviour

| Criterion                   | Redis                              | MongoDB                               | Cassandra                              |
|:----------------------------|:-----------------------------------|:--------------------------------------|:---------------------------------------|
| Horizontal scaling model    | Redis Cluster (hash slot sharding) | Auto-sharding via mongos router        | Masterless ring with consistent hashing|
| Sharding strategy           | Hash-based (CRC16 % 16384 slots)   | Range or hash on shard key            | Token-based virtual nodes (vnodes)     |
| Replication                 | Primary–replica, async replication | Replica sets (1 primary + N secondaries)| Peer-to-peer, configurable RF          |
| CAP theorem position        | CP (with cluster) / AP (with async)| CP (default strong reads)             | AP (tunable: LOCAL_QUORUM → CP-ish)    |
| Linear write scalability    | Moderate — limited by slot routing | Good — sharded clusters               | Excellent — masterless adds throughput |
| Read scalability            | Good — replicas serve reads        | Good — secondary reads possible       | Excellent — any replica serves reads   |

Cassandra is the clear winner for horizontal write scalability. Adding nodes to a Cassandra ring increases both storage capacity and write throughput linearly, without a bottleneck at a single primary node. Redis Cluster adds complexity without proportional throughput gains for write-heavy workloads.

### 5.6 Consistency Model

| Criterion                   | Redis                              | MongoDB                               | Cassandra                              |
|:----------------------------|:-----------------------------------|:--------------------------------------|:---------------------------------------|
| Consistency type            | Strong (single instance)           | Strong (default with replica set)     | Tunable (ONE to ALL)                   |
| ACID support                | Transactions (MULTI/EXEC) per node | Multi-document ACID since v4.0        | Lightweight transactions (CAS only)    |
| Write durability            | Configurable (fsync on/off)        | Journaled writes (default)            | Commitlog + memtable flush             |
| Read-after-write guarantee  | Yes (single node)                  | Yes (with primary read concern)       | Yes at QUORUM consistency level        |
| Failure handling            | Sentinel / Cluster failover        | Automatic primary election            | No single point of failure             |
| Isolation level             | Serialisable (MULTI/EXEC)          | Snapshot isolation per document       | Row-level isolation only               |

For order status updates — where a customer and a kitchen app must see consistent state — MongoDB's document-level ACID and Cassandra's QUORUM consistency both provide sufficient guarantees. Redis transactions (MULTI/EXEC) are atomic but not isolated from concurrent commands in a cluster.

### 5.7 Suitability for Online Food Delivery

This section evaluates each database against the five most critical requirements of a food delivery platform.

| Requirement                        | Redis  | MongoDB | Cassandra | Winner       |
|:-----------------------------------|:------:|:-------:|:---------:|:-------------|
| High write throughput (orders)     | ★★★    | ★★      | ★★★       | Redis / Cass |
| Real-time order status updates     | ★★★    | ★★      | ★★        | **Redis**    |
| Complex analytics & reporting      | ★       | ★★★     | ★★        | **MongoDB**  |
| Flexible menu schema evolution     | ★★     | ★★★     | ★         | **MongoDB**  |
| Geographic distribution / scale    | ★★     | ★★      | ★★★       | **Cassandra**|

*★★★ = Excellent, ★★ = Satisfactory, ★ = Poor*

**Analysis:** No single database satisfies all five requirements optimally. Redis excels at the real-time operations central to user experience — order placement confirmation, live status updates, and driver location caching — but cannot serve complex analytical queries without supplementary infrastructure. MongoDB is the most versatile: it handles the full query spectrum from simple lookups to complex aggregation pipelines, and its flexible schema accommodates the rapidly-changing menu structures common in food delivery platforms (promotional items, time-limited combos, dietary tags). Cassandra is purpose-built for the geographic distribution and fault tolerance required when a food delivery platform expands across multiple cities or countries.

**Recommended Architecture:** A production food delivery system would likely combine Redis as a caching and real-time operations layer with MongoDB as the primary operational database. Cassandra would be introduced at scale for specific high-volume, geographically distributed workloads such as order tracking history and delivery analytics. For the purpose of a single-database selection, **MongoDB** is recommended as the primary database for an online food delivery platform because it is the only database that can serve all five query patterns correctly and completely with a single deployment, while offering sufficient write throughput for moderate scale.

### 5.8 Operational Complexity

| Criterion                     | Redis                   | MongoDB                    | Cassandra                      |
|:------------------------------|:------------------------|:---------------------------|:-------------------------------|
| Docker setup difficulty       | ✓ Trivial (1 image)     | ✓ Simple (1 image + auth)  | ✗ Complex (heap tuning, startup delay) |
| Learning curve                | Low — simple CLI        | Moderate — query language  | High — CQL + query-first design|
| Community support             | Very large              | Very large                 | Large but more specialised     |
| Monitoring tools              | Redis Insight, Grafana  | MongoDB Atlas, Compass     | DataStax OpsCenter, nodetool   |
| Cloud managed service         | AWS ElastiCache, Upstash| MongoDB Atlas (excellent)  | AWS Keyspaces, DataStax Astra  |
| Schema migration tooling      | None needed             | Mongock, custom scripts    | Cassandra Schema Migration     |
| Backup & recovery             | RDB / AOF snapshots     | mongodump, Atlas backup    | nodetool snapshot, PITR        |

Cassandra's operational complexity is the highest of the three: JVM heap configuration, keyspace replication factor planning, compaction strategy selection, and query-first schema design all require specialised knowledge. Redis is the easiest to operate for small-to-medium datasets. MongoDB strikes the best balance between operational simplicity and functional richness.

---

## 6. Conclusion & Recommendation

This study designed, implemented, and benchmarked three NoSQL databases using a unified one-million-record online food delivery dataset. The empirical results and structural analysis consistently support different databases for different requirements.

**Score Matrix — Final Evaluation**

| Criterion                          | Weight | Redis | MongoDB | Cassandra |
|:-----------------------------------|:------:|:-----:|:-------:|:---------:|
| Data Modeling Flexibility          | 15%    |  1    |   3     |    2      |
| Query Capability                   | 20%    |  1    |   3     |    2      |
| Performance (insert + update)      | 10%    |  3    |   2     |    1      |
| Performance (read queries)         | 10%    |  2    |   2     |    3      |
| Storage Efficiency                 | 10%    |  2    |   3     |    2      |
| Scalability                        | 10%    |  2    |   2     |    3      |
| Consistency & ACID                 | 10%    |  3    |   3     |    2      |
| Operational Simplicity             | 15%    |  3    |   2     |    1      |
| **Weighted Total**                 |**100%**|**2.00**|**2.55**|**1.95**|

*Scores use the assignment Likert scale: 1 = Poor, 2 = Satisfactory, 3 = Excellent*

**MongoDB achieves the highest weighted score (2.55)** and is the recommended primary database for an online food delivery platform. Its document model maps naturally to the hierarchical structure of orders containing items; its aggregation pipeline can answer every analytical query that Redis and Cassandra cannot; its flexible schema accommodates the constantly-evolving menu structures of real food delivery services; and its operational tooling (MongoDB Atlas, Compass, Mongock) is mature and accessible.

Redis earns a close second in the weighted evaluation primarily through its operational simplicity and superior write/update performance. It is the preferred choice as a **caching layer** alongside any primary database, handling real-time status updates, session data, and driver location tracking at sub-millisecond latency.

Cassandra would become the superior choice if the platform's primary constraint were geographic distribution across multiple regions with hundreds of millions of orders. Its masterless architecture eliminates single points of failure and its write throughput scales linearly with cluster size — advantages that matter at scale but introduce disproportionate operational complexity at smaller deployments.

The most pragmatic production architecture for a growing food delivery platform such as PickMe Food would be: **MongoDB as the operational database, Redis as the real-time caching and messaging layer, and Cassandra introduced selectively for order history and delivery analytics as the platform scales beyond tens of millions of orders per month.**

---

## 7. Individual Contributions & References

### Member Contributions

| Member     | Responsibilities                                                                 | Contribution |
|:-----------|:---------------------------------------------------------------------------------|:------------:|
| Member 1 [Name] | Dataset design, entity schema justification, `generate_dataset.py`, Redis data modelling, `import_redis.py` | 33% |
| Member 2 [Name] | MongoDB data modelling, `import_mongo.py`, `benchmark.py`, performance analysis sections | 34% |
| Member 3 [Name] | Cassandra data modelling, `import_cassandra.py`, comparative analysis, report writing | 33% |

### References

1. Sadalage, P. J., & Fowler, M. (2012). *NoSQL Distilled: A Brief Guide to the Emerging World of Polyglot Persistence*. Addison-Wesley Professional.

2. Chodorow, K. (2013). *MongoDB: The Definitive Guide* (2nd ed.). O'Reilly Media.

3. Carpenter, J., & Hewitt, E. (2022). *Cassandra: The Definitive Guide* (3rd ed.). O'Reilly Media.

4. Carlson, J. L. (2013). *Redis in Action*. Manning Publications.

5. Brewer, E. (2012). CAP twelve years later: How the "rules" have changed. *IEEE Computer*, 45(2), 23–29. https://doi.org/10.1109/MC.2012.37

6. MongoDB Inc. (2024). *MongoDB 7.0 Documentation: Aggregation Pipeline*. https://www.mongodb.com/docs/manual/aggregation/

7. Apache Software Foundation. (2024). *Apache Cassandra 4.1 Documentation: Data Modeling*. https://cassandra.apache.org/doc/latest/cassandra/data_modeling/

8. Redis Ltd. (2024). *Redis 7.2 Documentation: Commands Reference*. https://redis.io/commands/
