-- One written meaning for "paid" and for "average payment". People and AI both ask this instead of the table.
CREATE OR REPLACE VIEW workspace.answer_trace.claim_payments
WITH METRICS
LANGUAGE YAML
AS $$
  version: 1.1
  source: workspace.answer_trace.claims
  comment: "Agreed measures for flood claim payments. Paid means net payments: building, contents and compliance, after money that was returned."
  dimensions:
    - name: flood_event
      expr: flood_event
      comment: "Storm name, such as Hurricane Ian"
    - name: state
      expr: state
      comment: "State of the insured property, two letters"
    - name: county_code
      expr: county_code
      comment: "FIPS code of the county"
  measures:
    - name: claims_received
      expr: COUNT(1)
      comment: "All claims, paid or not"
    - name: claims_paid
      expr: COUNT(1) FILTER (WHERE net_building_payment_amount + net_contents_payment_amount + net_icc_payment_amount > 0)
      comment: "Claims that received a payment"
    - name: total_paid
      expr: SUM(net_building_payment_amount + net_contents_payment_amount + net_icc_payment_amount)
      comment: "Net dollars paid: building, contents and compliance, after money that was returned"
    - name: average_payment
      expr: MEASURE(total_paid) / MEASURE(claims_paid)
      comment: "Total paid divided by claims that received a payment. Claims with no payment are left out. Always say this when giving the average"
$$;
