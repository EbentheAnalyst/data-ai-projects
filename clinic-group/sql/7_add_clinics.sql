-- 7. Two more clinics. Upload the files of clinics 41 and 42 to the landing volume first.
REFRESH STREAMING TABLE workspace.clinic_group.visits_raw;
REFRESH STREAMING TABLE workspace.clinic_group.patients_raw;
REFRESH STREAMING TABLE workspace.clinic_group.prices_raw;

-- What does each column of the new system hold? The AI proposes, a person approves.
CREATE OR REPLACE TABLE workspace.clinic_group.column_guesses (system STRING, file STRING, column_name STRING, examples STRING, answer VARIANT, asked_at TIMESTAMP);
INSERT INTO workspace.clinic_group.column_guesses
WITH c AS (SELECT system, k AS column_name, array_join(slice(collect_set(v), 1, 6), ' ; ') AS examples
  FROM (SELECT system, explode(CAST(data AS MAP<STRING, STRING>)) AS (k, v) FROM workspace.clinic_group.visits_raw WHERE clinic = 42) GROUP BY system, k)
SELECT system, 'visits', column_name, examples, ai_classify(concat('Column name: ', column_name, '. Example values: ', examples),
 '{"Line number": "A running number for each row of the bill", "Booking number": "The appointment or visit booking the row belongs to", "Invoice number": "The bill or receipt the row belongs to", "Patient file number": "The number of the patient''s file or chart", "Date": "The day of the visit", "Item code": "The code of the service or item on the price list", "Outcome": "Whether the patient came, missed or cancelled", "Amount": "What was charged", "Discount": "Money taken off the price", "Void flag": "Whether the row was cancelled or reversed after billing"}',
 map('version', '2.1', 'enableConfidenceScores', 'true', 'instructions', 'A column in a health clinic''s billing file. Choose what the column holds.')), current_timestamp()
FROM c;
-- The patient and price files were read the same way, with labels that suit them.

-- The approved answers, plus the tax rate and the date format, become one row. Nothing else is written for the new system.
INSERT INTO workspace.clinic_group.systems VALUES
('E', 'dd-MMM-yyyy', array('Attended'), 'Reversed', false, 0.05, 'Ref', 'Encounter', 'Bill', 'MRN', 'SvcDay', 'Act', 'Disposition', 'ChargeIncTax', NULL, 'Posting',
 'MRN', 'Forename', 'Family', NULL, 'Born', 'Mobile', 'Act', 'ActLabel', 'StdCharge', 'Slot');

REFRESH MATERIALIZED VIEW workspace.clinic_group.items;
REFRESH MATERIALIZED VIEW workspace.clinic_group.lines;
REFRESH MATERIALIZED VIEW workspace.clinic_group.patient_files;
REFRESH MATERIALIZED VIEW workspace.clinic_group.people;

INSERT INTO workspace.clinic_group.ai_matches
SELECT clinic, item_code, item_name, price, minutes, 'name, price and minutes', ai_classify(concat('Item: ', item_name, '. Price: $', price, '. Time booked: ', minutes, ' minutes.'),
 '["New patient visit", "Follow-up visit", "Walk-in visit", "Virtual visit", "Annual physical", "Well-baby visit", "Flu shot", "COVID-19 shot", "Childhood vaccination", "Travel vaccination", "Travel health consultation", "Blood draw", "Urine test", "Throat swab", "Heart tracing (ECG)", "Breathing test", "Ultrasound", "X-ray", "Blood pressure check", "Diabetes review", "Ear wax removal", "Wart treatment", "Mole removal", "Stitches", "Stitch removal", "Wound care", "Joint injection", "Allergy test", "Physiotherapy, first visit", "Physiotherapy, follow-up", "Massage, 30 minutes", "Massage, 60 minutes", "Chiropractic treatment", "Custom orthotics", "Counselling", "Dietitian visit", "Foot care", "Prescription renewal", "Form or note", "Missed appointment fee"]',
 map('version', '2.1', 'enableConfidenceScores', 'true', 'instructions', 'An item from a health clinic''s price list, written in the clinic''s own shorthand. It may be abbreviated, cut short or misspelled. Choose the service it stands for.')), current_timestamp()
FROM workspace.clinic_group.items WHERE clinic IN (41, 42);

INSERT INTO workspace.clinic_group.service_map (clinic, item_code, item_name, service, sure, decided_by)
SELECT clinic, item_code, item_name, IF(sure >= 0.62, ai_said, right_answer), sure, IF(sure >= 0.62, 'AI', 'Person')
FROM workspace.clinic_group.ai_scored WHERE clinic IN (41, 42) AND saw = 'name, price and minutes';

REFRESH MATERIALIZED VIEW workspace.clinic_group.billing;
