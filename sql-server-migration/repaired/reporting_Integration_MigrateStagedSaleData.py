# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: import modules (Databricks provides Spark session by default)
# ------------------------------------------------------------

# No additional imports required for Spark SQL execution

# ------------------------------------------------------------
# Determine the LineageKey to be used for this data load
# ------------------------------------------------------------

# Query the Integration.Lineage table to get the most recent Lineage Key 
# where Data Load Completed is NULL for the 'Sale' table.
lineage_df = spark.sql("""
SELECT `Lineage Key` AS lineage_key
FROM Integration.Lineage
WHERE `Table Name` = 'Sale' 
  AND `Data Load Completed` IS NULL
ORDER BY `Lineage Key` DESC
LIMIT 1
""")

# COMMAND ----------
# If no pending lineage row is found, exit the notebook.
if lineage_df.count() == 0:
    print("No pending lineage record found for table 'Sale'.")
    dbutils.notebook.exit("No pending lineage.")
else:
    # Retrieve the scalar value
    lineage_key = lineage_df.collect()[0]["lineage_key"]
    print(f"Using LineageKey = {lineage_key}")

# COMMAND ----------
# ------------------------------------------------------------
# Capture the current version timestamps for tables that will be modified
# ------------------------------------------------------------

def get_latest_timestamp(table_name: str):
    """
    Retrieve the most recent timestamp from the first row of a table's HISTORY.
    Returns None if the table has no history (e.g., first write).
    """
    try:
        hist = spark.sql(f"DESCRIBE HISTORY {table_name} LIMIT 1").collect()[0]
        return hist["timestamp"]
    except Exception:
        return None

# COMMAND ----------
# Tables to be modified in this procedure
tables_to_track = [
    "Integration.Sale_Staging",
    "Fact.Sale",
    "Integration.Lineage",
    "Integration.ETL_Cutoff"   # note: '.' in object name replaced with '_' for view naming convenience
]

# COMMAND ----------
# Store timestamps in a dict
restore_points = {tbl: get_latest_timestamp(tbl) for tbl in tables_to_track}

# COMMAND ----------
# ------------------------------------------------------------
# Begin simulated transaction
# ------------------------------------------------------------

