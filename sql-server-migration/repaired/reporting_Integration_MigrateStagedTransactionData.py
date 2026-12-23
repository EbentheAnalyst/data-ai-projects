# Databricks notebook source
# COMMAND ----------
# ----------------------------------------------
# Setup: import modules and define widgets (if any)
# ----------------------------------------------
# Databricks provides a Spark session as `spark`; no need to create one.
# This procedure does not take external parameters, but we will retrieve the
# lineage key from the Integration.Lineage table inside the code.

# ----------------------------------------------
# Step 1: Retrieve the current LineageKey for the Transaction load
# ----------------------------------------------
lineage_df = spark.sql("""
SELECT `Lineage Key`
FROM Integration.Lineage
WHERE `Table Name` = 'Transaction' AND `Data Load Completed` IS NULL
ORDER BY `Lineage Key` DESC
LIMIT 1
""")

# COMMAND ----------
if lineage_df.isEmpty():
    # No pending lineage record – abort the notebook
    print("No pending lineage record found for Transaction.")
    dbutils.notebook.exit("No work to do.")
else:
    lineage_key = lineage_df.collect()[0]["Lineage Key"]
    print(f"Processing LineageKey = {lineage_key}")

# COMMAND ----------
# ----------------------------------------------
# Step 2: Capture timestamps for potential rollback
# ----------------------------------------------
def get_latest_timestamp(table_name: str):
    """Return the timestamp of the most recent version of a Delta table."""
    try:
        hist = spark.sql(f"DESCRIBE HISTORY {table_name} LIMIT 1").collect()[0]
        return hist["timestamp"]
    except Exception:
        return None

# COMMAND ----------
ts_staging = get_latest_timestamp("Integration.Transaction_Staging")
ts_fact = get_latest_timestamp("Fact.Transaction")
ts_lineage = get_latest_timestamp("Integration.Lineage")
ts_etl = get_latest_timestamp("Integration.ETL_Cutoff")

