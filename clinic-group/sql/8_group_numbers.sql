-- 8. The group's numbers, the reports as each clinic's own system would write them, and why clinics differ.
CREATE OR REPLACE VIEW workspace.clinic_group.reports_as_sent COMMENT 'What each clinic''s own system would report, using that system''s definitions' AS
SELECT l.clinic, l.system,
  CASE l.system WHEN 'A' THEN count(DISTINCT IF(seen AND day >= '2025-12-01', patient_file, NULL)) WHEN 'B' THEN count(DISTINCT IF(seen, patient_file, NULL))
    WHEN 'C' THEN count(DISTINCT IF(seen AND day >= '2024-12-01', patient_file, NULL)) ELSE max(f.files) END AS active_patients,
  CASE l.system WHEN 'A' THEN count(DISTINCT IF(seen AND day >= '2025-12-01', booking, NULL)) WHEN 'B' THEN count(DISTINCT IF(seen AND day >= '2025-12-01', invoice, NULL))
    WHEN 'C' THEN count(DISTINCT IF(day >= '2025-12-01', booking, NULL)) ELSE count_if(seen AND day >= '2025-12-01') END AS visits,
  sum(IF(day >= '2025-12-01' AND seen AND (NOT voided OR l.system = 'D'), amount_as_sent, 0)) AS revenue
FROM workspace.clinic_group.lines l JOIN (SELECT clinic, count(*) AS files FROM workspace.clinic_group.patient_files GROUP BY clinic) f USING (clinic)
GROUP BY l.clinic, l.system;

CREATE OR REPLACE VIEW workspace.clinic_group.group_numbers COMMENT 'Each clinic with the group''s shared definitions' AS
SELECT l.clinic, l.system, count(DISTINCT IF(seen AND day >= '2025-06-01', p.person, NULL)) AS active_patients,
  count(DISTINCT IF(seen AND day >= '2025-12-01', struct(p.person, l.day), NULL)) AS visits,
  sum(IF(day >= '2025-12-01' AND seen AND NOT voided, amount, 0)) AS revenue
FROM workspace.clinic_group.lines l JOIN workspace.clinic_group.people p USING (clinic, patient_file)
GROUP BY l.clinic, l.system;

-- One meaning for each number. The dashboard and Genie both read this view.
-- "Shared Patients" was added after Genie missed the question about it.
CREATE OR REPLACE VIEW workspace.clinic_group.group_metrics
WITH METRICS LANGUAGE YAML
COMMENT 'The group''s numbers, each with one agreed meaning. Use this for any question about patients, visits, revenue, clinics or services.'
AS $$
version: 1.1
source: "SELECT *, size(collect_set(IF(seen, clinic, NULL)) OVER (PARTITION BY person)) AS clinics_used FROM workspace.clinic_group.billing WHERE day >= DATE'2025-06-01' AND day <= DATE'2026-11-30'"
comment: "The clinic group's agreed numbers. The reporting year is December 1, 2025 to November 30, 2026. Visits and revenue always cover the reporting year only. Active patients cover the 18 months to November 30, 2026."
dimensions:
  - name: Clinic
    expr: clinic
    comment: "Clinic number, 1 to 42. Clinics 41 and 42 joined last."
  - name: Service
    expr: service
    comment: "One of the group's 40 shared services, whatever the clinic calls it"
  - name: Month
    expr: "CAST(DATE_TRUNC('MONTH', day) AS DATE)"
    comment: "First day of the month of the visit"
measures:
  - name: Active Patients
    expr: COUNT(DISTINCT person) FILTER (WHERE seen)
    comment: "People seen in the 18 months to November 30, 2026, each counted once, however many clinics they use. Don't add this up across clinics: a person can use two."
    synonyms: ["patients", "number of patients", "patient count"]
  - name: Shared Patients
    expr: COUNT(DISTINCT person) FILTER (WHERE seen AND clinics_used > 1)
    comment: "Active patients who were seen at more than one of the group's clinics in the 18 months to November 30, 2026"
    synonyms: ["patients who use more than one clinic", "patients at two or more clinics"]
  - name: Visits
    expr: COUNT(DISTINCT IF(seen AND day >= DATE'2025-12-01', struct(clinic, person, day), NULL))
    comment: "One person seen at one clinic on one day, in the reporting year. Missed and cancelled bookings don't count."
    synonyms: ["appointments", "patient visits"]
  - name: Revenue
    expr: SUM(revenue) FILTER (WHERE day >= DATE'2025-12-01')
    comment: "Charged for people seen in the reporting year, after discounts, before tax, without voided lines, in dollars"
    synonyms: ["sales", "billings", "income"]
  - name: Revenue per Visit
    expr: "MEASURE(`Revenue`) / MEASURE(`Visits`)"
    comment: "Revenue divided by visits, in dollars. Use it to compare clinics of different sizes."
  - name: Services Provided
    expr: COUNT(1) FILTER (WHERE seen AND NOT voided AND day >= DATE'2025-12-01')
    comment: "Billed services to people seen, in the reporting year. One visit can include more than one."
$$;

-- Splits each clinic's gap to the group into three causes that add up exactly.
CREATE OR REPLACE VIEW workspace.clinic_group.why_clinics_differ
COMMENT 'Splits each clinic''s gap to the group''s revenue per visit into three causes that add up exactly: services per visit, the mix of services, and prices after discounts'
AS WITH b AS (SELECT * FROM workspace.clinic_group.billing WHERE day BETWEEN '2025-12-01' AND '2026-11-30'),
line AS (SELECT clinic, service, count_if(seen AND NOT voided) AS n, sum(revenue) AS r FROM b GROUP BY clinic, service),
usual AS (SELECT service, sum(r) / nullif(sum(n), 0) AS price FROM line GROUP BY service),
c AS (SELECT clinic, sum(n) AS n, sum(r) AS r, sum(n * price) AS at_usual FROM line JOIN usual USING (service) GROUP BY clinic),
v AS (SELECT clinic, count(DISTINCT IF(seen, struct(person, day), NULL)) AS v FROM b GROUP BY clinic),
g AS (SELECT sum(n) AS gn, sum(r) AS gr, (SELECT sum(v) FROM v) AS gv FROM c),
k AS (SELECT clinic, v, r, double(r) / v AS per_visit, double(gr) / gv AS group_per_visit, ln((n / v) / (gn / gv)) AS a, ln((double(at_usual) / n) / (double(gr) / gn)) AS m, ln(double(r) / double(at_usual)) AS p FROM c JOIN v USING (clinic) CROSS JOIN g)
SELECT clinic, v AS visits, r AS revenue, round(per_visit, 2) AS revenue_per_visit, round(per_visit - group_per_visit, 2) AS gap,
  round(w * a, 2) AS from_services_per_visit, round(w * m, 2) AS from_mix, round(w * p, 2) AS from_prices
FROM (SELECT *, IF(abs(a + m + p) < 1e-9, group_per_visit, (per_visit - group_per_visit) / (a + m + p)) AS w FROM k);
