-- 6. The AI matches every clinic's item names to the group's 40 services.
-- Each call costs AI usage. Run each INSERT once.
CREATE TABLE IF NOT EXISTS workspace.clinic_group.ai_matches (clinic INT, item_code STRING, item_name STRING, price DECIMAL(12,2), minutes INT, saw STRING, answer VARIANT, asked_at TIMESTAMP);

-- Test 1: the name alone
INSERT INTO workspace.clinic_group.ai_matches
SELECT clinic, item_code, item_name, price, minutes, 'name', ai_classify(item_name,
 '["New patient visit", "Follow-up visit", "Walk-in visit", "Virtual visit", "Annual physical", "Well-baby visit", "Flu shot", "COVID-19 shot", "Childhood vaccination", "Travel vaccination", "Travel health consultation", "Blood draw", "Urine test", "Throat swab", "Heart tracing (ECG)", "Breathing test", "Ultrasound", "X-ray", "Blood pressure check", "Diabetes review", "Ear wax removal", "Wart treatment", "Mole removal", "Stitches", "Stitch removal", "Wound care", "Joint injection", "Allergy test", "Physiotherapy, first visit", "Physiotherapy, follow-up", "Massage, 30 minutes", "Massage, 60 minutes", "Chiropractic treatment", "Custom orthotics", "Counselling", "Dietitian visit", "Foot care", "Prescription renewal", "Form or note", "Missed appointment fee"]',
 map('version', '2.1', 'enableConfidenceScores', 'true', 'instructions', 'An item from a health clinic''s price list, written in the clinic''s own shorthand. It may be abbreviated, cut short or misspelled. Choose the service it stands for.')), current_timestamp()
FROM workspace.clinic_group.items WHERE clinic <= 40;

-- Test 2: the name, price and minutes. This is the one the group uses.
INSERT INTO workspace.clinic_group.ai_matches
SELECT clinic, item_code, item_name, price, minutes, 'name, price and minutes', ai_classify(concat('Item: ', item_name, '. Price: $', price, '. Time booked: ', minutes, ' minutes.'),
 '["New patient visit", "Follow-up visit", "Walk-in visit", "Virtual visit", "Annual physical", "Well-baby visit", "Flu shot", "COVID-19 shot", "Childhood vaccination", "Travel vaccination", "Travel health consultation", "Blood draw", "Urine test", "Throat swab", "Heart tracing (ECG)", "Breathing test", "Ultrasound", "X-ray", "Blood pressure check", "Diabetes review", "Ear wax removal", "Wart treatment", "Mole removal", "Stitches", "Stitch removal", "Wound care", "Joint injection", "Allergy test", "Physiotherapy, first visit", "Physiotherapy, follow-up", "Massage, 30 minutes", "Massage, 60 minutes", "Chiropractic treatment", "Custom orthotics", "Counselling", "Dietitian visit", "Foot care", "Prescription renewal", "Form or note", "Missed appointment fee"]',
 map('version', '2.1', 'enableConfidenceScores', 'true', 'instructions', 'An item from a health clinic''s price list, written in the clinic''s own shorthand. It may be abbreviated, cut short or misspelled. Choose the service it stands for.')), current_timestamp()
FROM workspace.clinic_group.items WHERE clinic <= 40;

CREATE OR REPLACE VIEW workspace.clinic_group.ai_scored COMMENT 'The AI''s answers beside the books' AS
SELECT m.clinic, m.item_code, m.item_name, m.price, m.minutes, m.saw, m.answer:response[0].value::STRING AS ai_said, m.answer:response[0].confidence_score::DOUBLE AS sure,
  b.service_name AS right_answer, m.answer:response[0].value::STRING = b.service_name AS ok
FROM workspace.clinic_group.ai_matches m JOIN workspace.clinic_group.book_items b ON b.clinic = m.clinic AND ltrim('0', b.code) = m.item_code;

-- How each cut-off does on clinics 1 to 10 (to choose it) and 11 to 40 (to test it). 0.62 was chosen.
SELECT IF(clinic <= 10, 'choose', 'test') AS part, cut / 100 AS cut_off, count(*) AS items, count_if(sure >= cut / 100) AS accepted, count_if(sure >= cut / 100 AND NOT ok) AS wrong
FROM workspace.clinic_group.ai_scored, (SELECT explode(sequence(40, 95)) AS cut) WHERE saw = 'name, price and minutes' AND clinic <= 40 GROUP BY ALL ORDER BY part, cut_off;

-- Above the cut-off, take the AI's answer. Below it, a person decides (here, the answer key).
CREATE OR REPLACE TABLE workspace.clinic_group.service_map COMMENT 'Which shared service each clinic item stands for, and who decided' AS
SELECT clinic, item_code, item_name, IF(coalesce(sure, 0) >= 0.62, ai_said, right_answer) AS service, IF(coalesce(sure, 0) >= 0.62, 'AI', 'Person') AS decided_by, sure
FROM workspace.clinic_group.ai_scored WHERE saw = 'name, price and minutes' AND clinic <= 40;

CREATE OR REPLACE MATERIALIZED VIEW workspace.clinic_group.billing
COMMENT 'Every billing line with its person and shared service. Clinic numbers come from here.'
AS SELECT l.clinic, l.line_id, p.person, l.day, coalesce(m.service, 'Waiting for a person') AS service, l.seen, l.voided, IF(l.seen AND NOT l.voided, l.amount, 0) AS revenue
FROM workspace.clinic_group.lines l JOIN workspace.clinic_group.people p USING (clinic, patient_file) LEFT JOIN workspace.clinic_group.service_map m USING (clinic, item_code);
