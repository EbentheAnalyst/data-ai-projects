# Databricks notebook source
# COMMAND ----------
# Import needed modules (datetime for timestamp handling)
from datetime import datetime

# COMMAND ----------
# ----------------------------------------------------------------------
# Define constants and helper variables
# ----------------------------------------------------------------------
# End-of-time sentinel used to close open‑ended rows
end_of_time = "9999-12-31 23:59:59.9999999"

# COMMAND ----------
# ----------------------------------------------------------------------
# Capture the latest version timestamp for tables that will be modified.
# This allows a rollback using RESTORE TABLE ... AS OF <timestamp> if
# an error occurs.
# ----------------------------------------------------------------------
def get_latest_timestamp(table_name: str) -> str | None:
    """
    Return the timestamp of the most recent commit for a Delta table.
    If the table has no history, return None.
    """
    try:
        hist = spark.sql(f"DESCRIBE HISTORY `{table_name}` LIMIT 1").collect()
        if hist:
            return hist[0]["timestamp"]
    except Exception:
        # Table might not exist or history not available
        return None
    return None

# COMMAND ----------
# Timestamps for potential rollback
ts_stock_item = get_latest_timestamp("Dimension.Stock Item")
ts_lineage = get_latest_timestamp("Integration.Lineage")
ts_etl_cutoff = get_latest_timestamp("Integration.ETL Cutoff")

