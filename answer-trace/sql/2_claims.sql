-- The table people and AI ask about. Names and descriptions follow FEMA's own.
CREATE OR REPLACE TABLE workspace.answer_trace.claims (
  claim_id BIGINT COMMENT 'Unique ID assigned to the record',
  flood_event STRING COMMENT 'Name given to a flooding catastrophe',
  state STRING COMMENT 'State of the insured property, two letters',
  county_code STRING COMMENT 'FIPS code of the county',
  community_name STRING COMMENT 'Local authority for floodplain rules in the area',
  date_of_loss DATE COMMENT 'Date on which water first entered the insured building',
  open_date DATE COMMENT 'Date the claim was opened in the system',
  most_recent_payment_date DATE COMMENT 'The most recent date a claim payment was issued to the insured',
  amount_paid_on_building_claim DECIMAL(12,2) COMMENT 'Dollar amount paid on the building claim. A negative amount may appear when a check is not cashed and has to be reissued',
  amount_paid_on_contents_claim DECIMAL(12,2) COMMENT 'Dollar amount paid on the contents claim. A negative amount may appear when a check is not cashed and has to be reissued',
  amount_paid_on_increased_cost_of_compliance_claim DECIMAL(12,2) COMMENT 'Dollar amount paid to help cover measures that reduce the flood risk, up to $30,000',
  net_building_payment_amount DECIMAL(12,2) COMMENT 'Net building payment amount made to insured in dollars',
  net_contents_payment_amount DECIMAL(12,2) COMMENT 'Net contents payment amount made to insured in dollars',
  net_icc_payment_amount DECIMAL(12,2) COMMENT 'Net Increased Cost of Compliance payment amount made to insured in dollars',
  as_of_date DATE COMMENT 'The effective date of the data in the file',
  source_file STRING COMMENT 'File from FEMA that this row came from',
  source_line INT COMMENT 'Line in that file'
) COMMENT 'Flood insurance claims for hurricanes Ian, Idalia, Helene and Milton. One row per claim. Public OpenFEMA data.';

INSERT INTO workspace.answer_trace.claims
SELECT r:id::BIGINT, r:floodEvent::STRING, r:state::STRING, r:countyCode::STRING, r:nfipCommunityName::STRING,
  to_date(r:dateOfLoss::STRING), to_date(r:openDate::STRING), to_date(r:mostRecentPaymentDate::STRING),
  r:amountPaidOnBuildingClaim::DECIMAL(12,2), r:amountPaidOnContentsClaim::DECIMAL(12,2), r:amountPaidOnIncreasedCostOfComplianceClaim::DECIMAL(12,2),
  r:netBuildingPaymentAmount::DECIMAL(12,2), r:netContentsPaymentAmount::DECIMAL(12,2), r:netIccPaymentAmount::DECIMAL(12,2),
  to_date(r:asOfDate::STRING), source_file, source_line
FROM (SELECT parse_json(record) AS r, source_file, source_line FROM workspace.answer_trace.claims_raw);
