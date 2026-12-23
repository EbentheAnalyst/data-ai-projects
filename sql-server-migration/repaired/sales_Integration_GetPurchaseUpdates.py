# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: import needed libraries and define input widgets
# ------------------------------------------------------------
import datetime

# COMMAND ----------
# Create widgets for the procedure parameters (provide defaults in ISO format)
dbutils.widgets.text("LastCutoff", "2000-01-01T00:00:00.0000000")
dbutils.widgets.text("NewCutoff", "2100-01-01T00:00:00.0000000")

# COMMAND ----------
# ------------------------------------------------------------
# Retrieve and convert the widget values to Spark‑compatible timestamps
# ------------------------------------------------------------
# The widgets return strings; we keep them as is because Spark SQL can
# cast ISO‑8601 strings to TIMESTAMP automatically.
last_cutoff_str = dbutils.widgets.get("LastCutoff")   # e.g. "2023-07-01T00:00:00.0000000"
new_cutoff_str = dbutils.widgets.get("NewCutoff")   # e.g. "2023-07-31T23:59:59.9999999"

# COMMAND ----------
# ------------------------------------------------------------
# Build and run the query that corresponds to the stored procedure
# ------------------------------------------------------------
# NOTE:
# - Square brackets in the original T‑SQL are replaced with backticks.
# - The CASE expression that determines the “Last Modified When” column
#   is duplicated in the WHERE clause because Spark SQL cannot reference
#   a SELECT alias in the same statement.
# - The SELECT returns a DataFrame that can be displayed or further
#   processed; the original RETURN 0 is ignored because it has no meaning
#   in a Databricks notebook.
purchase_updates_df = spark.sql(f"""
SELECT
    CAST(po.OrderDate AS DATE)                                 AS `Date Key`,
    po.PurchaseOrderID                                        AS `WWI Purchase Order ID`,
    pol.OrderedOuters                                         AS `Ordered Outers`,
    pol.OrderedOuters * si.QuantityPerOuter                    AS `Ordered Quantity`,
    pol.ReceivedOuters                                        AS `Received Outers`,
    pt.PackageTypeName                                        AS Package,
    pol.IsOrderLineFinalized                                   AS `Is Order Finalized`,
    po.SupplierID                                             AS `WWI Supplier ID`,
    pol.StockItemID                                           AS `WWI Stock Item ID`,
    CASE
        WHEN pol.LastEditedWhen > po.LastEditedWhen
            THEN pol.LastEditedWhen
        ELSE po.LastEditedWhen
    END                                                       AS `Last Modified When`
FROM Purchasing.PurchaseOrders AS po
INNER JOIN Purchasing.PurchaseOrderLines AS pol
    ON po.PurchaseOrderID = pol.PurchaseOrderID
INNER JOIN Warehouse.StockItems AS si
    ON pol.StockItemID = si.StockItemID
INNER JOIN Warehouse.PackageTypes AS pt
    ON pol.PackageTypeID = pt.PackageTypeID
WHERE
    (CASE
        WHEN pol.LastEditedWhen > po.LastEditedWhen
            THEN pol.LastEditedWhen
        ELSE po.LastEditedWhen
    END) > TIMESTAMP('{last_cutoff_str}')
    AND
    (CASE
        WHEN pol.LastEditedWhen > po.LastEditedWhen
            THEN pol.LastEditedWhen
        ELSE po.LastEditedWhen
    END) <= TIMESTAMP('{new_cutoff_str}')
ORDER BY po.PurchaseOrderID
""")

# COMMAND ----------
# ------------------------------------------------------------
# Display the result (equivalent to the SELECT output of the procedure)
# ------------------------------------------------------------
display(purchase_updates_df)
