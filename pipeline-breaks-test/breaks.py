"""The 20 breaks and the 4 days when nothing is wrong. Fixed before the first question."""
import copy
import random

import shop


def _swap(code, old, new):
    assert code.count(old) == 1, old
    return code.replace(old, new)


def _today(files):
    return files["orders"][shop.TODAY]


# Each function changes the files or the code.
def column_renamed(files, code):
    files["orders"][shop.TODAY] = [{("order_amount" if k == "amount" else k): v for k, v in r.items()} for r in _today(files)]

def date_format(files, code):
    for r in _today(files):
        y, m, d = r["order_time"][:10].split("-")
        r["order_time"] = f"{d}/{m}/{y} {r['order_time'][11:]}"

def text_in_amount(files, code):
    for r in [r for r in _today(files) if r["status"] == "cancelled"][:2]:
        r["amount"] = "N/A"

def semicolons(files, code):
    files["sep"] = ";"

def merge_key(files, code):
    code["report"] = _swap(code["report"], "ON t.order_day = s.order_day AND t.region = s.region", "ON t.order_day = s.order_day")

def extra_column(files, code):
    code["ingest"] = _swap(code["ingest"], '    .withColumn("load_day", F.lit(DAY))\n',
                           '    .withColumn("load_day", F.lit(DAY))\n    .withColumn("loaded_at", F.current_timestamp())\n')

def missing_import(files, code):
    code["clean"] = _swap(code["clean"], "from pyspark.sql.window import Window\n", "")

def folder_moved(files, code):
    files["folder"] = "orders_v2"

def divide_by_zero(files, code):
    code["report"] = _swap(code["report"], "THEN amount_cad END)\n                 / nullif(count_if(status = 'completed'), 0), 2)", "THEN amount_cad ELSE 0 END)\n                 / count_if(status = 'completed'), 2)")
    guest = [r for r in _today(files) if r["customer_id"] == ""]
    for r in guest:
        r["status"] = "cancelled"

def total_line(files, code):
    _today(files).append({"order_id": "", "customer_id": "", "order_time": "", "amount": "9999.99", "currency": "", "status": "TOTAL"})

def sent_twice(files, code):
    code["clean"] = _swap(code["clean"], '    .withColumn("copy", F.row_number().over(latest))\n    .where("copy = 1")\n', "")
    code["clean"] = _swap(code["clean"], 'latest = Window.partitionBy("order_id").orderBy(F.col("load_day").desc())\n', "")
    _today(files).extend(copy.deepcopy(files["orders"][shop.DAYS[-2]]))

def guests_dropped(files, code):
    code["clean"] = _swap(code["clean"], 'orders.join(customers, "customer_id", "left")', 'orders.join(customers, "customer_id")')

def customer_twice(files, code):
    files["customers"].extend(copy.deepcopy(files["customers"][10:22]))

def wrong_time_zone(files, code):
    code["clean"] = _swap(code["clean"], 'F.to_date(F.from_utc_timestamp("order_time", "America/Toronto"))', 'F.to_date("order_time")')

def cents(files, code):
    for r in _today(files):
        r["amount"] = str(round(float(r["amount"]) * 100))

def rate_missing(files, code):
    fill = code["clean"][code["clean"].index("every_day = "):code["clean"].index("clean = (")]
    code["clean"] = _swap(code["clean"], fill, "")
    files["rates"] = [r for r in files["rates"] if not (r["day"] == shop.TODAY and r["currency"] == "USD")]

def capital_letter(files, code):
    for r in _today(files):
        r["status"] = r["status"].capitalize()

def refunds_positive(files, code):
    for r in _today(files):
        r["amount"] = r["amount"].lstrip("-")

def old_date(files, code):
    code["ingest"] = _swap(code["ingest"], 'DAY = "2026-12-07"', 'DAY = "2026-12-06"')

def cents_cut(files, code):
    code["clean"] = _swap(code["clean"], '.cast("decimal(12,2)")', '.cast("decimal(12)")')

# Nothing is wrong with these. They check for false alarms.
def nothing(files, code):
    pass

def quiet_day(files, code):
    files["orders"][shop.TODAY] = _today(files)[::2]

def big_order(files, code):
    row = next(r for r in _today(files) if r["status"] == "completed" and r["customer_id"])
    row["amount"] = "9840.00"

