-- 1. Land the files exactly as they came: every column as text, plus the name of the file.
-- A streaming table picks up only files it hasn't seen, so the later change files need no new code.
CREATE OR REFRESH STREAMING TABLE workspace.sap_move.vbak_raw
COMMENT 'SAP sales order headers, as delivered'
AS SELECT *, _metadata.file_name AS source_file
FROM STREAM read_files('/Volumes/workspace/sap_move/landing/vbak/', format => 'csv', header => true, inferColumnTypes => false,
  schema => 'MANDT STRING, VBELN STRING, ERDAT STRING, AUDAT STRING, VBTYP STRING, AUART STRING, BUKRS_VF STRING, WAERK STRING, KUNNR STRING, CHANGE_TYPE STRING, CHANGE_SEQ BIGINT');

CREATE OR REFRESH STREAMING TABLE workspace.sap_move.vbap_raw
COMMENT 'SAP sales order lines, as delivered'
AS SELECT *, _metadata.file_name AS source_file
FROM STREAM read_files('/Volumes/workspace/sap_move/landing/vbap/', format => 'csv', header => true, inferColumnTypes => false,
  schema => 'MANDT STRING, VBELN STRING, POSNR STRING, MATNR STRING, ABGRU STRING, KWMENG STRING, VRKME STRING, NETWR STRING, WAERK STRING, CHANGE_TYPE STRING, CHANGE_SEQ BIGINT');
