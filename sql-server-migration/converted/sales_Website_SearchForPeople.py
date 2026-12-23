# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------------
# Widgets for input parameters (search text and max rows to return)
# ------------------------------------------------------------------
dbutils.widgets.text("SearchText", "", "Search text for people")
dbutils.widgets.text("MaximumRowsToReturn", "100", "Maximum number of rows to return")

# COMMAND ----------
# ------------------------------------------------------------------
# Retrieve and cast widget values
# ------------------------------------------------------------------
search_text = dbutils.widgets.get("SearchText")
max_rows = int(dbutils.widgets.get("MaximumRowsToReturn"))

# COMMAND ----------
# ------------------------------------------------------------------
# Build the query that reproduces the stored‑procedure logic.
# - Use LIMIT instead of TOP(...)
# - Use Spark SQL syntax (backticks for identifiers if needed)
# - CASE expression stays the same, but string literals are plain single quotes
# - COALESCE works unchanged
# - For JSON output we cannot use FOR JSON AUTO; we will collect the result
#   as JSON in Python instead (commented alternative provided).
# ------------------------------------------------------------------
query = f"""
SELECT
    p.PersonID,
    p.FullName,
    p.PreferredName,
    CASE
        WHEN p.IsSalesperson <> 0 THEN 'Salesperson'
        WHEN p.IsEmployee <> 0 THEN 'Employee'
        WHEN c.CustomerID IS NOT NULL THEN 'Customer'
        WHEN sp.SupplierID IS NOT NULL THEN 'Supplier'
        WHEN sa.SupplierID IS NOT NULL THEN 'Supplier'
    END AS Relationship,
    COALESCE(c.CustomerName, sp.SupplierName, sa.SupplierName, 'WWI') AS Company
FROM `Application`.People AS p
LEFT OUTER JOIN Sales.Customers AS c
    ON c.PrimaryContactPersonID = p.PersonID
LEFT OUTER JOIN Purchasing.Suppliers AS sp
    ON sp.PrimaryContactPersonID = p.PersonID
LEFT OUTER JOIN Purchasing.Suppliers AS sa
    ON sa.AlternateContactPersonID = p.PersonID
WHERE p.SearchName LIKE concat('%', {spark._jvm.org.apache.commons.lang3.StringEscapeUtils.escapeSql(search_text)}, '%')
ORDER BY p.FullName
LIMIT {max_rows}
"""

# COMMAND ----------
# ------------------------------------------------------------------
# Execute the query and obtain a Spark DataFrame
# ------------------------------------------------------------------
result_df = spark.sql(query)

# COMMAND ----------
# ------------------------------------------------------------------
# OPTIONAL: Convert the result to a JSON string that mimics
# `FOR JSON AUTO, ROOT('People')`.
# Databricks does not support the T‑SQL FOR JSON clause directly,
# so we build the JSON in Python.
# WARNING: `collect()` brings data to the driver; this is safe only
# because the result set size is limited by `max_rows`.
# ------------------------------------------------------------------
try:
    # Convert each row to a JSON object
    rows_json = result_df.toJSON().collect()
    # Combine rows into a JSON array and wrap with the root element
    import json
    people_json = json.dumps({"People": [json.loads(r) for r in rows_json]})
    # Display or return the JSON string
    print(people_json)
except Exception as e:
    # If the result set is unexpectedly large, fall back to displaying the table
    print(f"Error converting to JSON (possible size issue): {e}")
    display(result_df)
