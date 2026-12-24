-- 2. What each system calls things. One row for each system. This is the only place where the systems differ.
CREATE OR REPLACE TABLE workspace.clinic_group.systems (
  system STRING, date_format STRING COMMENT 'How it writes a date', seen_codes ARRAY<STRING> COMMENT 'Codes that mean the patient was seen',
  void_code STRING COMMENT 'The code on a voided line', in_cents BOOLEAN COMMENT 'Amounts are in cents', tax_rate DECIMAL(4,3) COMMENT 'Tax already inside the amounts',
  line_col STRING, booking_col STRING, invoice_col STRING, file_col STRING, day_col STRING, item_col STRING, status_col STRING, amount_col STRING, discount_col STRING, void_col STRING,
  p_file_col STRING, p_first_col STRING, p_last_col STRING, p_full_col STRING, p_born_col STRING, p_phone_col STRING,
  i_code_col STRING, i_name_col STRING, i_price_col STRING, i_minutes_col STRING)
COMMENT 'What each clinic system calls things. A new system is one new row.';

INSERT INTO workspace.clinic_group.systems VALUES
('A', 'yyyy-MM-dd', array('COMP'), 'Y', false, 0, 'line_id', 'appt_id', 'invoice_id', 'patient_no', 'visit_date', 'item_code', 'status', 'amount', NULL, 'is_void',
 'patient_no', 'first_name', 'last_name', NULL, 'birth_date', 'phone', 'item_code', 'description', 'price', 'minutes'),
('B', 'dd/MM/yyyy', array('3'), '1', true, 0.05, 'LN', 'APPTNO', 'INVNO', 'PTID', 'SVCDT', 'PROC', 'STAT', 'AMT_CENTS', NULL, 'VOIDED',
 'PTID', NULL, NULL, 'PTNAME', 'DOB', 'TEL', 'PROC', 'DESCR', 'FEE_CENTS', 'MINS'),
('C', 'MM/dd/yyyy', array('Arrived', 'Done'), 'VOID', false, 0, 'Row', 'Booking', 'Receipt', 'ChartID', 'Date', 'Item', 'Outcome', 'Price', 'Discount', 'Flag',
 'ChartID', NULL, NULL, 'Full Name', 'Birthday', 'Contact Number', 'Item', 'Item Name', 'List Price', 'Duration'),
('D', 'yyyyMMdd', array('F'), 'R', false, 0, 'SEQ', 'APPT', 'INV', 'FILE_NO', 'DT', 'SVC', 'ST', 'AMT', NULL, 'TYP',
 'FILE_NO', 'GIVEN', 'SURNAME', NULL, 'BIRTH', 'PH1', 'SVC', 'TXT', 'FEE', 'DUR');
