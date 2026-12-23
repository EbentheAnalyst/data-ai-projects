-- 10. The run record: what Databricks logged while this project ran. Change the date to the day of your own run.
-- results/run_record.json holds selected entries from this list, shortened.
SELECT start_time, total_duration_ms, execution_status, statement_text, error_message
FROM system.query.history
WHERE start_time >= '2026-12-23' AND statement_text ILIKE '%sap_move%' AND statement_text NOT ILIKE '%system.query%'
ORDER BY start_time;
