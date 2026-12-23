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
if lineage_df.rdd.isEmpty():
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
ts_etl = get_latest_timestamp("Integration.`ETL Cutoff`")

# COMMAND ----------
# ----------------------------------------------
# Step 3: Perform the data migration inside a try/except block
# ----------------------------------------------
try:
    # ------------------------------------------------------------------
    # 3A: Update foreign‑key columns in the staging table.
    # ------------------------------------------------------------------
    spark.sql(f"""
    MERGE INTO Integration.Transaction_Staging AS tgt
    USING (
        SELECT
            t.*,
            COALESCE(c_new.`Customer Key`, 0)           AS new_customer_key,
            COALESCE(bt_new.`Customer Key`, 0)          AS new_bill_to_customer_key,
            COALESCE(s_new.`Supplier Key`, 0)           AS new_supplier_key,
            COALESCE(tt_new.`Transaction Type Key`,0)   AS new_transaction_type_key,
            COALESCE(pm_new.`Payment Method Key`,0)     AS new_payment_method_key
        FROM Integration.Transaction_Staging t
        LEFT JOIN (
            SELECT
                `WWI Customer ID`,
                `Customer Key`,
                `Valid From`,
                `Valid To`,
                ROW_NUMBER() OVER (PARTITION BY `WWI Customer ID` ORDER BY `Valid From` DESC) AS rn
            FROM Dimension.Customer
        ) c_new
          ON c_new.`WWI Customer ID` = t.`WWI Customer ID`
         AND t.`Last Modified When` > c_new.`Valid From`
         AND t.`Last Modified When` <= c_new.`Valid To`
         AND c_new.rn = 1
        LEFT JOIN (
            SELECT
                `WWI Customer ID`,
                `Customer Key`,
                `Valid From`,
                `Valid To`,
                ROW_NUMBER() OVER (PARTITION BY `WWI Customer ID` ORDER BY `Valid From` DESC) AS rn
            FROM Dimension.Customer
        ) bt_new
          ON bt_new.`WWI Customer ID` = t.`WWI Bill To Customer ID`
         AND t.`Last Modified When` > bt_new.`Valid From`
         AND t.`Last Modified When` <= bt_new.`Valid To`
         AND bt_new.rn = 1
        LEFT JOIN (
            SELECT
                `WWI Supplier ID`,
                `Supplier Key`,
                `Valid From`,
                `Valid To`,
                ROW_NUMBER() OVER (PARTITION BY `WWI Supplier ID` ORDER BY `Valid From` DESC) AS rn
            FROM Dimension.Supplier
        ) s_new
          ON s_new.`WWI Supplier ID` = t.`WWI Supplier ID`
         AND t.`Last Modified When` > s_new.`Valid From`
         AND t.`Last Modified When` <= s_new.`Valid To`
         AND s_new.rn = 1
        LEFT JOIN (
            SELECT
                `WWI Transaction Type ID`,
                `Transaction Type Key`,
                `Valid From`,
                `Valid To`,
                ROW_NUMBER() OVER (PARTITION BY `WWI Transaction Type ID` ORDER BY `Valid From` DESC) AS rn
            FROM Dimension.`Transaction Type`
        ) tt_new
          ON tt_new.`WWI Transaction Type ID` = t.`WWI Transaction Type ID`
         AND t.`Last Modified When` > tt_new.`Valid From`
         AND t.`Last Modified When` <= tt_new.`Valid To`
         AND tt_new.rn = 1
        LEFT JOIN (
            SELECT
                `WWI Payment Method ID`,
                `Payment Method Key`,
                `Valid From`,
                `Valid To`,
                ROW_NUMBER() OVER (PARTITION BY `WWI Payment Method ID` ORDER BY `Valid From` DESC) AS rn
            FROM Dimension.`Payment Method`
        ) pm_new
          ON pm_new.`WWI Payment Method ID` = t.`WWI Payment Method ID`
         AND t.`Last Modified When` > pm_new.`Valid From`
         AND t.`Last Modified When` <= pm_new.`Valid To`
         AND pm_new.rn = 1
    ) src
    ON tgt.`Transaction ID` = src.`Transaction ID`
    WHEN MATCHED THEN
        UPDATE SET
            tgt.`Customer Key`            = src.new_customer_key,
            tgt.`Bill To Customer Key`    = src.new_bill_to_customer_key,
            tgt.`Supplier Key`            = src.new_supplier_key,
            tgt.`Transaction Type Key`    = src.new_transaction_type_key,
            tgt.`Payment Method Key`      = src.new_payment_method_key
    WHEN NOT MATCHED THEN
        INSERT (
            `Transaction ID`,
            `Customer Key`,
            `Bill To Customer Key`,
            `Supplier Key`,
            `Transaction Type Key`,
            `Payment Method Key`,
            `Date Key`,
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
        VALUES (
            src.`Transaction ID`,
            src.new_customer_key,
            src.new_bill_to_customer_key,
            src.new_supplier_key,
            src.new_transaction_type_key,
            src.new_payment_method_key,
            src.`Date Key`,
            src.`WWI Customer Transaction ID`,
            src.`WWI Supplier Transaction ID`,
            src.`WWI Invoice ID`,
            src.`WWI Purchase Order ID`,
            src.`Supplier Invoice Number`,
            src.`Total Excluding Tax`,
            src.`Tax Amount`,
            src.`Total Including Tax`,
            src.`Outstanding Balance`,
            src.`Is Finalized`,
            {lineage_key}
        )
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
    UPDATE Integration.`ETL Cutoff`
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
        spark.sql(f"RESTORE TABLE Integration.`ETL Cutoff` TO TIMESTAMP AS OF '{ts_etl}'")
    raise e

# COMMAND ----------
# ----------------------------------------------
# Step 5: Optional – display some diagnostics
# ----------------------------------------------
print("Migration completed successfully.")
display(spark.sql(f"SELECT * FROM Integration.Lineage WHERE `Lineage Key` = {lineage_key}"))
display(spark.sql(f"SELECT COUNT(*) AS inserted_rows FROM Fact.`Transaction` WHERE `Lineage Key` = {lineage_key}"))
