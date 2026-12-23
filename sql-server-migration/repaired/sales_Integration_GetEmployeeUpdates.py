# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: define widgets to receive procedure parameters
# ------------------------------------------------------------
dbutils.widgets.text("LastCutoff", "", "LastCutoff datetime (ISO format)")
dbutils.widgets.text("NewCutoff", "", "NewCutoff datetime (ISO format)")

# COMMAND ----------
# ------------------------------------------------------------
# Retrieve and cast widget values to timestamps
# ------------------------------------------------------------
from pyspark.sql import functions as F, Window
from datetime import datetime

# COMMAND ----------
try:
    # Retrieve raw strings from widgets
    last_cutoff_str = dbutils.widgets.get("LastCutoff")
    new_cutoff_str = dbutils.widgets.get("NewCutoff")

    # Convert ISO‑8601 strings to Python datetime objects
    # (Spark will auto‑cast string literals to timestamps in filters)
    last_cutoff = datetime.fromisoformat(last_cutoff_str) if last_cutoff_str else None
    new_cutoff = datetime.fromisoformat(new_cutoff_str) if new_cutoff_str else None

    if not last_cutoff or not new_cutoff:
        raise ValueError("Both LastCutoff and NewCutoff must be provided")
except Exception as e:
    print(f"Error parsing widget values: {e}")
    dbutils.notebook.exit("Invalid datetime parameters")

# COMMAND ----------
# ------------------------------------------------------------
# Define a constant representing the far‑future end of time
# ------------------------------------------------------------
END_OF_TIME = "9999-12-31 23:59:59.9999999"

# COMMAND ----------
# ------------------------------------------------------------
# 1. Build the source change list (union of archive and live tables)
# ------------------------------------------------------------
# Load archived employee records (People_Archive) that fit the window
archive_df = (
    spark.table("Application.People_Archive")
    .filter(
        (F.col("ValidFrom") > F.lit(last_cutoff)) &
        (F.col("ValidFrom") <= F.lit(new_cutoff)) &
        F.col("IsEmployee")
    )
    .select(
        F.col("PersonID").alias("WWI_Employee_ID"),
        F.col("FullName").alias("Employee"),
        F.col("PreferredName").alias("Preferred_Name"),
        F.col("IsSalesperson").alias("Is_Salesperson"),
        F.col("Photo"),
        F.col("ValidFrom"),
        F.col("ValidTo")
    )
)

# COMMAND ----------
# Load current employee records (People) that fit the same window
people_df = (
    spark.table("Application.People")
    .filter(
        (F.col("ValidFrom") > F.lit(last_cutoff)) &
        (F.col("ValidFrom") <= F.lit(new_cutoff)) &
        F.col("IsEmployee")
    )
    .select(
        F.col("PersonID").alias("WWI_Employee_ID"),
        F.col("FullName").alias("Employee"),
        F.col("PreferredName").alias("Preferred_Name"),
        F.col("IsSalesperson").alias("Is_Salesperson"),
        F.col("Photo"),
        F.col("ValidFrom"),
        F.col("ValidTo")
    )
)

# COMMAND ----------
# Union the two DataFrames preserving the original order criteria
change_list_df = (
    archive_df.unionByName(people_df)
    .orderBy("ValidFrom", "WWI_Employee_ID")
)

# COMMAND ----------
# ------------------------------------------------------------
# 2. Persist the intermediate result as a Delta table
#    (acts as the temporary table #EmployeeChanges)
# ------------------------------------------------------------
spark.sql("DROP TABLE IF EXISTS Integration.EmployeeChanges")
change_list_df.write.format("delta").mode("overwrite").saveAsTable("Integration.EmployeeChanges")

# COMMAND ----------
# ------------------------------------------------------------
# 3. Compute the [Valid To] column:
#    For each employee, the next ValidFrom becomes the current ValidTo.
#    If no next record exists, use the defined END_OF_TIME.
# ------------------------------------------------------------
emp_window = Window.partitionBy("WWI_Employee_ID").orderBy(F.expr("unix_micros(ValidFrom)")).rangeBetween(1, Window.unboundedFollowing)

# COMMAND ----------
employee_changes_df = (
    spark.table("Integration.EmployeeChanges")
    .withColumn("NextValidFrom", F.min("ValidFrom").over(emp_window))
    .withColumn(
        "Valid To",
        F.when(F.col("NextValidFrom").isNotNull(), F.col("NextValidFrom"))
         .otherwise(F.lit(END_OF_TIME).cast("timestamp"))
    )
    .drop("NextValidFrom")
    .withColumnRenamed("ValidFrom", "Valid From")
    # Rename columns to match the desired output schema with spaces
    .withColumnRenamed("WWI_Employee_ID", "WWI Employee ID")
    .withColumnRenamed("Preferred_Name", "Preferred Name")
    .withColumnRenamed("Is_Salesperson", "Is Salesperson")
)

# COMMAND ----------
# Overwrite the temporary table with the final result set
employee_changes_df.createOrReplaceTempView("EmployeeChangesFinal")

# COMMAND ----------
# ------------------------------------------------------------
# 4. Return the result set ordered by [Valid From]
# ------------------------------------------------------------
final_df = spark.sql("""
    SELECT 
        `WWI Employee ID`,
        Employee,
        `Preferred Name`,
        `Is Salesperson`,
        Photo,
        `Valid From`,
        `Valid To`
    FROM EmployeeChangesFinal
    ORDER BY `Valid From`
""")
display(final_df)

# COMMAND ----------
# ------------------------------------------------------------
# 5. Clean up: drop the temporary Delta table
# ------------------------------------------------------------
spark.sql("DROP TABLE IF EXISTS Integration.EmployeeChanges")
