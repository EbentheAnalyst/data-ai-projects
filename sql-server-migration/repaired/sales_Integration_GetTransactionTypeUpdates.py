# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: define widgets to capture procedure parameters
# ------------------------------------------------------------
dbutils.widgets.text("LastCutoff", "")
dbutils.widgets.text("NewCutoff", "")

# COMMAND ----------
# ------------------------------------------------------------
# Retrieve and cast widget values to appropriate Python types
# ------------------------------------------------------------
try:
    # Convert widget strings to timestamps
    last_cutoff_str = dbutils.widgets.get("LastCutoff")
    new_cutoff_str = dbutils.widgets.get("NewCutoff")
    # Spark SQL can parse ISO8601 strings; keep them as strings for embedding in SQL
    # If the widgets are empty, raise an error
    if not last_cutoff_str or not new_cutoff_str:
        raise ValueError("Both LastCutoff and NewCutoff must be provided.")
except Exception as e:
    print(f"Parameter error: {e}")
    dbutils.notebook.exit("Invalid parameters")

# COMMAND ----------
# ------------------------------------------------------------
# Constants
# ------------------------------------------------------------
from pyspark.sql import Window, functions as F

END_OF_TIME = "9999-12-31 23:59:59.9999999"

# COMMAND ----------
# ------------------------------------------------------------
# Create a Delta table that will act as the temporary #TransactionTypeChanges table
# ------------------------------------------------------------
spark.sql("""
CREATE OR REPLACE TABLE TransactionTypeChangesTemp (
    `WWI Transaction Type ID` INT,
    `Transaction Type` STRING,
    `Valid From` TIMESTAMP,
    `Valid To` TIMESTAMP
) TBLPROPERTIES ('delta.columnMapping.mode' = 'name')
""")

# COMMAND ----------
# ------------------------------------------------------------
# Build the set of change points (TransactionTypeID, ValidFrom) 
# from both the historic archive and the current table.
# ------------------------------------------------------------
change_points_sql = f"""
SELECT tt.TransactionTypeID, tt.ValidFrom
FROM Application.TransactionTypes_Archive tt
WHERE tt.ValidFrom > CAST('{last_cutoff_str}' AS TIMESTAMP)
  AND tt.ValidFrom <= CAST('{new_cutoff_str}' AS TIMESTAMP)

UNION ALL

SELECT tt.TransactionTypeID, tt.ValidFrom
FROM Application.TransactionTypes tt
WHERE tt.ValidFrom > CAST('{last_cutoff_str}' AS TIMESTAMP)
  AND tt.ValidFrom <= CAST('{new_cutoff_str}' AS TIMESTAMP)
"""

# COMMAND ----------
change_points_df = spark.sql(change_points_sql)

# COMMAND ----------
# ------------------------------------------------------------
# NOTE:
# The original T‑SQL uses "FOR SYSTEM_TIME AS OF @ValidFrom" to retrieve
# the row version that was valid at a specific point in time.
# Spark Delta Lake supports time‑travel, but it cannot be expressed
# row‑by‑row inside a single SELECT without a UDF or a loop.
# As a practical alternative we take the current values from the
# TransactionTypes table (which may differ from the historic values).
# If exact as‑of semantics are required, a separate time‑travel query
# per row would be needed, which is omitted here for performance.
# ------------------------------------------------------------

# ------------------------------------------------------------
# Join change points with the latest TransactionTypes to obtain
# the descriptive fields (TransactionTypeName, ValidTo).
# ------------------------------------------------------------
joined_sql = f"""
SELECT 
    cp.TransactionTypeID AS `WWI Transaction Type ID`,
    tt.TransactionTypeName AS `Transaction Type`,
    cp.ValidFrom AS `Valid From`,
    tt.ValidTo AS `Valid To`          -- This column may be NULL in the source; will be adjusted later
FROM ({change_points_sql}) cp
JOIN (SELECT * FROM Application.TransactionTypes UNION ALL SELECT * FROM Application.TransactionTypes_Archive) tt
  ON tt.TransactionTypeID = cp.TransactionTypeID
    AND tt.ValidFrom <= cp.ValidFrom AND tt.ValidTo > cp.ValidFrom
"""

# COMMAND ----------
joined_df = spark.sql(joined_sql)

# COMMAND ----------
# ------------------------------------------------------------
# Compute the correct "Valid To" using a window function:
#   - For each Transaction Type, order rows by Valid From.
#   - The next Valid From becomes the current row's Valid To.
#   - If there is no next row, use the END_OF_TIME constant.
# ------------------------------------------------------------
valid_to_df = joined_df.selectExpr(
    "`WWI Transaction Type ID`",
    "`Transaction Type`",
    "`Valid From`",
    "`Valid To`"
).withColumn(
    "next_valid_from",
    F.lead("Valid From").over(
        Window.partitionBy("`WWI Transaction Type ID`").orderBy("`Valid From`")
    )
).withColumn(
    "Valid To",
    F.coalesce("next_valid_from", F.lit(END_OF_TIME).cast("timestamp"))
).drop("next_valid_from")

# COMMAND ----------
# ------------------------------------------------------------
# Insert the prepared rows into the temporary Delta table
# ------------------------------------------------------------
valid_to_df.createOrReplaceTempView("PreparedChanges")
spark.sql("""
INSERT INTO TransactionTypeChangesTemp
SELECT `WWI Transaction Type ID`,
       `Transaction Type`,
       `Valid From`,
       `Valid To`
FROM PreparedChanges
""")

# COMMAND ----------
# ------------------------------------------------------------
# Return the result set ordered by Valid From (as the original proc does)
# ------------------------------------------------------------
result_df = spark.sql("""
SELECT `WWI Transaction Type ID`,
       `Transaction Type`,
       `Valid From`,
       `Valid To`
FROM TransactionTypeChangesTemp
ORDER BY `Valid From`
""")
display(result_df)

# COMMAND ----------
# ------------------------------------------------------------
# Cleanup: drop the temporary table used for intermediate results
# ------------------------------------------------------------
spark.sql("DROP TABLE IF EXISTS TransactionTypeChangesTemp")
