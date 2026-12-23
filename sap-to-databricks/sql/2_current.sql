-- 2. Apply the changes. AUTO CDC keeps the newest version of each row, even when the files arrive out of order.
CREATE OR REFRESH STREAMING TABLE workspace.sap_move.vbak
FLOW AUTO CDC FROM STREAM(workspace.sap_move.vbak_raw)
KEYS (MANDT, VBELN)
APPLY AS DELETE WHEN CHANGE_TYPE = 'D'
SEQUENCE BY CHANGE_SEQ
COLUMNS * EXCEPT (CHANGE_TYPE, CHANGE_SEQ, source_file)
STORED AS SCD TYPE 1;

CREATE OR REFRESH STREAMING TABLE workspace.sap_move.vbap
FLOW AUTO CDC FROM STREAM(workspace.sap_move.vbap_raw)
KEYS (MANDT, VBELN, POSNR)
APPLY AS DELETE WHEN CHANGE_TYPE = 'D'
SEQUENCE BY CHANGE_SEQ
COLUMNS * EXCEPT (CHANGE_TYPE, CHANGE_SEQ, source_file)
STORED AS SCD TYPE 1;
