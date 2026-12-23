# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Set up widgets to receive input parameters for the procedure
# ------------------------------------------------------------
dbutils.widgets.text("LastCutoff", "", "Enter the previous cutoff timestamp (e.g., 2023-01-01 00:00:00)")
dbutils.widgets.text("NewCutoff", "", "Enter the new cutoff timestamp (e.g., 2023-01-31 23:59:59)")

# COMMAND ----------
# ------------------------------------------------------------
# Retrieve and validate the widget values
# ------------------------------------------------------------
last_cutoff_str = dbutils.widgets.get("LastCutoff")
new_cutoff_str = dbutils.widgets.get("NewCutoff")

# COMMAND ----------
# Simple validation – ensure both parameters were provided
if not last_cutoff_str or not new_cutoff_str:
    print("Both LastCutoff and NewCutoff parameters must be supplied.")
    dbutils.notebook.exit("Missing parameters")

# COMMAND ----------
# ------------------------------------------------------------
# Execute the equivalent of the stored procedure logic
# ------------------------------------------------------------
# NOTE: The original T‑SQL contains `WITH EXECUTE AS OWNER`, which has no
# equivalent in Databricks. The query runs with the permissions of the
# notebook's executor.

movement_updates_df = spark.sql(f"""
SELECT
    to_date(sit.TransactionOccurredWhen) AS `Date Key`,
    sit.StockItemTransactionID      AS `WWI Stock Item Transaction ID`,
    sit.InvoiceID                   AS `WWI Invoice ID`,
    sit.PurchaseOrderID             AS `WWI Purchase Order ID`,
    CAST(sit.Quantity AS INT)       AS Quantity,
    sit.StockItemID                 AS `WWI Stock Item ID`,
    sit.CustomerID                  AS `WWI Customer ID`,
    sit.SupplierID                  AS `WWI Supplier ID`,
    sit.TransactionTypeID           AS `WWI Transaction Type ID`,
    sit.TransactionOccurredWhen    AS `Transaction Occurred When`
FROM Warehouse.StockItemTransactions AS sit
WHERE sit.LastEditedWhen > TIMESTAMP('{last_cutoff_str}')
  AND sit.LastEditedWhen <= TIMESTAMP('{new_cutoff_str}')
ORDER BY sit.StockItemTransactionID
""")

# COMMAND ----------
# ------------------------------------------------------------
# Display the result set (equivalent to the SELECT at the end of the procedure)
# ------------------------------------------------------------
display(movement_updates_df)