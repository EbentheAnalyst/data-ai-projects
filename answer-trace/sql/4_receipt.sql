-- The receipt for one signed answer, and a copy of the rows behind it.
-- The copy matters: by default, an old version of a table can only be read for seven days.
CREATE OR REPLACE TABLE workspace.answer_trace.answer_receipts (
  receipt_id STRING, question STRING, answer STRING, meaning STRING, query_text STRING,
  source_table STRING, source_version BIGINT, claims_read BIGINT, claims_counted BIGINT, total_paid DECIMAL(24,2),
  fingerprint STRING COMMENT 'SHA-256 of the rows behind the answer, in claim order', asked_at TIMESTAMP, signed_by STRING
);

CREATE OR REPLACE TABLE workspace.answer_trace.answer_receipt_rows AS
SELECT 'ian-average-payment' AS receipt_id, claim_id, net_building_payment_amount, net_contents_payment_amount, net_icc_payment_amount, source_file, source_line
FROM workspace.answer_trace.claims VERSION AS OF 1
WHERE flood_event = 'Hurricane Ian';

INSERT INTO workspace.answer_trace.answer_receipts
WITH kept AS (
  SELECT *, net_building_payment_amount + net_contents_payment_amount + net_icc_payment_amount AS paid
  FROM workspace.answer_trace.answer_receipt_rows WHERE receipt_id = 'ian-average-payment'
)
SELECT 'ian-average-payment', 'What was our average payment per Hurricane Ian claim?',
  format_number(sum(paid) / count_if(paid > 0), 2),
  'Net payments divided by claims that received a payment',
  "SELECT MEASURE(average_payment) FROM workspace.answer_trace.claim_payments WHERE flood_event = 'Hurricane Ian' GROUP BY ALL",
  'workspace.answer_trace.claims', 1, count(*), count_if(paid > 0), sum(paid),
  sha2(array_join(transform(array_sort(collect_list(struct(claim_id, paid, source_file, source_line))), r -> concat_ws('|', r.claim_id, r.paid, r.source_file, r.source_line)), '\n'), 256),
  current_timestamp(), NULL
FROM kept;
