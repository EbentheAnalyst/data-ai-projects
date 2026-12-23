"""A small made-up shop: its files, its three-step pipeline and the right answer."""
import csv
import io
import random
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

DAYS = [f"2026-12-0{d}" for d in range(1, 8)]
TODAY = DAYS[-1]
REGIONS = ["East", "West", "North"]
UTC_OFFSET = timedelta(hours=5)  # Toronto in December

RUNBOOK = """\
The job daily_sales runs every morning and has three steps: ingest, clean, report.
Source files arrive in the volume: orders/orders_<day>.csv, customers.csv and rates.csv.
Table daily_sales holds one row per day and region: orders, revenue_cad, average_order_cad.
- A day is a calendar day in Toronto. order_time in the files is in UTC.
- An order can be sent more than once. Each order_id counts once.
- Orders without a customer are guest orders. They count under the region "Unknown".
- orders counts completed orders. Cancelled orders count for nothing.
- revenue_cad is completed orders minus refunds, in Canadian dollars and cents.
- average_order_cad is the average completed order. It is empty when there are none.
- If a day has no exchange rate, use the latest earlier rate for that currency.
"""

INGEST = '''\
from pyspark.sql import functions as F

SCHEMA = "workspace.{schema}"
FILES = "/Volumes/workspace/{schema}/files"
DAY = "2026-12-07"

orders = (
    spark.read.option("header", True).csv(f"{FILES}/orders/orders_{DAY}.csv")
    .select("order_id", "customer_id", "order_time", "amount", "currency", "status")
    .withColumn("load_day", F.lit(DAY))
)
spark.sql(f"DELETE FROM {SCHEMA}.orders_raw WHERE load_day = '{DAY}'")
orders.write.mode("append").saveAsTable(f"{SCHEMA}.orders_raw")

for name in ("customers", "rates"):
    table = spark.read.option("header", True).csv(f"{FILES}/{name}.csv")
    table.write.mode("overwrite").option("overwriteSchema", True).saveAsTable(f"{SCHEMA}.{name}_raw")
'''

CLEAN = '''\
from pyspark.sql import functions as F
from pyspark.sql.window import Window

SCHEMA = "workspace.{schema}"

latest = Window.partitionBy("order_id").orderBy(F.col("load_day").desc())
orders = (
    spark.table(f"{SCHEMA}.orders_raw")
    .withColumn("copy", F.row_number().over(latest))
    .where("copy = 1")
    .withColumn("order_time", F.col("order_time").cast("timestamp"))
    .withColumn("order_day", F.to_date(F.from_utc_timestamp("order_time", "America/Toronto")))
    .withColumn("amount", F.col("amount").cast("decimal(12,2)"))
)
customers = spark.table(f"{SCHEMA}.customers_raw").select("customer_id", "region")
rates = spark.table(f"{SCHEMA}.rates_raw").select(
    F.to_date("day").alias("order_day"), "currency", F.col("rate_to_cad").cast("double").alias("rate_to_cad")
)
every_day = orders.select("order_day").distinct().crossJoin(rates.select("currency").distinct())
earlier = Window.partitionBy("currency").orderBy("order_day")
rates = every_day.join(rates, ["order_day", "currency"], "left").withColumn(
    "rate_to_cad", F.last("rate_to_cad", ignorenulls=True).over(earlier)
)
clean = (
    orders.join(customers, "customer_id", "left")
    .join(rates, ["order_day", "currency"], "left")
    .withColumn("region", F.coalesce("region", F.lit("Unknown")))
    .withColumn("amount_cad", F.col("amount") * F.col("rate_to_cad"))
    .select("order_id", "order_day", "region", "status", "amount", "currency", "rate_to_cad", "amount_cad")
)
clean.write.mode("overwrite").option("overwriteSchema", True).saveAsTable(f"{SCHEMA}.orders_clean")
'''

