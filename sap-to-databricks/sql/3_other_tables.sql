-- 3. The tables that were copied once.
CREATE OR REPLACE TABLE workspace.sap_move.t001 AS SELECT * EXCEPT (_rescued_data) FROM read_files('/Volumes/workspace/sap_move/landing/t001/', format => 'csv', header => true, inferColumnTypes => false);
CREATE OR REPLACE TABLE workspace.sap_move.kna1 AS SELECT * EXCEPT (_rescued_data) FROM read_files('/Volumes/workspace/sap_move/landing/kna1/', format => 'csv', header => true, inferColumnTypes => false);
CREATE OR REPLACE TABLE workspace.sap_move.makt AS SELECT * EXCEPT (_rescued_data) FROM read_files('/Volumes/workspace/sap_move/landing/makt/', format => 'csv', header => true, inferColumnTypes => false);
CREATE OR REPLACE TABLE workspace.sap_move.tcurx AS SELECT * EXCEPT (_rescued_data) FROM read_files('/Volumes/workspace/sap_move/landing/tcurx/', format => 'csv', header => true, inferColumnTypes => false);
CREATE OR REPLACE TABLE workspace.sap_move.tcurr AS SELECT * EXCEPT (_rescued_data) FROM read_files('/Volumes/workspace/sap_move/landing/tcurr/', format => 'csv', header => true, inferColumnTypes => false);
CREATE OR REPLACE TABLE workspace.sap_move.tcurf AS SELECT * EXCEPT (_rescued_data) FROM read_files('/Volumes/workspace/sap_move/landing/tcurf/', format => 'csv', header => true, inferColumnTypes => false);
CREATE OR REPLACE TABLE workspace.sap_move.bkpf AS SELECT * EXCEPT (_rescued_data) FROM read_files('/Volumes/workspace/sap_move/landing/bkpf/', format => 'csv', header => true, inferColumnTypes => false);
CREATE OR REPLACE TABLE workspace.sap_move.bseg AS SELECT * EXCEPT (_rescued_data) FROM read_files('/Volumes/workspace/sap_move/landing/bseg/', format => 'csv', header => true, inferColumnTypes => false);
