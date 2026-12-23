# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Widget definitions for input parameters (equivalent to 
# @SearchText and @MaximumRowsToReturn in the original T‑SQL).
# ------------------------------------------------------------
dbutils.widgets.text("SearchText", "", "Search text")
dbutils.widgets.dropdown(
    "MaximumRowsToReturn", "100", [str(i) for i in [10, 20, 50, 100, 200, 500]],
    "Maximum number of rows to return"
)

# COMMAND ----------
# ------------------------------------------------------------
# Retrieve and cast widget values to appropriate Python types.
# ------------------------------------------------------------
search_text = dbutils.widgets.get("SearchText")
max_rows = int(dbutils.widgets.get("MaximumRowsToReturn"))

# COMMAND ----------
# ------------------------------------------------------------
# Build and execute the query using Spark SQL.
# - Replace T‑SQL TOP(@MaximumRowsToReturn) with LIMIT.
# - Use backticks for identifiers that contain special characters.
# - Use concat_ws to mimic CONCAT handling of NULLs.
# - The original FOR JSON clause is not supported directly; we 
#   provide an alternative that returns a DataFrame which can be 
#   converted to JSON with df.toJSON() if needed.
# ------------------------------------------------------------
query = f"""
SELECT
    c.CustomerID,
    c.CustomerName,
    ct.CityName,
    c.PhoneNumber,
    c.FaxNumber,
    p.FullName       AS PrimaryContactFullName,
    p.PreferredName AS PrimaryContactPreferredName
FROM Sales.Customers AS c
INNER JOIN `Application`.Cities AS ct
    ON c.DeliveryCityID = ct.CityID
LEFT OUTER JOIN `Application`.People AS p
    ON c.PrimaryContactPersonID = p.PersonID
WHERE concat_ws(' ', c.CustomerName, p.FullName, p.PreferredName) ILIKE concat('%', '{search_text}', '%')
ORDER BY c.CustomerName
LIMIT {max_rows}
"""

# COMMAND ----------
# Execute the SQL and obtain a Spark DataFrame.
result_df = spark.sql(query)

# COMMAND ----------
# ------------------------------------------------------------
# OPTIONAL: Convert the result DataFrame to JSON.
# This mimics the T‑SQL FOR JSON AUTO, ROOT('Customers') behavior.
# The JSON strings are returned as an RDD of strings; you can
# collect, write to a file, or display as needed.
# ------------------------------------------------------------
# json_rdd = result_df.toJSON()
# json_strings = json_rdd.collect()
# display(spark.createDataFrame(json_strings, "string").toDF("CustomersJson"))

# For interactive notebooks, simply display the tabular result.
display(result_df)
