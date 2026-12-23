# Databricks notebook cells used on December 23, 2026 to load sales_lines (copy; removed from the workspace before the Genie test).
# Cell 1 checked internet access. Cell 2 was: %pip install -q pyreadr
# Cell 3 follows. Its last three lines failed (save mode "errorifexists" isn't supported there), after the parquet file was saved.
# The table was then created with SQL:
#   CREATE TABLE workspace.default.sales_lines AS SELECT invoice, invoice_time, line_type, product_code, product_name, quantity,
#   unit_price, amount, customer_id, country
#   FROM read_files('/Volumes/workspace/default/genie_test_files/sales_lines.parquet', format => 'parquet')
# One SQL check followed, before any Genie question about this table. It used our definition of net sales:
#   SELECT count(*) n, round(sum(CASE WHEN line_type IN ('product sale','product return') AND year(invoice_time)=2010
#   THEN unit_price*quantity END),2) net2010, min(invoice_time) a, max(invoice_time) b, count(DISTINCT CASE WHEN
#   line_type='product sale' AND year(invoice_time)=2011 THEN customer_id END) c11 FROM workspace.default.sales_lines

# Builds sales_lines from the public Online Retail II data and checks it against the published answer key.
import json, os, sys, tempfile, requests
import pandas as pd, pyarrow as pa, pyarrow.parquet as pq, pyreadr

w = tempfile.mkdtemp()
def get(url, name):
    r = requests.get(url, timeout=60); r.raise_for_status()
    p = os.path.join(w, name); open(p, 'wb').write(r.content); return p
rda = get('https://raw.githubusercontent.com/allanvc/onlineretail2/master/data/onlineretail2.rda', 'o.rda')
base = 'https://raw.githubusercontent.com/EbentheAnalyst/data-ai-projects/main/company-numbers-test/'
get(base + 'numbers_test.py', 'numbers_test.py')
published = json.load(open(get(base + 'results/results.json', 'results.json')))['key']
sys.path.insert(0, w)
from numbers_test import correct_answers, label

both = next(iter(pyreadr.read_r(rda).values())).rename(columns={'CustomerID': 'Customer ID'})
start = int((both.InvoiceDate.diff() < pd.Timedelta(days=-1)).to_numpy().argmax())
d = label(both.iloc[:start], both.iloc[start:])
for q, v in correct_answers(d).items():
    assert abs(v / published[str(q)] - 1) < 1e-9, (q, v, published[str(q)])

names = d[d.kind == 'product sale'].groupby('code').Description.agg(lambda s: s.str.strip().mode()[0])
S = lambda x: pa.array(x.astype(object), pa.string(), from_pandas=True)
t = pa.table({
    'invoice': S(d.Invoice),
    'invoice_time': pa.array(d.InvoiceDate.dt.tz_localize('UTC'), pa.timestamp('us', tz='UTC')),
    'line_type': S(d.kind),
    'product_code': S(d.code),
    'product_name': S(d.code.map(names).fillna(d.Description)),
    'quantity': pa.array(d.Quantity.astype('int64'), pa.int64()),
    'unit_price': pa.array(d.Price, pa.float64()),
    'amount': pa.array(d.amount.round(2), pa.float64()),
    'customer_id': pa.array(d['Customer ID'].astype('Int64').astype(object).map(lambda v: None if pd.isna(v) else str(v)), pa.string()),
    'country': S(d.Country.replace({'EIRE': 'Ireland', 'RSA': 'South Africa'})),
})
out = '/Volumes/workspace/default/genie_test_files/sales_lines.parquet'
pq.write_table(t, os.path.join(w, 's.parquet'), compression='zstd')
import shutil; shutil.copyfile(os.path.join(w, 's.parquet'), out)
spark.read.parquet(out).write.mode('errorifexists').saveAsTable('workspace.default.sales_lines')
print(spark.table('workspace.default.sales_lines').count(), 'rows loaded; answers match the published key')
spark.table('workspace.default.sales_lines').printSchema()
