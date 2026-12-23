-- Months later: does the signed number still hold? Compares today's answer, the answer from the old version of the table, and the kept rows.
WITH today AS (
  SELECT net_building_payment_amount + net_contents_payment_amount + net_icc_payment_amount AS paid
  FROM workspace.answer_trace.claims WHERE flood_event = 'Hurricane Ian'
), old_version AS (
  SELECT net_building_payment_amount + net_contents_payment_amount + net_icc_payment_amount AS paid
  FROM workspace.answer_trace.claims VERSION AS OF 1 WHERE flood_event = 'Hurricane Ian'
), kept AS (
  SELECT claim_id, source_file, source_line, net_building_payment_amount + net_contents_payment_amount + net_icc_payment_amount AS paid
  FROM workspace.answer_trace.answer_receipt_rows WHERE receipt_id = 'ian-average-payment'
), changed AS (
  SELECT count(*) AS n FROM (
    SELECT claim_id, net_building_payment_amount, net_contents_payment_amount, net_icc_payment_amount FROM workspace.answer_trace.claims WHERE flood_event = 'Hurricane Ian'
    EXCEPT
    SELECT claim_id, net_building_payment_amount, net_contents_payment_amount, net_icc_payment_amount FROM workspace.answer_trace.answer_receipt_rows WHERE receipt_id = 'ian-average-payment')
)
SELECT r.answer AS signed,
  (SELECT format_number(sum(paid) / count_if(paid > 0), 2) FROM today) AS today,
  (SELECT format_number(sum(paid) / count_if(paid > 0), 2) FROM old_version) AS from_old_version,
  (SELECT format_number(sum(paid) / count_if(paid > 0), 2) FROM kept) AS from_kept_rows,
  (SELECT n FROM changed) AS claims_changed,
  r.fingerprint = (SELECT sha2(array_join(transform(array_sort(collect_list(struct(claim_id, paid, source_file, source_line))), r -> concat_ws('|', r.claim_id, r.paid, r.source_file, r.source_line)), '\n'), 256) FROM kept) AS kept_rows_untouched
FROM workspace.answer_trace.answer_receipts r WHERE receipt_id = 'ian-average-payment';

-- Afterwards, put the real data back:
RESTORE TABLE workspace.answer_trace.claims TO VERSION AS OF 1;
