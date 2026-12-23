# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: import necessary modules (Databricks provides SparkSession)
# ------------------------------------------------------------
from pyspark.sql import functions as F

# COMMAND ----------
# ------------------------------------------------------------
# Retrieve the LineageKey to be used for this ETL run
# ------------------------------------------------------------
# The original T‑SQL selects the most recent Lineage entry for the 'Order' table
# where the load has not yet completed.
lineage_df = spark.sql("""
SELECT `Lineage Key`
FROM Integration.Lineage
WHERE `Table Name` = 'Order' AND `Data Load Completed` IS NULL
ORDER BY `Lineage Key` DESC
LIMIT 1
""")
if lineage_df.rdd.isEmpty():
    raise Exception("No pending lineage entry found for 'Order'.")
lineage_key = lineage_df.collect()[0]["Lineage Key"]

# COMMAND ----------
# ------------------------------------------------------------
# Capture timestamps for potential rollback of affected Delta tables
# ------------------------------------------------------------
# Databricks Delta tables keep a history; we record the latest version timestamp
# before making changes so that we can restore if something fails.
def get_latest_timestamp(table_name: str) -> str | None:
    try:
        hist = spark.sql(f"DESCRIBE HISTORY {table_name} LIMIT 1").collect()[0]
        return hist["timestamp"]
    except Exception:
        return None

# COMMAND ----------
staging_ts   = get_latest_timestamp("Integration.Order_Staging")
fact_ts      = get_latest_timestamp("Fact.Order")
lineage_ts   = get_latest_timestamp("Integration.Lineage")
etl_cutoff_ts = get_latest_timestamp("Integration.`ETL Cutoff`")

