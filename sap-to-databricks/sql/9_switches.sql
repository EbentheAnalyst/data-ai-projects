-- 9. What the number would be with each of the six rules on or off: 64 combinations, January to November 2026.
WITH lines AS (
  SELECT 'before' AS version, MANDT, VBELN, MATNR, ABGRU, NETWR, WAERK FROM workspace.sap_move.vbap_raw WHERE CHANGE_TYPE = 'F'
  UNION ALL SELECT 'after', MANDT, VBELN, MATNR, ABGRU, NETWR, WAERK FROM workspace.sap_move.vbap),
heads AS (
  SELECT 'before' AS version, MANDT, VBELN, AUDAT, VBTYP FROM workspace.sap_move.vbak_raw WHERE CHANGE_TYPE = 'F'
  UNION ALL SELECT 'after', MANDT, VBELN, AUDAT, VBTYP FROM workspace.sap_move.vbak),
names AS (SELECT MANDT, MATNR, count(*) AS languages FROM workspace.sap_move.makt GROUP BY ALL),
sw AS (SELECT a.v AS live_only, b.v AS returns, c.v AS decimals, d.v AS dollars, e.v AS one_language, f.v AS changes
       FROM (VALUES (true), (false)) a(v), (VALUES (true), (false)) b(v), (VALUES (true), (false)) c(v), (VALUES (true), (false)) d(v), (VALUES (true), (false)) e(v), (VALUES (true), (false)) f(v)),
joined AS (
  SELECT l.*, h.VBTYP, n.languages, r.UKURS, k.FFACT, k.TFACT, CAST(x.CURRDEC AS INT) AS dec
  FROM lines l JOIN heads h USING (version, MANDT, VBELN) JOIN names n USING (MANDT, MATNR)
  LEFT JOIN workspace.sap_move.tcurx x ON x.CURRKEY = l.WAERK
  LEFT JOIN workspace.sap_move.tcurr r ON r.MANDT = l.MANDT AND r.FCURR = l.WAERK AND r.KURST = 'M' AND date_trunc('MONTH', workspace.sap_move.sap_date(h.AUDAT)) = workspace.sap_move.sap_rate_date(r.GDATU)
  LEFT JOIN workspace.sap_move.tcurf k ON k.MANDT = l.MANDT AND k.FCURR = l.WAERK AND k.KURST = 'M'
  WHERE h.AUDAT < '20261201'),
amounts AS (
  SELECT version, MANDT, ABGRU, VBTYP, languages, d.v AS decimals, c.v AS dollars,
         CASE WHEN c.v AND WAERK <> 'CAD' THEN workspace.sap_move.sap_convert(workspace.sap_move.sap_amount(NETWR, CASE WHEN d.v THEN dec END), UKURS, FFACT, TFACT)
              ELSE workspace.sap_move.sap_amount(NETWR, CASE WHEN d.v THEN dec END) END AS amount
  FROM joined, (VALUES (true), (false)) d(v), (VALUES (true), (false)) c(v)),
small AS (SELECT version, MANDT = '100' AS live, ABGRU IS NOT NULL AS rejected, VBTYP = 'C' AS is_order, languages, decimals, dollars, sum(amount) AS amount FROM amounts GROUP BY ALL)
SELECT concat(int(live_only), int(returns), int(sw.decimals), int(sw.dollars), int(one_language), int(changes)) AS switches,
       round(sum(amount * CASE WHEN returns AND NOT is_order THEN -1 ELSE 1 END * CASE WHEN one_language THEN 1 ELSE languages END), 2) AS total
FROM sw JOIN small s ON s.decimals = sw.decimals AND s.dollars = sw.dollars AND s.version = CASE WHEN changes THEN 'after' ELSE 'before' END
WHERE (s.live OR NOT live_only) AND NOT (returns AND rejected)
GROUP BY ALL ORDER BY switches;

-- 9b. Only the decimals left wrong, by country
SELECT o.country, sum(o.amount_cad) AS right_cad,
       sum(CASE o.currency WHEN 'JPY' THEN o.amount_cad / 100 WHEN 'KWD' THEN o.amount_cad * 10 ELSE o.amount_cad END) AS literal_cad
FROM workspace.sap_move.order_lines o WHERE o.order_date < '2026-12-01' GROUP BY ALL ORDER BY right_cad DESC;
