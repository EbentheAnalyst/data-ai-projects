-- 5. Sales order lines in plain words, with SAP's rules applied.
CREATE OR REPLACE MATERIALIZED VIEW workspace.sap_move.order_lines (
  order_no BIGINT COMMENT 'Sales order number',
  line INT COMMENT 'Line number within the order',
  order_date DATE COMMENT 'Date of the order',
  country STRING COMMENT 'Country of the company that sold it',
  customer_no BIGINT COMMENT 'Customer number',
  customer STRING COMMENT 'Customer name',
  product STRING COMMENT 'Product name in English',
  kind STRING COMMENT 'Order, Return or Credit',
  quantity INT COMMENT 'Pieces, always positive',
  currency STRING COMMENT 'Currency of the order',
  amount DECIMAL(18,3) COMMENT 'Net amount in the currency of the order. Returns and credits are negative.',
  amount_cad DECIMAL(18,2) COMMENT 'Net amount in Canadian dollars at the rate for the month of the order. Returns and credits are negative.',
  CONSTRAINT known_kind EXPECT (kind IS NOT NULL) ON VIOLATION FAIL UPDATE,
  CONSTRAINT has_rate EXPECT (amount_cad IS NOT NULL) ON VIOLATION FAIL UPDATE,
  CONSTRAINT has_names EXPECT (customer IS NOT NULL AND product IS NOT NULL AND country IS NOT NULL) ON VIOLATION FAIL UPDATE)
COMMENT 'Sales order lines from SAP that count: live system only, current version, without rejected or deleted lines.'
AS
WITH rates AS (
  SELECT r.MANDT, r.FCURR, r.UKURS, f.FFACT, f.TFACT, workspace.sap_move.sap_rate_date(r.GDATU) AS valid_from,
         lead(workspace.sap_move.sap_rate_date(r.GDATU)) OVER (PARTITION BY r.MANDT, r.FCURR ORDER BY workspace.sap_move.sap_rate_date(r.GDATU)) AS valid_to
  FROM workspace.sap_move.tcurr r JOIN workspace.sap_move.tcurf f USING (MANDT, KURST, FCURR, TCURR)
  WHERE r.KURST = 'M' AND r.TCURR = 'CAD'),
signed AS (
  SELECT h.MANDT, h.VBELN, i.POSNR, i.MATNR, i.KWMENG, h.KUNNR, h.BUKRS_VF, h.WAERK, h.VBTYP,
         workspace.sap_move.sap_date(h.AUDAT) AS order_date,
         CASE h.VBTYP WHEN 'C' THEN 1 WHEN 'H' THEN -1 WHEN 'K' THEN -1 END * workspace.sap_move.sap_amount(i.NETWR, CAST(x.CURRDEC AS INT)) AS amount
  FROM workspace.sap_move.vbak h
  JOIN workspace.sap_move.vbap i USING (MANDT, VBELN)
  LEFT JOIN workspace.sap_move.tcurx x ON x.CURRKEY = h.WAERK
  WHERE h.MANDT = '100' AND i.ABGRU IS NULL)
SELECT CAST(s.VBELN AS BIGINT) AS order_no, CAST(s.POSNR AS INT) AS line, s.order_date,
       CASE t.LAND1 WHEN 'CA' THEN 'Canada' WHEN 'US' THEN 'United States' WHEN 'DE' THEN 'Germany' WHEN 'JP' THEN 'Japan' WHEN 'KW' THEN 'Kuwait' END AS country,
       CAST(s.KUNNR AS BIGINT) AS customer_no, c.NAME1 AS customer, p.MAKTX AS product,
       CASE s.VBTYP WHEN 'C' THEN 'Order' WHEN 'H' THEN 'Return' WHEN 'K' THEN 'Credit' END AS kind,
       CAST(s.KWMENG AS INT) AS quantity, s.WAERK AS currency, CAST(s.amount AS DECIMAL(18,3)) AS amount,
       CASE WHEN s.WAERK = 'CAD' THEN CAST(s.amount AS DECIMAL(18,2)) ELSE workspace.sap_move.sap_convert(CAST(s.amount AS DECIMAL(18,3)), r.UKURS, r.FFACT, r.TFACT) END AS amount_cad
FROM signed s
LEFT JOIN workspace.sap_move.t001 t ON t.MANDT = s.MANDT AND t.BUKRS = s.BUKRS_VF
LEFT JOIN workspace.sap_move.kna1 c ON c.MANDT = s.MANDT AND c.KUNNR = s.KUNNR
LEFT JOIN workspace.sap_move.makt p ON p.MANDT = s.MANDT AND p.MATNR = s.MATNR AND p.SPRAS = 'E'
LEFT JOIN rates r ON r.MANDT = s.MANDT AND r.FCURR = s.WAERK AND s.order_date >= r.valid_from AND (s.order_date < r.valid_to OR r.valid_to IS NULL);
