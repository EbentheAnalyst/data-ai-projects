-- 5. The answer key: what really happened. Used only for scoring, and to stand in for the person who decides.
CREATE OR REPLACE TABLE workspace.clinic_group.book_lines AS SELECT * FROM read_files('/Volumes/workspace/clinic_group/books/lines.csv', format => 'csv', header => true,
  schema => 'clinic INT, line_id STRING, person INT, day DATE, service STRING, seen INT, voided INT, revenue_cents BIGINT');
CREATE OR REPLACE TABLE workspace.clinic_group.book_files AS SELECT * FROM read_files('/Volumes/workspace/clinic_group/books/files.csv', format => 'csv', header => true,
  schema => 'clinic INT, patient_file STRING, person INT');
CREATE OR REPLACE TABLE workspace.clinic_group.book_items AS SELECT p.*, s.name AS service_name
FROM read_files('/Volumes/workspace/clinic_group/books/price_lists.csv', format => 'csv', header => true, schema => 'clinic INT, code STRING, name STRING, service STRING') p
JOIN read_files('/Volumes/workspace/clinic_group/books/services.csv', format => 'csv', header => true, schema => 'service STRING, name STRING') s USING (service);