REPORT = '''\
SCHEMA = "workspace.{schema}"

spark.sql(f"""
    CREATE OR REPLACE TEMP VIEW new_sales AS
    SELECT order_day, region,
           count_if(status = 'completed') AS orders,
           round(coalesce(sum(CASE WHEN status IN ('completed', 'refunded') THEN amount_cad END), 0), 2) AS revenue_cad,
           round(sum(CASE WHEN status = 'completed' THEN amount_cad END)
                 / nullif(count_if(status = 'completed'), 0), 2) AS average_order_cad
    FROM {SCHEMA}.orders_clean
    GROUP BY order_day, region
""")
spark.sql(f"""
    MERGE INTO {SCHEMA}.daily_sales AS t
    USING new_sales AS s
    ON t.order_day = s.order_day AND t.region = s.region
    WHEN MATCHED THEN UPDATE SET *
    WHEN NOT MATCHED THEN INSERT *
""")
'''

STEPS = {"ingest": INGEST, "clean": CLEAN, "report": REPORT}


def make_data(seed):
    """Orders by day, customers and rates. Each shop gets its own numbers."""
    rng = random.Random(seed)
    customers = [{"customer_id": f"C{n:03d}", "region": rng.choice(REGIONS)} for n in range(1, 61)]
    rates = []
    for day in DAYS:
        rates.append({"day": day, "currency": "CAD", "rate_to_cad": "1.0"})
        rates.append({"day": day, "currency": "USD", "rate_to_cad": f"{rng.uniform(1.36, 1.42):.4f}"})
    orders, number = {}, 1000 * (1 + rng.randrange(50))
    for day in DAYS:
        rows = []
        for _ in range(rng.randint(76, 88)):
            number += 1
            local = datetime.fromisoformat(day) + timedelta(minutes=rng.randint(6 * 60, 23 * 60 + 50))
            status = rng.choices(["completed", "refunded", "cancelled"], [86, 7, 7])[0]
            amount = round(rng.uniform(12, 240), 2)
            rows.append({
                "order_id": str(number),
                "customer_id": "" if rng.random() < 0.12 else rng.choice(customers)["customer_id"],
                "order_time": (local + UTC_OFFSET).strftime("%Y-%m-%d %H:%M:%S"),
                "amount": f"{-amount if status == 'refunded' else amount:.2f}",
                "currency": rng.choices(["CAD", "USD"], [70, 30])[0],
                "status": status,
            })
        orders[day] = rows
    return {"orders": orders, "customers": customers, "rates": rates}


def right_answer(data):
    """The correct daily_sales, worked out without Spark from the undamaged data."""
    region = {c["customer_id"]: c["region"] for c in data["customers"]}
    rate = {(r["day"], r["currency"]): float(r["rate_to_cad"]) for r in data["rates"]}
    for day, before in zip(DAYS[1:], DAYS):
        rate.setdefault((day, "USD"), rate[before, "USD"])
    totals = defaultdict(lambda: [0, 0.0, 0.0])
    for rows in data["orders"].values():
        for row in rows:
            day = (datetime.fromisoformat(row["order_time"]) - UTC_OFFSET).date().isoformat()
            total = totals[day, region.get(row["customer_id"], "Unknown")]
            if row["status"] == "cancelled" or row["amount"] == "":
                continue
            cad = float(row["amount"]) * rate[day, row["currency"]]
            total[1] += cad
            if row["status"] == "completed":
                total[0] += 1
                total[2] += cad
    cents = lambda x: float(Decimal(str(x)).quantize(Decimal("0.01"), ROUND_HALF_UP))
    return {f"{day} {where}": [n, cents(revenue), cents(completed / n) if n else None]
            for (day, where), (n, revenue, completed) in sorted(totals.items())}


def to_csv(rows, sep=","):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), delimiter=sep, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def same(got, want):
    """True when every day and region matches: orders exactly, money within two cents."""
    if set(got) != set(want):
        return False
    for key, (orders, revenue, average) in want.items():
        g_orders, g_revenue, g_average = got[key]
        if g_orders != orders or g_revenue is None or abs(g_revenue - revenue) > 0.02:
            return False
        if orders and (g_average is None or abs(g_average - average) > 0.02):
            return False
    return True