def tidy_up(files, code):
    code["clean"] = code["clean"].replace("latest", "newest_first").replace('"copy"', '"copy_number"').replace("copy = 1", "copy_number = 1")
    for r in _today(files):
        r["channel"] = "web"


# One practice shop to try the setup and the message on. It isn't scored.
def practice(files, code):
    code["report"] = _swap(code["report"], "{SCHEMA}.orders_clean", "{SCHEMA}.orders_cleaned")


# name: (function, does the job stop?, the cause in one line)
CASES = {
    "column_renamed": (column_renamed, True, "Today's file calls the amount column order_amount."),
    "date_format": (date_format, True, "Today's file writes dates as day/month/year."),
    "text_in_amount": (text_in_amount, True, "Two amounts in today's file say N/A."),
    "semicolons": (semicolons, True, "Today's file separates columns with semicolons."),
    "merge_key": (merge_key, True, "The final merge matches on day only and forgot the region."),
    "extra_column": (extra_column, True, "Ingest now adds a column, loaded_at, that the table doesn't have."),
    "missing_import": (missing_import, True, "The clean step uses Window without importing it."),
    "folder_moved": (folder_moved, True, "Today's file arrived in the folder orders_v2."),
    "divide_by_zero": (divide_by_zero, True, "Guests had no completed orders today, so the average divides by zero."),
    "total_line": (total_line, True, "Today's file ends with a total line that has no order number."),
    "sent_twice": (sent_twice, False, "Yesterday's orders were sent again and the step that keeps one copy is gone."),
    "guests_dropped": (guests_dropped, False, "The customer join drops guest orders."),
    "customer_twice": (customer_twice, False, "Twelve customers are listed twice, so their orders count twice."),
    "wrong_time_zone": (wrong_time_zone, False, "Days are cut at midnight UTC, not midnight in Toronto."),
    "cents": (cents, False, "Today's amounts are in cents, not dollars."),
    "rate_missing": (rate_missing, False, "Today's US dollar rate is missing and the step that falls back to yesterday's rate is gone."),
    "capital_letter": (capital_letter, False, "Today's file writes statuses with a capital letter."),
    "refunds_positive": (refunds_positive, False, "Today's refunds arrive as positive numbers and get added."),
    "old_date": (old_date, False, "The load date is stuck on yesterday, so today never loads."),
    "cents_cut": (cents_cut, False, "Amounts are rounded to whole dollars."),
    "nothing": (nothing, False, None),
    "quiet_day": (quiet_day, False, None),
    "big_order": (big_order, False, None),
    "tidy_up": (tidy_up, False, None),
}

# Shuffled once, so a shop's number says nothing about what is wrong with it.
_order = list(CASES)
random.Random(2026).shuffle(_order)
SHOPS = {f"shop_{n:02d}": name for n, name in enumerate(_order, 1)}

# These change what the right answer is, not only how the data looks.
CHANGES_THE_TRUTH = {"divide_by_zero", "quiet_day", "big_order", "rate_missing"}


def build(shop_name, case):
    """Everything one shop needs: files, code and the right answer."""
    number = int(shop_name[-2:])
    clean = shop.make_data(700 + number)
    files = copy.deepcopy(clean)
    code = dict(shop.STEPS)
    healthy = {s: c.replace("{schema}", shop_name) for s, c in code.items()}
    (practice if case == "practice" else CASES[case][0])(files, code)
    truth = shop.right_answer(files if case in CHANGES_THE_TRUTH else clean)
    folder = files.get("folder", "orders")
    csvs = {}
    for day, rows in files["orders"].items():
        today = day == shop.TODAY
        csvs[f"{folder if today else 'orders'}/orders_{day}.csv"] = shop.to_csv(rows, files.get("sep", ",") if today else ",")
    csvs["customers.csv"] = shop.to_csv(files["customers"])
    csvs["rates.csv"] = shop.to_csv(files["rates"])
    before = {"customers.csv": shop.to_csv(clean["customers"]),
              "rates.csv": shop.to_csv([r for r in clean["rates"] if r["day"] != shop.TODAY])}
    return {"shop": shop_name, "case": case, "files": csvs, "files_before_today": before,
            "code": {s: c.replace("{schema}", shop_name) for s, c in code.items()},
            "healthy_code": healthy, "truth": truth}
