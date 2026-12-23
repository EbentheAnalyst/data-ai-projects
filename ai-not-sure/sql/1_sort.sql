-- Sends each complaint to a team and asks how sure the AI is. Runs once per complaint; the answer is saved.
CREATE TABLE IF NOT EXISTS not_sure.answers (complaint_id STRING, part STRING, run STRING, answer VARIANT);

INSERT INTO not_sure.answers
SELECT complaint_id, part, 'score', ai_classify(story, '{
  "debt_collection": "A debt collector, or attempts to collect a debt",
  "bank_account": "Checking account, savings account or CD",
  "credit_card": "Credit card or store card",
  "money_transfer": "Money transfer, payment app, digital wallet or virtual currency",
  "mortgage": "Mortgage, home equity loan or line of credit",
  "vehicle_loan": "Vehicle loan or lease",
  "credit_report": "A credit bureau or another company that sells reports about people",
  "personal_loan": "Personal loan, payday loan, title loan or cash advance",
  "student_loan": "Student loan",
  "prepaid_card": "Prepaid card, gift card, payroll card or government benefit card",
  "debt_help": "Debt settlement, credit repair or other debt relief service"
}', map('version', '2.1', 'enableConfidenceScores', 'true',
        'instructions', 'A customer complaint about a financial company. Choose the product or service the complaint is about. If a lender, card company or debt collector sent wrong information to a credit bureau, choose the lender''s product or debt_collection, not credit_report.'))
FROM not_sure.complaints
WHERE part IN ('setting', 'checking');
