"""Builds sales_lines.parquet, the table used in the test, and checks it against the published answer key.

python make_table.py onlineretail2.rda path/to/company-numbers-test"""
import json
import sys
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pyreadr

src, earlier = sys.argv[1], Path(sys.argv[2])
sys.path.insert(0, str(earlier))
from numbers_test import correct_answers, label  # noqa: E402

both = next(iter(pyreadr.read_r(src).values())).rename(columns={"CustomerID": "Customer ID"})
# The file holds the two yearly exports one after the other. The second starts where the dates jump back.
start = int((both.InvoiceDate.diff() < pd.Timedelta(days=-1)).to_numpy().argmax())
d = label(both.iloc[:start], both.iloc[start:])

key = correct_answers(d)
published = json.loads((earlier / "results/results.json").read_text())["key"]
for q, value in key.items():
    assert abs(value / published[str(q)] - 1) < 1e-9, (q, value, published[str(q)])

names = d[d.kind == "product sale"].groupby("code").Description.agg(lambda s: s.str.strip().mode()[0])
table = pa.table({
    "invoice": pa.array(d.Invoice.astype(object), pa.string(), from_pandas=True),
    "invoice_time": pa.array(d.InvoiceDate.dt.tz_localize("UTC"), pa.timestamp("us", tz="UTC")),
    "line_type": pa.array(d.kind.astype(object), pa.string(), from_pandas=True),
    "product_code": pa.array(d.code.astype(object), pa.string(), from_pandas=True),
    "product_name": pa.array(d.code.map(names).fillna(d.Description).astype(object), pa.string(), from_pandas=True),
    "quantity": pa.array(d.Quantity.astype("int64"), pa.int64()),
    "unit_price": pa.array(d.Price, pa.float64()),
    "amount": pa.array(d.amount.round(2), pa.float64()),
    "customer_id": pa.array(d["Customer ID"].astype("Int64").astype(object).map(lambda v: None if pd.isna(v) else str(v)), pa.string()),
    "country": pa.array(d.Country.replace({"EIRE": "Ireland", "RSA": "South Africa"}).astype(object), pa.string(), from_pandas=True),
})
pq.write_table(table, Path(__file__).parent / "sales_lines.parquet", compression="zstd")
print(table.num_rows, "rows; all 11 answers with a figure match the published key")
