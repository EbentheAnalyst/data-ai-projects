-- One row for each line in FEMA's files, exactly as delivered, with the file name and the line number.
-- Everything after this step can point back to a line in a file.
CREATE OR REPLACE TABLE workspace.answer_trace.claims_raw AS
SELECT _metadata.file_name AS source_file, pos + 1 AS source_line, record
FROM read_files('/Volumes/workspace/answer_trace/fema_files/', format => 'text', wholeText => true)
LATERAL VIEW posexplode(split(value, '\n')) lines AS pos, record
WHERE trim(record) <> '';