# COMMAND ----------
# ----------------------------------------------------------------------
# Begin the migration logic.
# Databricks does not support explicit transactions, so we simulate
# transactional behaviour with a try/except block and restore the
# tables to their previous versions in the except clause.
# ----------------------------------------------------------------------
try:
    # ------------------------------------------------------------------
    # Step 1: Determine the LineageKey to use for this load.
    # In T‑SQL the key is taken from the most recent row in
    # Integration.Lineage where the Table Name is 'Stock Item' and the
    # Data Load Completed column is NULL.
    # ------------------------------------------------------------------
    lineage_key_df = spark.sql("""
        SELECT `Lineage Key` FROM Integration.Lineage
        WHERE `Table Name` = 'Stock Item' AND `Data Load Completed` IS NULL
        ORDER BY `Lineage Key` DESC
        LIMIT 1
    """)
    # Collect the single value into a Python variable
    lineage_key_row = lineage_key_df.first()
    if lineage_key_row is None:
        raise ValueError("No pending lineage record found for 'Stock Item'.")
    lineage_key = lineage_key_row["Lineage Key"]

    # ------------------------------------------------------------------
    # Step 2: Identify rows in the dimension that need to be closed off.
    # The CTE `RowsToCloseOff` computes, for each WWI Stock Item ID,
    # the earliest Valid From date that appears in the staging table.
    # ------------------------------------------------------------------
    rows_to_close_off_view = """
        SELECT
            s.`WWI Stock Item ID`,
            MIN(s.`Valid From`) AS `Valid From`
        FROM Integration.StockItem_Staging AS s
        GROUP BY s.`WWI Stock Item ID`
    """
    spark.sql(f"CREATE OR REPLACE TEMP VIEW RowsToCloseOff AS {rows_to_close_off_view}")

    # ------------------------------------------------------------------
    # Step 3: Close off existing dimension rows that are still open
    # (Valid To = end_of_time) by setting Valid To to the earliest
    # Valid From from the staging data.
    # Databricks does not allow a direct UPDATE ... FROM join, so we
    # use MERGE to achieve the same effect.
    # ------------------------------------------------------------------
    spark.sql(f"""
        MERGE INTO `Dimension`.`Stock Item` AS target
        USING RowsToCloseOff AS source
        ON target.`WWI Stock Item ID` = source.`WWI Stock Item ID`
           AND target.`Valid To` = CAST('{end_of_time}' AS TIMESTAMP)
        WHEN MATCHED THEN
            UPDATE SET target.`Valid To` = source.`Valid From`
    """)

    # ------------------------------------------------------------------
    # Step 4: Insert the new staged rows into the dimension table,
    # attaching the calculated LineageKey.
    # ------------------------------------------------------------------
    spark.sql(f"""
        INSERT INTO `Dimension`.`Stock Item` (
            `WWI Stock Item ID`,
            `Stock Item`,
            `Color`,
            `Selling Package`,
            `Buying Package`,
            `Brand`,
            `Size`,
            `Lead Time Days`,
            `Quantity Per Outer`,
            `Is Chiller Stock`,
            `Barcode`,
            `Tax Rate`,
            `Unit Price`,
            `Recommended Retail Price`,
            `Typical Weight Per Unit`,
            `Photo`,
            `Valid From`,
            `Valid To`,
            `Lineage Key`
        )
        SELECT
            `WWI Stock Item ID`,
            `Stock Item`,
            `Color`,
            `Selling Package`,
            `Buying Package`,
            `Brand`,
            `Size`,
            `Lead Time Days`,
            `Quantity Per Outer`,
            `Is Chiller Stock`,
            `Barcode`,
            `Tax Rate`,
            `Unit Price`,
            `Recommended Retail Price`,
            `Typical Weight Per Unit`,
            `Photo`,
            `Valid From`,
            `Valid To`,
            {lineage_key} AS `Lineage Key`
        FROM Integration.StockItem_Staging
    """)

    # ------------------------------------------------------------------
    # Step 5: Mark the lineage record as completed and successful.
    # SYSDATETIME() -> current_timestamp()
    # ------------------------------------------------------------------
    spark.sql(f"""
        UPDATE Integration.Lineage
        SET `Data Load Completed` = current_timestamp(),
            `Was Successful` = 1
        WHERE `Lineage Key` = {lineage_key}
    """)

    # ------------------------------------------------------------------
    # Step 6: Propagate the cutoff time to the ETL Cutoff table.
    # The original T‑SQL uses a correlated UPDATE with a sub‑select.
    # In Databricks we can achieve the same with a MERGE or by using
    # a temporary view for the source value.
    # ------------------------------------------------------------------
    # Create a temporary view containing the cutoff time from the
    # lineage record we just updated.
    spark.sql(f"""
        CREATE OR REPLACE TEMP VIEW LineageCutoff AS
        SELECT `Source System Cutoff Time` AS cutoff_time
        FROM Integration.Lineage
        WHERE `Lineage Key` = {lineage_key}
        LIMIT 1
    """)

    # Apply the cutoff time to Integration.ETL Cutoff rows where the
    # Table Name matches 'Stock Item'.
    spark.sql(f"""
        MERGE INTO Integration.`ETL Cutoff` AS target
        USING LineageCutoff AS source
        ON target.`Table Name` = 'Stock Item'
        WHEN MATCHED THEN
            UPDATE SET target.`Cutoff Time` = source.cutoff_time
    """)

    # Clean up temporary views
    spark.sql("DROP VIEW IF EXISTS RowsToCloseOff")
    spark.sql("DROP VIEW IF EXISTS LineageCutoff")

    # ------------------------------------------------------------------
    # End of migration logic – if we reach this point, the operation
    # succeeded. Optionally, you could return a status code or display
    # a summary DataFrame.
    # ------------------------------------------------------------------
    print(f"Migration completed successfully. LineageKey = {lineage_key}")

except Exception as e:
    # ------------------------------------------------------------------
    # Rollback: restore each table to the version captured before the
    # operation began (if a timestamp was obtained).
    # ------------------------------------------------------------------
    print(f"Error occurred: {e}. Initiating rollback...")

    if ts_stock_item:
        spark.sql(f"RESTORE TABLE `Dimension`.`Stock Item` TO TIMESTAMP AS OF '{ts_stock_item}'")
        print("Restored Dimension.Stock Item to previous version.")
    if ts_lineage:
        spark.sql(f"RESTORE TABLE Integration.Lineage TO TIMESTAMP AS OF '{ts_lineage}'")
        print("Restored Integration.Lineage to previous version.")
    if ts_etl_cutoff:
        spark.sql(f"RESTORE TABLE Integration.`ETL Cutoff` TO TIMESTAMP AS OF '{ts_etl_cutoff}'")
        print("Restored Integration.ETL Cutoff to previous version.")

    # Re‑raise the exception so that the notebook fails visibly
    raise

# COMMAND ----------
# ----------------------------------------------------------------------
# Optional: Show a sample of the updated dimension table for verification
# ----------------------------------------------------------------------
display(spark.sql("SELECT * FROM `Dimension`.`Stock Item` WHERE `Lineage Key` = " + str(lineage_key) + " LIMIT 10"))