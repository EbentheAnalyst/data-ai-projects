-- 6. What customers still owe on November 30, 2026. SAP stores amounts without a sign: S is a debit, H is a credit.
CREATE OR REPLACE VIEW workspace.sap_move.owed (
  customer_no COMMENT 'Customer number', customer COMMENT 'Customer name', country COMMENT 'Country of the company they owe', currency COMMENT 'Currency of the debt',
  amount COMMENT 'What the customer still owes on November 30, 2026, after credits')
COMMENT 'Unpaid customer invoices on November 30, 2026, by customer'
AS SELECT CAST(b.KUNNR AS BIGINT), c.NAME1,
          CASE t.LAND1 WHEN 'CA' THEN 'Canada' WHEN 'US' THEN 'United States' WHEN 'DE' THEN 'Germany' WHEN 'JP' THEN 'Japan' WHEN 'KW' THEN 'Kuwait' END, h.WAERS,
          sum(CASE b.SHKZG WHEN 'S' THEN 1 WHEN 'H' THEN -1 END * workspace.sap_move.sap_amount(b.WRBTR, CAST(x.CURRDEC AS INT)))
FROM workspace.sap_move.bseg b
JOIN workspace.sap_move.bkpf h USING (MANDT, BUKRS, BELNR, GJAHR)
JOIN workspace.sap_move.t001 t USING (MANDT, BUKRS)
JOIN workspace.sap_move.kna1 c ON c.MANDT = b.MANDT AND c.KUNNR = b.KUNNR
LEFT JOIN workspace.sap_move.tcurx x ON x.CURRKEY = h.WAERS
WHERE b.MANDT = '100' AND b.KOART = 'D' AND workspace.sap_move.sap_date(b.AUGDT) IS NULL
GROUP BY ALL;