try:
    # ----------------------------------------------------------------
    # 1) Update Integration.Sale_Staging with foreign‑key lookups
    # ----------------------------------------------------------------
    # Spark SQL does not support subqueries in the SET clause of an UPDATE.
    # The typical approach is to use MERGE INTO with a source derived from the
    # dimension tables. Below is an example of how the City Key could be merged.
    # Repeat similar MERGE statements for the other keys (Customer, Bill To Customer,
    # Stock Item, Salesperson).

    spark.sql("""
    MERGE INTO Integration.Sale_Staging AS target
    USING (
        SELECT s.`Sale Staging Key`,
            COALESCE(MIN_BY(d0.`City Key`, STRUCT(d0.`Valid From`, d0.`City Key`)), 0) AS k0,
            COALESCE(MIN_BY(d1.`Customer Key`, STRUCT(d1.`Valid From`, d1.`Customer Key`)), 0) AS k1,
            COALESCE(MIN_BY(d2.`Customer Key`, STRUCT(d2.`Valid From`, d2.`Customer Key`)), 0) AS k2,
            COALESCE(MIN_BY(d3.`Stock Item Key`, STRUCT(d3.`Valid From`, d3.`Stock Item Key`)), 0) AS k3,
            COALESCE(MIN_BY(d4.`Employee Key`, STRUCT(d4.`Valid From`, d4.`Employee Key`)), 0) AS k4
        FROM Integration.Sale_Staging AS s
        LEFT JOIN Dimension.City AS d0 ON d0.`WWI City ID` = s.`WWI City ID` AND s.`Last Modified When` > d0.`Valid From` AND s.`Last Modified When` <= d0.`Valid To`
        LEFT JOIN Dimension.Customer AS d1 ON d1.`WWI Customer ID` = s.`WWI Customer ID` AND s.`Last Modified When` > d1.`Valid From` AND s.`Last Modified When` <= d1.`Valid To`
        LEFT JOIN Dimension.Customer AS d2 ON d2.`WWI Customer ID` = s.`WWI Bill To Customer ID` AND s.`Last Modified When` > d2.`Valid From` AND s.`Last Modified When` <= d2.`Valid To`
        LEFT JOIN Dimension.Stock_Item AS d3 ON d3.`WWI Stock Item ID` = s.`WWI Stock Item ID` AND s.`Last Modified When` > d3.`Valid From` AND s.`Last Modified When` <= d3.`Valid To`
        LEFT JOIN Dimension.Employee AS d4 ON d4.`WWI Employee ID` = s.`WWI Salesperson ID` AND s.`Last Modified When` > d4.`Valid From` AND s.`Last Modified When` <= d4.`Valid To`
        GROUP BY s.`Sale Staging Key`
    ) AS src
    ON target.`Sale Staging Key` = src.`Sale Staging Key`
    WHEN MATCHED THEN UPDATE SET
        target.`City Key` = src.k0,
        target.`Customer Key` = src.k1,
        target.`Bill To Customer Key` = src.k2,
        target.`Stock Item Key` = src.k3,
        target.`Salesperson Key` = src.k4
    """)

    # ----------------------------------------------------------------
    # 2) Delete existing rows in Fact.Sale that are present in the staging table
    # ----------------------------------------------------------------
    # Spark does not allow DELETE with a JOIN directly, so we create a temporary view
    # that contains the WWI Invoice IDs to be removed and then issue the DELETE.
    spark.sql("""
    CREATE OR REPLACE TEMP VIEW StagingInvoiceIds AS
    SELECT `WWI Invoice ID` FROM Integration.Sale_Staging
    """)

    spark.sql("""
    DELETE FROM Fact.Sale
    WHERE `WWI Invoice ID` IN (SELECT `WWI Invoice ID` FROM StagingInvoiceIds)
    """)

    # Drop the temporary view after use
    spark.sql("DROP VIEW IF EXISTS StagingInvoiceIds")

    # ----------------------------------------------------------------
    # 3) Insert the staged rows into Fact.Sale, adding the LineageKey
    # ----------------------------------------------------------------
    spark.sql(f"""
    INSERT INTO Fact.Sale (
        `City Key`,
        `Customer Key`,
        `Bill To Customer Key`,
        `Stock Item Key`,
        `Invoice Date Key`,
        `Delivery Date Key`,
        `Salesperson Key`,
        `WWI Invoice ID`,
        `Description`,
        Package,
        Quantity,
        `Unit Price`,
        `Tax Rate`,
        `Total Excluding Tax`,
        `Tax Amount`,
        Profit,
        `Total Including Tax`,
        `Total Dry Items`,
        `Total Chiller Items`,
        `Lineage Key`
    )
    SELECT
        `City Key`,
        `Customer Key`,
        `Bill To Customer Key`,
        `Stock Item Key`,
        `Invoice Date Key`,
        `Delivery Date Key`,
        `Salesperson Key`,
        `WWI Invoice ID`,
        `Description`,
        Package,
        Quantity,
        `Unit Price`,
        `Tax Rate`,
        `Total Excluding Tax`,
        `Tax Amount`,
        Profit,
        `Total Including Tax`,
        `Total Dry Items`,
        `Total Chiller Items`,
        {lineage_key} AS `Lineage Key`
    FROM Integration.Sale_Staging
    """)

    # ----------------------------------------------------------------
    # 4) Mark the lineage row as completed and successful
    # ----------------------------------------------------------------
    spark.sql(f"""
    UPDATE Integration.Lineage
    SET `Data Load Completed` = current_timestamp(),
        `Was Successful` = 1
    WHERE `Lineage Key` = {lineage_key}
    """)

    # ----------------------------------------------------------------
    # 5) Update the ETL Cutoff time for the 'Sale' table
    # ----------------------------------------------------------------
    # Spark does not support UPDATE with a FROM clause, so we compute the
    # cutoff time into a scalar subquery and use it directly.
    spark.sql(f"""
    UPDATE Integration.ETL_Cutoff
    SET `Cutoff Time` = (
        SELECT `Source System Cutoff Time`
        FROM Integration.Lineage
        WHERE `Lineage Key` = {lineage_key}
        LIMIT 1
    )
    WHERE `Table Name` = 'Sale'
    """)

    # If we've reached this point, all operations succeeded.
    print("MigrateStagedSaleData completed successfully.")

except Exception as err:
    # ------------------------------------------------------------
    # Rollback: restore each modified table to its previous snapshot
    # ------------------------------------------------------------
    print(f"Error encountered: {err}")
    for tbl, ts in restore_points.items():
        if ts is not None:
            try:
                spark.sql(f"RESTORE TABLE {tbl} TO TIMESTAMP AS OF '{ts}'")
                print(f"Restored {tbl} to timestamp {ts}")
            except Exception as restore_err:
                print(f"Failed to restore {tbl}: {restore_err}")
        else:
            print(f"No restore point available for {tbl}; manual intervention may be required.")
    # Re‑raise the exception to fail the notebook (optional)
    raise
