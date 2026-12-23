-- Compares every row in the claims table with its own line in FEMA's file. All the mismatch counts should be 0.
SELECT count(*) AS claims, count_if(w.record IS NULL) AS without_a_line,
  count_if(NOT (parse_json(w.record):id::BIGINT <=> c.claim_id)) AS wrong_id,
  count_if(NOT (parse_json(w.record):netBuildingPaymentAmount::DECIMAL(12,2) <=> c.net_building_payment_amount)
        OR NOT (parse_json(w.record):netContentsPaymentAmount::DECIMAL(12,2) <=> c.net_contents_payment_amount)
        OR NOT (parse_json(w.record):netIccPaymentAmount::DECIMAL(12,2) <=> c.net_icc_payment_amount)) AS wrong_net,
  count_if(NOT (parse_json(w.record):amountPaidOnBuildingClaim::DECIMAL(12,2) <=> c.amount_paid_on_building_claim)
        OR NOT (parse_json(w.record):amountPaidOnContentsClaim::DECIMAL(12,2) <=> c.amount_paid_on_contents_claim)
        OR NOT (parse_json(w.record):amountPaidOnIncreasedCostOfComplianceClaim::DECIMAL(12,2) <=> c.amount_paid_on_increased_cost_of_compliance_claim)) AS wrong_gross
FROM workspace.answer_trace.claims VERSION AS OF 1 c
LEFT JOIN workspace.answer_trace.claims_raw w USING (source_file, source_line);
