-- 8. The proof. The answer key is read here for the first time.
-- 8a. Every row in every file arrived (vbak and vbap; the other tables come from one file each)
WITH got AS (
  SELECT 'vbak/' || source_file AS file, count(*) AS n FROM workspace.sap_move.vbak_raw GROUP BY ALL
  UNION ALL SELECT 'vbap/' || source_file, count(*) FROM workspace.sap_move.vbap_raw GROUP BY ALL
  UNION ALL SELECT 't001/full_2026-11-30.csv', count(*) FROM workspace.sap_move.t001
  UNION ALL SELECT 'kna1/full_2026-11-30.csv', count(*) FROM workspace.sap_move.kna1
  UNION ALL SELECT 'makt/full_2026-11-30.csv', count(*) FROM workspace.sap_move.makt
  UNION ALL SELECT 'tcurx/full_2026-11-30.csv', count(*) FROM workspace.sap_move.tcurx
  UNION ALL SELECT 'tcurr/full_2026-11-30.csv', count(*) FROM workspace.sap_move.tcurr
  UNION ALL SELECT 'tcurf/full_2026-11-30.csv', count(*) FROM workspace.sap_move.tcurf
  UNION ALL SELECT 'bkpf/full_2026-11-30.csv', count(*) FROM workspace.sap_move.bkpf
  UNION ALL SELECT 'bseg/full_2026-11-30.csv', count(*) FROM workspace.sap_move.bseg)
SELECT count(*) AS files, sum(f.rows) AS rows_sent, sum(got.n) AS rows_arrived, count_if(got.n IS DISTINCT FROM f.rows) AS files_that_differ
FROM read_files('/Volumes/workspace/sap_move/books/files.csv', format => 'csv', header => true, schema => 'file STRING, rows BIGINT') f FULL JOIN got USING (file);

-- 8b. Every order line matches the books: date, country, customer, product, currency and both amounts
WITH book AS (SELECT * FROM read_files('/Volumes/workspace/sap_move/books/order_lines.csv', format => 'csv', header => true,
  schema => 'order_no BIGINT, line INT, order_date DATE, country STRING, customer_no BIGINT, customer STRING, product STRING, currency STRING, amount DECIMAL(18,3), amount_cad DECIMAL(18,2)'))
SELECT count(b.order_no) AS lines_in_books, count(o.order_no) AS lines_in_databricks, count_if(o.order_no IS NULL) AS missing, count_if(b.order_no IS NULL) AS extra,
       count_if(struct(b.order_date, b.country, b.customer_no, b.customer, b.product, b.currency, b.amount, b.amount_cad) IS DISTINCT FROM struct(o.order_date, o.country, o.customer_no, o.customer, o.product, o.currency, o.amount, o.amount_cad)) AS lines_that_differ,
       sum(b.amount_cad) FILTER (WHERE b.order_date < '2026-12-01') AS books_jan_nov, sum(o.amount_cad) FILTER (WHERE o.order_date < '2026-12-01') AS databricks_jan_nov
FROM book b FULL JOIN workspace.sap_move.order_lines o ON o.order_no = b.order_no AND o.line = b.line;

-- 8c. In finance, debits equal credits in every document
SELECT count(*) AS documents, count_if(debit <> credit) AS out_of_balance
FROM (SELECT MANDT, BUKRS, BELNR, GJAHR, sum(CAST(WRBTR AS DECIMAL(15,2))) FILTER (WHERE SHKZG = 'S') AS debit, sum(CAST(WRBTR AS DECIMAL(15,2))) FILTER (WHERE SHKZG = 'H') AS credit
      FROM workspace.sap_move.bseg GROUP BY ALL);

-- 8d. What each customer owes matches the books
SELECT count(b.customer_no) AS customers_in_books, count(o.customer_no) AS customers_in_databricks, count_if(b.amount IS DISTINCT FROM o.amount) AS customers_that_differ
FROM read_files('/Volumes/workspace/sap_move/books/owed.csv', format => 'csv', header => true, schema => 'customer_no BIGINT, customer STRING, country STRING, currency STRING, amount DECIMAL(18,3)') b
FULL JOIN workspace.sap_move.owed o USING (customer_no);
