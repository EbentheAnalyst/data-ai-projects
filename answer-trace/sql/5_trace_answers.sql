-- Works out each answer again from the lines in FEMA's files, without using the claims table that Genie read.
WITH lines AS (
  SELECT parse_json(record) AS r FROM workspace.answer_trace.claims_raw
), c AS (
  SELECT r:floodEvent::STRING AS storm, r:state::STRING AS state, r:countyCode::STRING AS county, r:mostRecentPaymentDate::STRING AS last_paid,
    r:amountPaidOnContentsClaim::DECIMAL(12,2) AS gross_contents,
    r:amountPaidOnBuildingClaim::DECIMAL(12,2) + r:amountPaidOnContentsClaim::DECIMAL(12,2) + r:amountPaidOnIncreasedCostOfComplianceClaim::DECIMAL(12,2) AS gross,
    r:netBuildingPaymentAmount::DECIMAL(12,2) + r:netContentsPaymentAmount::DECIMAL(12,2) + r:netIccPaymentAmount::DECIMAL(12,2) AS net
  FROM lines
)
SELECT
  sum(gross) FILTER (WHERE storm = 'Hurricane Ian') AS q1_total,
  count(*) FILTER (WHERE storm = 'Hurricane Ian') AS q2_claims,
  count(*) FILTER (WHERE storm = 'Hurricane Ian' AND net = 0) AS q3_no_payment,
  round(avg(gross) FILTER (WHERE storm = 'Hurricane Ian'), 2) AS q4_average_gross,
  round(avg(net) FILTER (WHERE storm = 'Hurricane Ian'), 2) AS q4_average_net,
  round(sum(net) FILTER (WHERE storm = 'Hurricane Ian') / count(*) FILTER (WHERE storm = 'Hurricane Ian' AND net > 0), 2) AS q4_average_agreed,
  sum(net) FILTER (WHERE storm = 'Hurricane Ian' AND county = '12071') AS q5_lee_county,
  sum(net) FILTER (WHERE storm = 'Hurricane Helene' AND state = 'FL') AS q6_helene_florida,
  max(gross) FILTER (WHERE storm = 'Hurricane Ian') AS q7_largest,
  round(100 * count(*) FILTER (WHERE storm = 'Hurricane Idalia' AND gross > 0) / count(*) FILTER (WHERE storm = 'Hurricane Idalia'), 2) AS q8_idalia_paid,
  sum(gross_contents) FILTER (WHERE storm = 'Hurricane Milton') AS q9_milton_contents,
  count(*) FILTER (WHERE storm = 'Hurricane Ian' AND left(last_paid, 4) = '2026') AS q10_paid_2026,
  count(*) FILTER (WHERE storm = 'Hurricane Ian' AND gross IS NULL) AS ian_blank,
  count(*) FILTER (WHERE storm = 'Hurricane Ian' AND gross = 0) AS ian_zero,
  count(*) FILTER (WHERE storm = 'Hurricane Ian' AND gross > 0) AS ian_paid
FROM c;
