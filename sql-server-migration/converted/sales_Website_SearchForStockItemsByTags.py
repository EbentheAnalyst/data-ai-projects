# Databricks notebook source
# COMMAND ----------
# -------------------------------------------------------------------------
# Setup: define input widgets for the procedure parameters
# -------------------------------------------------------------------------
dbutils.widgets.text("SearchText", "", "Search text for tags")
dbutils.widgets.text("MaximumRowsToReturn", "100", "Maximum number of rows to return")

# COMMAND ----------
# -------------------------------------------------------------------------
# Retrieve and cast parameter values
# -------------------------------------------------------------------------
search_text = dbutils.widgets.get("SearchText")
try:
    max_rows = int(dbutils.widgets.get("MaximumRowsToReturn"))
except ValueError:
    print("Invalid value for MaximumRowsToReturn; using default of 100.")
    max_rows = 100

# COMMAND ----------
# -------------------------------------------------------------------------
# Build and execute the query
#   - Use Spark SQL via spark.sql()
#   - Replace T‑SQL string concatenation with Spark's CONCAT_WS
#   - Replace TOP(@MaximumRowsToReturn) with LIMIT
#   - NOTE: FOR JSON AUTO is not supported in Spark SQL; we'll return a DataFrame.
#     If JSON output is required, it can be generated in Python after the query.
# -------------------------------------------------------------------------
query = f"""
SELECT
    si.StockItemID,
    si.StockItemName
FROM Warehouse.StockItems AS si
WHERE si.Tags LIKE concat('%', '{search_text}', '%')
ORDER BY si.StockItemName
LIMIT {max_rows}
"""

# COMMAND ----------
# Execute the query and obtain a DataFrame
stock_items_df = spark.sql(query)

# COMMAND ----------
# -------------------------------------------------------------------------
# OPTIONAL: Convert the result to JSON format in Python (if needed)
#   - Using DataFrame.toJSON() will produce a Dataset of JSON strings.
#   - Collecting all rows can be expensive for large result sets; use with caution.
# -------------------------------------------------------------------------
# json_results = stock_items_df.toJSON().collect()
# display(spark.createDataFrame(json_results.map(lambda x: (x,)), ["json"]))

# For interactive notebooks, simply display the tabular result
display(stock_items_df)