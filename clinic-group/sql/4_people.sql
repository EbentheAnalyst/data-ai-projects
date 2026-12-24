-- 4. Who is the same person? Two files belong together when the birth date matches and at least two of these agree:
-- last name, the first two letters of the first name, and phone.
CREATE OR REPLACE MATERIALIZED VIEW workspace.clinic_group.people
COMMENT 'Which person each patient file belongs to'
AS WITH f AS (SELECT *, concat(lpad(clinic, 2, '0'), '-', patient_file) AS id FROM workspace.clinic_group.patient_files),
pairs AS (
  SELECT a.id, b.id AS other FROM f a JOIN f b ON a.born = b.born
  WHERE int(a.last_name = b.last_name) + int(left(a.first_name, 2) = left(b.first_name, 2)) + int(a.phone = b.phone) >= 2),
one AS (SELECT id, min(other) AS m FROM pairs GROUP BY id),
two AS (SELECT p.id, min(one.m) AS m FROM pairs p JOIN one ON one.id = p.other GROUP BY p.id),
three AS (SELECT p.id, min(two.m) AS m FROM pairs p JOIN two ON two.id = p.other GROUP BY p.id)
SELECT f.clinic, f.patient_file, three.m AS person FROM f JOIN three USING (id);
