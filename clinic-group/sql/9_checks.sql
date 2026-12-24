-- 9. The checks against the answer key.
-- Visits and revenue, clinic by clinic. Expect 42 and 42.
SELECT count(*) AS clinics, sum(int(a.v = b.v AND a.r = b.r)) AS same
FROM (SELECT clinic, visits AS v, revenue AS r FROM workspace.clinic_group.group_numbers) a
JOIN (SELECT clinic, count(DISTINCT IF(seen = 1 AND day >= '2025-12-01', struct(person, day), NULL)) AS v,
        CAST(sum(IF(day >= '2025-12-01', revenue_cents, 0)) / 100 AS DECIMAL(22,2)) AS r
      FROM workspace.clinic_group.book_lines GROUP BY clinic) b USING (clinic);

-- Every line has a service. Expect 0.
SELECT count(*) AS waiting FROM workspace.clinic_group.billing WHERE service = 'Waiting for a person';

-- Active patients in the group and in the books. Expect 36,412 and 36,410.
SELECT (SELECT MEASURE(`Active Patients`) FROM workspace.clinic_group.group_metrics) AS ours,
  (SELECT count(DISTINCT person) FROM workspace.clinic_group.book_lines WHERE seen = 1 AND day >= '2025-06-01') AS books;
