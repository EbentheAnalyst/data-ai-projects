-- 4. SAP's storage rules, written once as functions in Unity Catalog. Everything after this uses them.
CREATE OR REPLACE FUNCTION workspace.sap_move.sap_amount(stored STRING, decimals INT)
RETURNS DECIMAL(18,3)
COMMENT 'The real amount. SAP stores every amount with two decimals, so 10,000 yen is kept as 100.00. decimals comes from TCURX; NULL means the usual two.'
RETURN CAST(CAST(stored AS DECIMAL(15,2)) * CASE coalesce(decimals, 2) WHEN 0 THEN 100 WHEN 1 THEN 10 WHEN 2 THEN 1 WHEN 3 THEN 0.1 END AS DECIMAL(18,3));

CREATE OR REPLACE FUNCTION workspace.sap_move.sap_date(stored STRING)
RETURNS DATE
COMMENT 'A real date. SAP writes 00000000 when there is no date.'
RETURN CASE WHEN stored <> '00000000' THEN to_date(stored, 'yyyyMMdd') END;

CREATE OR REPLACE FUNCTION workspace.sap_move.sap_rate_date(stored STRING)
RETURNS DATE
COMMENT 'The first day an exchange rate is valid. SAP keeps it subtracted from 99999999 so that the newest rate sorts first.'
RETURN to_date(CAST(99999999 - CAST(stored AS INT) AS STRING), 'yyyyMMdd');

CREATE OR REPLACE FUNCTION workspace.sap_move.sap_convert(amount DECIMAL(18,3), rate STRING, from_units STRING, to_units STRING)
RETURNS DECIMAL(18,2)
COMMENT 'Converts an amount with a rate from TCURR and the units from TCURF. A negative rate is quoted the other way round, so divide by it.'
RETURN CAST(round(CASE WHEN CAST(rate AS DECIMAL(9,5)) > 0
  THEN amount * CAST(to_units AS INT) * CAST(rate AS DECIMAL(9,5)) / CAST(from_units AS INT)
  ELSE amount * CAST(to_units AS INT) / (-CAST(rate AS DECIMAL(9,5)) * CAST(from_units AS INT)) END, 2) AS DECIMAL(18,2));
