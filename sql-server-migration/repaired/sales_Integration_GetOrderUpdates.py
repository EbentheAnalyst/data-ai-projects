# Databricks notebook source
# COMMAND ----------
# -------------------------------------------------------------------------
# Setup: Create widgets to capture the procedure input parameters.
# -------------------------------------------------------------------------
dbutils.widgets.text("LastCutoff", "", "LastCutoff (datetime)")
dbutils.widgets.text("NewCutoff", "", "NewCutoff (datetime)")

# COMMAND ----------
# -------------------------------------------------------------------------
# Retrieve and parse the widget values.
# Databricks widgets return strings; we keep them as ISO‑8601 timestamps
# that Spark can cast to TIMESTAMP inside the SQL query.
# -------------------------------------------------------------------------
last_cutoff_str = dbutils.widgets.get("LastCutoff")
new_cutoff_str = dbutils.widgets.get("NewCutoff")

# COMMAND ----------
# Basic validation – ensure both values are provided.
if not last_cutoff_str or not new_cutoff_str:
    raise ValueError("Both LastCutoff and NewCutoff parameters must be supplied.")

# COMMAND ----------
# -------------------------------------------------------------------------
# Execute the core SELECT logic from the original T‑SQL procedure.
# Non‑compatible clauses such as `WITH EXECUTE AS OWNER` are omitted and
# documented in this comment.
# -------------------------------------------------------------------------
try:
    order_updates_df = spark.sql(f"""
        SELECT
            CAST(o.OrderDate AS DATE)                AS `Order Date Key`,
            CAST(ol.PickingCompletedWhen AS DATE)    AS `Picked Date Key`,
            o.OrderID                                 AS `WWI Order ID`,
            o.BackorderOrderID                        AS `WWI Backorder ID`,
            ol.`Description`,
            pt.PackageTypeName                        AS Package,
            ol.Quantity                               AS Quantity,
            ol.UnitPrice                              AS `Unit Price`,
            ol.TaxRate                                AS `Tax Rate`,
            ROUND(ol.Quantity * ol.UnitPrice, 2)      AS `Total Excluding Tax`,
            ROUND(ol.Quantity * ol.UnitPrice * ol.TaxRate / 100.0, 2) AS `Tax Amount`,
            ROUND(ol.Quantity * ol.UnitPrice, 2) +
            ROUND(ol.Quantity * ol.UnitPrice * ol.TaxRate / 100.0, 2) AS `Total Including Tax`,
            c.DeliveryCityID                         AS `WWI City ID`,
            c.CustomerID                             AS `WWI Customer ID`,
            ol.StockItemID                           AS `WWI Stock Item ID`,
            o.SalespersonPersonID                    AS `WWI Salesperson ID`,
            o.PickedByPersonID                       AS `WWI Picker ID`,
            CASE
                WHEN ol.LastEditedWhen > o.LastEditedWhen THEN ol.LastEditedWhen
                ELSE o.LastEditedWhen
            END                                      AS `Last Modified When`
        FROM Sales.Orders          AS o
        INNER JOIN Sales.OrderLines AS ol ON o.OrderID = ol.OrderID
        INNER JOIN Warehouse.PackageTypes AS pt ON ol.PackageTypeID = pt.PackageTypeID
        INNER JOIN Sales.Customers AS c ON c.CustomerID = o.CustomerID
        WHERE
            CASE
                WHEN ol.LastEditedWhen > o.LastEditedWhen THEN ol.LastEditedWhen
                ELSE o.LastEditedWhen
            END > CAST('{last_cutoff_str}' AS TIMESTAMP)
            AND
            CASE
                WHEN ol.LastEditedWhen > o.LastEditedWhen THEN ol.LastEditedWhen
                ELSE o.LastEditedWhen
            END <= CAST('{new_cutoff_str}' AS TIMESTAMP)
        ORDER BY o.OrderID
    """)
    
    # Display the result set (equivalent to the final SELECT in the procedure)
    display(order_updates_df)

except Exception as e:
    # Propagate the error after logging; Databricks notebooks will surface it.
    print(f"Error while executing GetOrderUpdates procedure: {e}")
    raise
