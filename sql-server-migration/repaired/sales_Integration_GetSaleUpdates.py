# Databricks notebook source
# COMMAND ----------
# ----------------------------------------------------------------------
# Setup: define input widgets for the procedure parameters
# ----------------------------------------------------------------------
dbutils.widgets.text("LastCutoff", "", "LastCutoff (ISO 8601 datetime, e.g. 2023-01-01T00:00:00)")
dbutils.widgets.text("NewCutoff", "", "NewCutoff (ISO 8601 datetime, e.g. 2023-01-31T23:59:59)")

# COMMAND ----------
# ----------------------------------------------------------------------
# Retrieve and convert widget values to Python datetime objects
# (Spark SQL will receive them as strings and cast to TIMESTAMP)
# ----------------------------------------------------------------------
from datetime import datetime

# COMMAND ----------
try:
    last_cutoff_str = dbutils.widgets.get("LastCutoff")
    new_cutoff_str = dbutils.widgets.get("NewCutoff")
    # Validate that the strings can be parsed as ISO‑8601 timestamps
    last_cutoff_dt = datetime.fromisoformat(last_cutoff_str) if last_cutoff_str else None
    new_cutoff_dt  = datetime.fromisoformat(new_cutoff_str)  if new_cutoff_str else None
except Exception as e:
    print(f"Error parsing widget values: {e}")
    dbutils.notebook.exit("Invalid parameter format")

# COMMAND ----------
if not last_cutoff_dt or not new_cutoff_dt:
    print("Both LastCutoff and NewCutoff must be provided.")
    dbutils.notebook.exit("Missing parameters")

# COMMAND ----------
# ----------------------------------------------------------------------
# Prepare timestamp literals in a format Spark SQL understands (space‑separated)
# ----------------------------------------------------------------------
last_cutoff_ts = last_cutoff_dt.strftime("%Y-%m-%d %H:%M:%S")
new_cutoff_ts   = new_cutoff_dt.strftime("%Y-%m-%d %H:%M:%S")

# COMMAND ----------
# ----------------------------------------------------------------------
# Main query – equivalent to the T‑SQL procedure body
# ----------------------------------------------------------------------
query = f"""
SELECT
    CAST(i.InvoiceDate AS DATE) AS `Invoice Date Key`,
    CAST(i.ConfirmedDeliveryTime AS DATE) AS `Delivery Date Key`,
    i.InvoiceID AS `WWI Invoice ID`,
    il.`Description`,
    pt.PackageTypeName AS Package,
    il.Quantity,
    il.UnitPrice AS `Unit Price`,
    il.TaxRate AS `Tax Rate`,
    il.ExtendedPrice - il.TaxAmount AS `Total Excluding Tax`,
    il.TaxAmount AS `Tax Amount`,
    il.LineProfit AS Profit,
    il.ExtendedPrice AS `Total Including Tax`,
    CASE WHEN si.IsChillerStock = false THEN il.Quantity ELSE 0 END AS `Total Dry Items`,
    CASE WHEN si.IsChillerStock = true THEN il.Quantity ELSE 0 END AS `Total Chiller Items`,
    c.DeliveryCityID AS `WWI City ID`,
    i.CustomerID AS `WWI Customer ID`,
    i.BillToCustomerID AS `WWI Bill To Customer ID`,
    il.StockItemID AS `WWI Stock Item ID`,
    i.SalespersonPersonID AS `WWI Saleperson ID`,
    CASE
        WHEN il.LastEditedWhen > i.LastEditedWhen THEN il.LastEditedWhen
        ELSE i.LastEditedWhen
    END AS `Last Modified When`
FROM Sales.Invoices AS i
INNER JOIN Sales.InvoiceLines AS il
    ON i.InvoiceID = il.InvoiceID
INNER JOIN Warehouse.StockItems AS si
    ON il.StockItemID = si.StockItemID
INNER JOIN Warehouse.PackageTypes AS pt
    ON il.PackageTypeID = pt.PackageTypeID
INNER JOIN Sales.Customers AS c
    ON i.CustomerID = c.CustomerID
INNER JOIN Sales.Customers AS bt
    ON i.BillToCustomerID = bt.CustomerID
WHERE
    CASE
        WHEN il.LastEditedWhen > i.LastEditedWhen THEN il.LastEditedWhen
        ELSE i.LastEditedWhen
    END > CAST('{last_cutoff_ts}' AS TIMESTAMP)
    AND CASE
        WHEN il.LastEditedWhen > i.LastEditedWhen THEN il.LastEditedWhen
        ELSE i.LastEditedWhen
    END <= CAST('{new_cutoff_ts}' AS TIMESTAMP)
ORDER BY i.InvoiceID, il.InvoiceLineID
"""

# COMMAND ----------
# Execute the query and collect the result as a DataFrame
sale_updates_df = spark.sql(query)

# COMMAND ----------
# Display the result in the notebook
display(sale_updates_df)
