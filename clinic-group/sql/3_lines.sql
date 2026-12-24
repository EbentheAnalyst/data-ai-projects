-- 3. Every clinic's rows in the group's words. No clinic or system is named here: the differences come from the systems table.
CREATE FUNCTION IF NOT EXISTS workspace.clinic_group.money(written STRING, in_cents BOOLEAN)
RETURNS DECIMAL(12,2) COMMENT 'Reads an amount however it is written: 85.00, 8500, $85.00 or 85.00 CAD'
RETURN CAST(regexp_replace(written, '[^0-9.]', '') AS DECIMAL(12,2)) / IF(in_cents, 100, 1);

CREATE OR REPLACE MATERIALIZED VIEW workspace.clinic_group.lines
COMMENT 'One row for each billing line, in the group''s words'
AS WITH r AS (
  SELECT v.clinic, v.source_file, s.*, CAST(v.data AS MAP<STRING, STRING>) AS d
  FROM workspace.clinic_group.visits_raw v JOIN workspace.clinic_group.systems s USING (system))
SELECT clinic, system, d[line_col] AS line_id, d[booking_col] AS booking, d[invoice_col] AS invoice, d[file_col] AS patient_file,
  to_date(d[day_col], date_format) AS day, d[item_col] AS item_code,
  array_contains(seen_codes, d[status_col]) AS seen,
  coalesce(d[void_col] = void_code, false) AS voided,
  CAST(round((workspace.clinic_group.money(d[amount_col], in_cents) - coalesce(workspace.clinic_group.money(d[discount_col], in_cents), 0)) / (1 + tax_rate), 2) AS DECIMAL(12,2)) AS amount,
  workspace.clinic_group.money(d[amount_col], in_cents) AS amount_as_sent, source_file
FROM r;

CREATE OR REPLACE MATERIALIZED VIEW workspace.clinic_group.patient_files
COMMENT 'One row for each patient file at a clinic, tidied so that files can be compared'
AS WITH r AS (
  SELECT v.clinic, s.*, CAST(v.data AS MAP<STRING, STRING>) AS d
  FROM workspace.clinic_group.patients_raw v JOIN workspace.clinic_group.systems s USING (system)),
n AS (SELECT *, d[p_full_col] AS whole FROM r)
SELECT clinic, d[p_file_col] AS patient_file, to_date(d[p_born_col], date_format) AS born, right(regexp_replace(d[p_phone_col], '[^0-9]', ''), 10) AS phone,
  translate(lower(coalesce(d[p_first_col], IF(whole LIKE '%,%', trim(split_part(whole, ',', 2)), split_part(whole, ' ', 1)))), 'àâçéèêëîïôöùûü', 'aaceeeeiioouuu') AS first_name,
  translate(lower(coalesce(d[p_last_col], IF(whole LIKE '%,%', split_part(whole, ',', 1), split_part(whole, ' ', 2)))), 'àâçéèêëîïôöùûü', 'aaceeeeiioouuu') AS last_name
FROM n;

CREATE OR REPLACE MATERIALIZED VIEW workspace.clinic_group.items
COMMENT 'One row for each item on a clinic''s price list'
AS SELECT v.clinic, s.system, v.d[s.i_code_col] AS item_code, v.d[s.i_name_col] AS item_name, workspace.clinic_group.money(v.d[s.i_price_col], s.in_cents) AS price, CAST(v.d[s.i_minutes_col] AS INT) AS minutes
FROM (SELECT clinic, system, CAST(data AS MAP<STRING, STRING>) AS d FROM workspace.clinic_group.prices_raw) v JOIN workspace.clinic_group.systems s USING (system);
