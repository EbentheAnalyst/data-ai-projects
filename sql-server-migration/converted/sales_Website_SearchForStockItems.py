# Databricks notebook source
# COMMAND ----------
# Widgets to capture procedure parameters
dbutils.widgets.text("SearchText", "", "Search text for stock items")
dbutils.widgets.text("MaximumRowsToReturn", "100", "Maximum number of rows to return")

# COMMAND ----------
# Retrieve and cast widget values
search_text = dbutils.widgets.get("SearchText")
try:
    max_rows = int(dbutils.widgets.get("MaximumRowsToReturn"))
except ValueError:
    max_rows = 100  # fallback default
    print("Invalid MaximumRowsToReturn, using default of 100")

# COMMAND ----------
# Escape single quotes in the search text for safe inclusion in SQL string
escaped_search_text = search_text.replace("'", "''")

# COMMAND ----------
# Build and execute the query (TOP -> LIMIT)
query = f"""
SELECT StockItemID, StockItemName
FROM Warehouse.StockItems
WHERE SearchDetails LIKE '%{escaped_search_text}%'
ORDER BY StockItemName
LIMIT {max_rows}
"""

# COMMAND ----------
# Execute the query and obtain a DataFrame
stock_items_df = spark.sql(query)

# COMMAND ----------
# ------------------------------------------------------------------------
# NOTE: The original T‑SQL uses `FOR JSON AUTO, ROOT(N'StockItems')`,
# which is not supported in Spark SQL.  To produce a similar JSON payload,
# we convert the DataFrame rows to JSON strings and aggregate them under
# a top‑level "StockItems" property.
# ------------------------------------------------------------------------
from pyspark.sql.functions import concat_ws, collect_list, lit

# COMMAND ----------
# Convert each row to a JSON string
json_rows_df = stock_items_df.toJSON()

# COMMAND ----------
# Aggregate JSON rows into a JSON array and wrap with the root element
json_result_df = json_rows_df.select(
    concat_ws(
        "",
        lit('{"StockItems":['),
        concat_ws(",", collect_list("value")),
        lit(']}')
    ).alias("json_payload")
)

# COMMAND ----------
# Display the resulting JSON payload (single row, single column)
display(json_result_df)