# COMMAND ----------
# ------------------------------------------------------------
# Begin ETL logic inside a try / except block to simulate a transaction
# ------------------------------------------------------------
try:
    # ----------------------------------------------------------------------
    # 1. Enrich the staging table with surrogate keys from dimension tables
    # ----------------------------------------------------------------------
    # Spark does not support UPDATE … FROM, so we use a MERGE statement
    # that joins the staging rows to dimension look‑ups and updates the
    # required key columns.  Scalar sub‑queries inside the SELECT are used
    # to mimic the TOP(1) logic from the original T‑SQL.
    spark.sql(f"""
    MERGE INTO Integration.Order_Staging AS target
    USING (
        SELECT
            o.`WWI Order ID`,
            COALESCE((
                SELECT c.`City Key`
                FROM `Dimension`.`City` c
                WHERE c.`WWI City ID` = o.`WWI City ID`
                  AND o.`Last Modified When` > c.`Valid From`
                  AND o.`Last Modified When` <= c.`Valid To`
                ORDER BY c.`Valid From` DESC
                LIMIT 1
            ), 0) AS `City Key`,
            COALESCE((
                SELECT c.`Customer Key`
                FROM `Dimension`.`Customer` c
                WHERE c.`WWI Customer ID` = o.`WWI Customer ID`
                  AND o.`Last Modified When` > c.`Valid From`
                  AND o.`Last Modified When` <= c.`Valid To`
                ORDER BY c.`Valid From` DESC
                LIMIT 1
            ), 0) AS `Customer Key`,
            COALESCE((
                SELECT si.`Stock Item Key`
                FROM `Dimension`.`Stock Item` si
                WHERE si.`WWI Stock Item ID` = o.`WWI Stock Item ID`
                  AND o.`Last Modified When` > si.`Valid From`
                  AND o.`Last Modified When` <= si.`Valid To`
                ORDER BY si.`Valid From` DESC
                LIMIT 1
            ), 0) AS `Stock Item Key`,
            COALESCE((
                SELECT e.`Employee Key`
                FROM `Dimension`.`Employee` e
                WHERE e.`WWI Employee ID` = o.`WWI Salesperson ID`
                  AND o.`Last Modified When` > e.`Valid From`
                  AND o.`Last Modified When` <= e.`Valid To`
                ORDER BY e.`Valid From` DESC
                LIMIT 1
            ), 0) AS `Salesperson Key`,
            COALESCE((
                SELECT e.`Employee Key`
                FROM `Dimension`.`Employee` e
                WHERE e.`WWI Employee ID` = o.`WWI Picker ID`
                  AND o.`Last Modified When` > e.`Valid From`
                  AND o.`Last Modified When` <= e.`Valid To`
                ORDER BY e.`Valid From` DESC
                LIMIT 1
            ), 0) AS `Picker Key`
        FROM Integration.Order_Staging o
    ) AS src
    ON target.`WWI Order ID` = src.`WWI Order ID`
    WHEN MATCHED THEN UPDATE SET
        target.`City Key`       = src.`City Key`,
        target.`Customer Key`   = src.`Customer Key`,
        target.`Stock Item Key`= src.`Stock Item Key`,
        target.`Salesperson Key`= src.`Salesperson Key`,
        target.`Picker Key`     = src.`Picker Key`
    """)
    
    # --------------------------------------------------------------
    # 2. Delete already‑loaded orders from the fact table
    # --------------------------------------------------------------
    spark.sql("""
    DELETE FROM Fact.`Order`
    WHERE `WWI Order ID` IN (
        SELECT `WWI Order ID`
        FROM Integration.Order_Staging
    )
    """)
    
    # --------------------------------------------------------------
    # 3. Insert the enriched staging rows into the fact table
    # --------------------------------------------------------------
    spark.sql(f"""
    INSERT INTO Fact.`Order` (
        `City Key`,
        `Customer Key`,
        `Stock Item Key`,
        `Order Date Key`,
        `Picked Date Key`,
        `Salesperson Key`,
        `Picker Key`,
        `WWI Order ID`,
        `WWI Backorder ID`,
        `Description`,
        Package,
        Quantity,
        `Unit Price`,
        `Tax Rate`,
        `Total Excluding Tax`,
        `Tax Amount`,
        `Total Including Tax`,
        `Lineage Key`
    )
    SELECT
        `City Key`,
        `Customer Key`,
        `Stock Item Key`,
        `Order Date Key`,
        `Picked Date Key`,
        `Salesperson Key`,
        `Picker Key`,
        `WWI Order ID`,
        `WWI Backorder ID`,
        `Description`,
        Package,
        Quantity,
        `Unit Price`,
        `Tax Rate`,
        `Total Excluding Tax`,
        `Tax Amount`,
        `Total Including Tax`,
        {lineage_key} AS `Lineage Key`
    FROM Integration.Order_Staging
    """)
    
    # --------------------------------------------------------------
    # 4. Mark the lineage entry as successfully completed
    # --------------------------------------------------------------
    spark.sql(f"""
    UPDATE Integration.Lineage
    SET `Data Load Completed` = current_timestamp(),
        `Was Successful` = 1
    WHERE `Lineage Key` = {lineage_key}
    """)
    
    # --------------------------------------------------------------
    # 5. Propagate the ETL cutoff time for the Order table
    # --------------------------------------------------------------
    spark.sql(f"""
    UPDATE Integration.`ETL Cutoff`
    SET `Cutoff Time` = (
        SELECT `Source System Cutoff Time`
        FROM Integration.Lineage
        WHERE `Lineage Key` = {lineage_key}
    )
    WHERE `Table Name` = 'Order'
    """)
    
    # If everything succeeded, the "transaction" is considered committed.
    
except Exception as e:
    # --------------------------------------------------------------
    # Rollback: restore each table to its state before the ETL began.
    # --------------------------------------------------------------
    # Note: RESTORE works on Delta tables only.  If any of the
    # tables are not Delta, this step would need an alternative.
    if staging_ts:
        spark.sql(f"RESTORE TABLE Integration.Order_Staging TO TIMESTAMP AS OF '{staging_ts}'")
    if fact_ts:
        spark.sql(f"RESTORE TABLE Fact.`Order` TO TIMESTAMP AS OF '{fact_ts}'")
    if lineage_ts:
        spark.sql(f"RESTORE TABLE Integration.Lineage TO TIMESTAMP AS OF '{lineage_ts}'")
    if etl_cutoff_ts:
        spark.sql(f"RESTORE TABLE Integration.`ETL Cutoff` TO TIMESTAMP AS OF '{etl_cutoff_ts}'")
    
    # Re‑raise the exception after attempting rollback
    raise e

# COMMAND ----------
# ------------------------------------------------------------
# Optional: display a summary of the loaded orders for verification
# ------------------------------------------------------------
display(
    spark.sql(f"""
    SELECT *
    FROM Fact.`Order`
    WHERE `Lineage Key` = {lineage_key}
    ORDER BY `Order Date Key` DESC
    LIMIT 10
    """)
)