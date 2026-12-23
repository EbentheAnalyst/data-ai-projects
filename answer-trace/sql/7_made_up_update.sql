-- A MADE-UP update, to see what happens when claims change after someone signs.
-- FEMA refreshes this data about once a month. These $10,000 payments are not real.
UPDATE workspace.answer_trace.claims
SET net_building_payment_amount = net_building_payment_amount + 10000, amount_paid_on_building_claim = amount_paid_on_building_claim + 10000
WHERE claim_id IN (
  SELECT claim_id FROM workspace.answer_trace.claims
  WHERE flood_event = 'Hurricane Ian' AND net_building_payment_amount > 0
  ORDER BY most_recent_payment_date DESC, claim_id LIMIT 50
);
