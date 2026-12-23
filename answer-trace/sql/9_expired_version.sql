-- What it looks like when the old version can no longer be read. A one-row table with a retention of one second stands in for seven days.
CREATE OR REPLACE TABLE workspace.answer_trace.expiry_demo AS SELECT 1 AS claim_id, 100.00 AS paid;
UPDATE workspace.answer_trace.expiry_demo SET paid = 120.00;
SELECT * FROM workspace.answer_trace.expiry_demo VERSION AS OF 0;  -- works: 100.00
ALTER TABLE workspace.answer_trace.expiry_demo SET TBLPROPERTIES ('delta.deletedFileRetentionDuration' = 'interval 1 second');
SELECT * FROM workspace.answer_trace.expiry_demo VERSION AS OF 0;
-- fails: DELTA_UNSUPPORTED_TIME_TRAVEL_BEYOND_DELETED_FILE_RETENTION_DURATION
