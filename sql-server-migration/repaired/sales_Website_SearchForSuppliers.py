# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: create widgets for procedure parameters
# ------------------------------------------------------------
dbutils.widgets.text("SearchText", "", "Search text for supplier lookup")
dbutils.widgets.text("MaximumRowsToReturn", "100", "Maximum number of rows to return")

# COMMAND ----------
# Retrieve widget values and convert to appropriate Python types
search_text = dbutils.widgets.get("SearchText")
try:
    max_rows = int(dbutils.widgets.get("MaximumRowsToReturn"))
except ValueError:
    # Fallback to a sensible default if conversion fails
    max_rows = 100

# COMMAND ----------
# ------------------------------------------------------------
# Build and execute the query that mimics the T‑SQL procedure
# ------------------------------------------------------------
# Note: Databricks does not support the T‑SQL `FOR JSON` clause.
# We will return a Spark DataFrame and, if needed, convert it to JSON
# using the DataFrame's `toJSON()` method.

# Use `concat_ws` to safely concatenate nullable strings
query = f"""
SELECT
    s.SupplierID,
    s.SupplierName,
    c.CityName,
    s.PhoneNumber,
    s.FaxNumber,
    p.FullName AS PrimaryContactFullName,
    p.PreferredName AS PrimaryContactPreferredName
FROM Purchasing.Suppliers AS s
INNER JOIN `Application`.Cities AS c
    ON s.DeliveryCityID = c.CityID
LEFT OUTER JOIN `Application`.People AS p
    ON s.PrimaryContactPersonID = p.PersonID
WHERE concat_ws(' ', s.SupplierName, p.FullName, p.PreferredName) ILIKE concat('%', '{search_text}', '%')
ORDER BY s.SupplierName
LIMIT {max_rows}
"""

# COMMAND ----------
# Execute the query and obtain a DataFrame
suppliers_df = spark.sql(query)

# COMMAND ----------
# ------------------------------------------------------------
# optional: convert result to JSON format (similar to FOR JSON AUTO)
# ------------------------------------------------------------
# The original T‑SQL returns a single JSON document with a root element.
# Below we generate a JSON string per row; further aggregation can be added
# if a single JSON array is required.
json_strings_df = suppliers_df.toJSON()

# COMMAND ----------
# Collect JSON strings for display (caution: only safe for small result sets)
json_result = json_strings_df.collect()

# COMMAND ----------
# ------------------------------------------------------------
# Display results
# ------------------------------------------------------------
display(suppliers_df)