# COMMAND ----------
# ----------------------------------------------
# Step 3: Perform the data migration inside a try/except block
# ----------------------------------------------
try:
    # ------------------------------------------------------------------
    # 3A: Update foreign‑key columns in the staging table.
    # ------------------------------------------------------------------
    spark.sql("""
    MERGE INTO Integration.Transaction_Staging AS target
    USING (
        SELECT s.`Transaction Staging Key`,
            COALESCE(MIN_BY(d0.`Customer Key`, STRUCT(d0.`Valid From`, d0.`Customer Key`)), 0) AS k0,
            COALESCE(MIN_BY(d1.`Customer Key`, STRUCT(d1.`Valid From`, d1.`Customer Key`)), 0) AS k1,
            COALESCE(MIN_BY(d2.`Supplier Key`, STRUCT(d2.`Valid From`, d2.`Supplier Key`)), 0) AS k2,
            COALESCE(MIN_BY(d3.`Transaction Type Key`, STRUCT(d3.`Valid From`, d3.`Transaction Type Key`)), 0) AS k3,
            COALESCE(MIN_BY(d4.`Payment Method Key`, STRUCT(d4.`Valid From`, d4.`Payment Method Key`)), 0) AS k4
        FROM Integration.Transaction_Staging AS s
        LEFT JOIN Dimension.Customer AS d0 ON d0.`WWI Customer ID` = s.`WWI Customer ID` AND s.`Last Modified When` > d0.`Valid From` AND s.`Last Modified When` <= d0.`Valid To`
        LEFT JOIN Dimension.Customer AS d1 ON d1.`WWI Customer ID` = s.`WWI Bill To Customer ID` AND s.`Last Modified When` > d1.`Valid From` AND s.`Last Modified When` <= d1.`Valid To`
        LEFT JOIN Dimension.Supplier AS d2 ON d2.`WWI Supplier ID` = s.`WWI Supplier ID` AND s.`Last Modified When` > d2.`Valid From` AND s.`Last Modified When` <= d2.`Valid To`
        LEFT JOIN Dimension.Transaction_Type AS d3 ON d3.`WWI Transaction Type ID` = s.`WWI Transaction Type ID` AND s.`Last Modified When` > d3.`Valid From` AND s.`Last Modified When` <= d3.`Valid To`
        LEFT JOIN Dimension.Payment_Method AS d4 ON d4.`WWI Payment Method ID` = s.`WWI Payment Method ID` AND s.`Last Modified When` > d4.`Valid From` AND s.`Last Modified When` <= d4.`Valid To`
        GROUP BY s.`Transaction Staging Key`
    ) AS src
    ON target.`Transaction Staging Key` = src.`Transaction Staging Key`
    WHEN MATCHED THEN UPDATE SET
        target.`Customer Key` = src.k0,
        target.`Bill To Customer Key` = src.k1,
        target.`Supplier Key` = src.k2,
        target.`Transaction Type Key` = src.k3,
        target.`Payment Method Key` = src.k4
    """)

    # ------------------------------------------------------------------
    # 3B: Insert enriched rows into the Fact.Transaction table.
    # ------------------------------------------------------------------
    spark.sql(f"""
    INSERT INTO Fact.`Transaction` (
        `Date Key`,
        `Customer Key`,
        `Bill To Customer Key`,
        `Supplier Key`,
        `Transaction Type Key`,
        `Payment Method Key`,
        `WWI Customer Transaction ID`,
        `WWI Supplier Transaction ID`,
        `WWI Invoice ID`,
        `WWI Purchase Order ID`,
        `Supplier Invoice Number`,
        `Total Excluding Tax`,
        `Tax Amount`,
        `Total Including Tax`,
        `Outstanding Balance`,
        `Is Finalized`,
        `Lineage Key`
    )
    SELECT
        `Date Key`,
        `Customer Key`,
        `Bill To Customer Key`,
        `Supplier Key`,
        `Transaction Type Key`,
        `Payment Method Key`,
        `WWI Customer Transaction ID`,
        `WWI Supplier Transaction ID`,
        `WWI Invoice ID`,
        `WWI Purchase Order ID`,
        `Supplier Invoice Number`,
        `Total Excluding Tax`,
        `Tax Amount`,
        `Total Including Tax`,
        `Outstanding Balance`,
        `Is Finalized`,
        {lineage_key}
    FROM Integration.Transaction_Staging
    """)

    # ------------------------------------------------------------------
    # 3C: Mark the lineage record as completed and successful.
    # ------------------------------------------------------------------
    spark.sql(f"""
    UPDATE Integration.Lineage
    SET `Data Load Completed` = current_timestamp(),
        `Was Successful` = 1
    WHERE `Lineage Key` = {lineage_key}
    """)

    # ------------------------------------------------------------------
    # 3D: Update the ETL Cutoff table with the source system cutoff time.
    # ------------------------------------------------------------------
    spark.sql(f"""
    UPDATE Integration.ETL_Cutoff
    SET `Cutoff Time` = (
        SELECT `Source System Cutoff Time`
        FROM Integration.Lineage
        WHERE `Lineage Key` = {lineage_key}
    )
    WHERE `Table Name` = 'Transaction'
    """)

except Exception as e:
    # ----------------------------------------------
    # Step 4: Rollback any changes using Delta table RESTORE.
    # ----------------------------------------------
    print("An error occurred during migration; attempting rollback.")
    if ts_staging:
        spark.sql(f"RESTORE TABLE Integration.Transaction_Staging TO TIMESTAMP AS OF '{ts_staging}'")
    if ts_fact:
        spark.sql(f"RESTORE TABLE Fact.`Transaction` TO TIMESTAMP AS OF '{ts_fact}'")
    if ts_lineage:
        spark.sql(f"RESTORE TABLE Integration.Lineage TO TIMESTAMP AS OF '{ts_lineage}'")
    if ts_etl:
        spark.sql(f"RESTORE TABLE Integration.ETL_Cutoff TO TIMESTAMP AS OF '{ts_etl}'")
    raise e

# COMMAND ----------
# ----------------------------------------------
# Step 5: Optional – display some diagnostics
# ----------------------------------------------
print("Migration completed successfully.")
display(spark.sql(f"SELECT * FROM Integration.Lineage WHERE `Lineage Key` = {lineage_key}"))
display(spark.sql(f"SELECT COUNT(*) AS inserted_rows FROM Fact.`Transaction` WHERE `Lineage Key` = {lineage_key}"))
