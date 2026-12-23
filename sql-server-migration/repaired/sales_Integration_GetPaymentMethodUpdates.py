# Databricks notebook source
# COMMAND ----------
# Setup: import required modules
from pyspark.sql import functions as F
from pyspark.sql import Window

# COMMAND ----------
# ----------------------------------------------------------------------
# Create widgets for input parameters (cutoff timestamps)
# ----------------------------------------------------------------------
dbutils.widgets.text("LastCutoff", "2023-01-01 00:00:00")   # default example value
dbutils.widgets.text("NewCutoff", "2023-04-01 00:00:00")    # default example value

# COMMAND ----------
# Retrieve widget values as strings
last_cutoff_str = dbutils.widgets.get("LastCutoff")
new_cutoff_str = dbutils.widgets.get("NewCutoff")

# COMMAND ----------
# Convert to proper timestamp strings for Spark SQL (ensure ISO format)
last_cutoff = last_cutoff_str.strip()
new_cutoff = new_cutoff_str.strip()

# COMMAND ----------
# Define a constant representing the far‑future end of time
END_OF_TIME = "9999-12-31 23:59:59.9999999"

# COMMAND ----------
# ----------------------------------------------------------------------
# Capture a restore point for the target tables (optional rollback)
# ----------------------------------------------------------------------
try:
    hist_row = spark.sql(
        "DESCRIBE HISTORY Integration_PaymentMethodChanges LIMIT 1"
    ).collect()[0]
    restore_timestamp = hist_row["timestamp"]
except Exception:
    restore_timestamp = None  # Table does not exist yet

# COMMAND ----------
# ----------------------------------------------------------------------
# Create (or replace) a Delta table to hold the payment‑method changes
# ----------------------------------------------------------------------
spark.sql(
    """
    CREATE OR REPLACE TABLE Integration_PaymentMethodChanges (
        `WWI Payment Method ID` INT,
        `Payment Method` STRING,
        `Valid From` TIMESTAMP,
        `Valid To` TIMESTAMP
    ) TBLPROPERTIES ('delta.columnMapping.mode' = 'name')
    """
)

# COMMAND ----------
# ----------------------------------------------------------------------
# Step 1: Build the list of payment‑method records that changed
# ----------------------------------------------------------------------
change_df = spark.sql(
    f"""
    SELECT
        p.PaymentMethodID AS PaymentMethodID,
        p.ValidFrom      AS ValidFrom
    FROM Application.PaymentMethods_Archive AS p
    WHERE p.ValidFrom > CAST('{last_cutoff}' AS TIMESTAMP)
      AND p.ValidFrom <= CAST('{new_cutoff}' AS TIMESTAMP)

    UNION ALL

    SELECT
        p.PaymentMethodID AS PaymentMethodID,
        p.ValidFrom      AS ValidFrom
    FROM Application.PaymentMethods AS p
    WHERE p.ValidFrom > CAST('{last_cutoff}' AS TIMESTAMP)
      AND p.ValidFrom <= CAST('{new_cutoff}' AS TIMESTAMP)
    """
)

# COMMAND ----------
# ----------------------------------------------------------------------
# Step 2: For each change, obtain the corresponding row from the
#         temporal view of PaymentMethods as of the change's ValidFrom.
# ----------------------------------------------------------------------
payment_methods = spark.table("Application.PaymentMethods").unionByName(spark.table("Application.PaymentMethods_Archive"))

# COMMAND ----------
snapshot_df = (
    change_df.alias("c")
    .join(
        payment_methods.alias("pm"),
        (F.col("c.PaymentMethodID") == F.col("pm.PaymentMethodID"))
        & (F.col("pm.ValidFrom") <= F.col("c.ValidFrom"))
        & (F.col("pm.ValidTo") > F.col("c.ValidFrom")),
        how="inner",
    )
    .select(
        F.col("c.PaymentMethodID").alias("WWI Payment Method ID"),
        F.col("pm.PaymentMethodName").alias("Payment Method"),
        F.col("c.ValidFrom").alias("Valid From"),
        F.col("pm.ValidTo").alias("Valid To"),
    )
)

# COMMAND ----------
# ----------------------------------------------------------------------
# Step 3: Compute the proper “Valid To” for each row based on the next
#         version's Valid From (or END_OF_TIME if none).
# ----------------------------------------------------------------------
window_spec = Window.partitionBy("WWI Payment Method ID").orderBy("Valid From")

# COMMAND ----------
snapshot_df = (
    snapshot_df.withColumn(
        "next_valid_from", F.lead("Valid From").over(window_spec)
    )
    .withColumn(
        "Valid To",
        F.coalesce(
            F.col("next_valid_from"),
            F.lit(END_OF_TIME).cast("timestamp"),
        ),
    )
    .drop("next_valid_from")
)

# COMMAND ----------
# ----------------------------------------------------------------------
# Step 4: Write the result into the temporary Delta table
# ----------------------------------------------------------------------
snapshot_df.write.mode("overwrite").insertInto("Integration_PaymentMethodChanges")

# COMMAND ----------
# ----------------------------------------------------------------------
# Step 5: Return the ordered result set (mirrors the final SELECT)
# ----------------------------------------------------------------------
result_df = spark.sql(
    """
    SELECT `WWI Payment Method ID`,
           `Payment Method`,
           `Valid From`,
           `Valid To`
    FROM Integration_PaymentMethodChanges
    ORDER BY `Valid From`
    """
)
display(result_df)

# COMMAND ----------
# ----------------------------------------------------------------------
# Cleanup: Drop the temporary table (optional – keep if further use is needed)
# ----------------------------------------------------------------------
spark.sql("DROP TABLE IF EXISTS Integration_PaymentMethodChanges")

# COMMAND ----------
# ----------------------------------------------------------------------
# Optional rollback handling (if the temporary table creation failed)
# ----------------------------------------------------------------------
if restore_timestamp is not None:
    spark.sql(
        f"""
        RESTORE TABLE Integration_PaymentMethodChanges TO TIMESTAMP AS OF '{restore_timestamp}'
        """
    )