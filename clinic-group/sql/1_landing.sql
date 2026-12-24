-- 1. Land every clinic's files as they came. Each row is kept whole, whatever its columns are called,
-- so a clinic with an unknown system needs no new table. A streaming table reads only files it hasn't seen.
CREATE OR REFRESH STREAMING TABLE workspace.clinic_group.visits_raw
COMMENT 'Billing lines, as each clinic sent them'
AS SELECT int(substr(_metadata.file_name, 8, 2)) AS clinic, substr(_metadata.file_name, 11, 1) AS system, data, _metadata.file_name AS source_file
FROM STREAM read_files('/Volumes/workspace/clinic_group/landing/visits/', format => 'csv', header => true, singleVariantColumn => 'data');

CREATE OR REFRESH STREAMING TABLE workspace.clinic_group.patients_raw
COMMENT 'Patient files, as each clinic sent them'
AS SELECT int(substr(_metadata.file_name, 8, 2)) AS clinic, substr(_metadata.file_name, 11, 1) AS system, data, _metadata.file_name AS source_file
FROM STREAM read_files('/Volumes/workspace/clinic_group/landing/patients/', format => 'csv', header => true, singleVariantColumn => 'data');

CREATE OR REFRESH STREAMING TABLE workspace.clinic_group.prices_raw
COMMENT 'Price lists, as each clinic sent them'
AS SELECT int(substr(_metadata.file_name, 8, 2)) AS clinic, substr(_metadata.file_name, 11, 1) AS system, data, _metadata.file_name AS source_file
FROM STREAM read_files('/Volumes/workspace/clinic_group/landing/prices/', format => 'csv', header => true, singleVariantColumn => 'data');
