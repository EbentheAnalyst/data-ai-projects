# Databricks notebook source
# COMMAND ----------
# -------------------------------------------------------------------
# Procedure: Integration.GetStockHoldingUpdates
# Purpose: Retrieve stock holding details from Warehouse.StockItemHoldings.
# Note: T‑SQL elements such as `EXECUTE AS OWNER`, `SET NOCOUNT ON`,
# and `SET XACT_ABORT ON` have no direct equivalent in Databricks and are
# therefore omitted (commented for documentation).
# -------------------------------------------------------------------

# Execute the core SELECT statement using Spark SQL.
stock_holding_df = spark.sql("""
SELECT
    sih.QuantityOnHand        AS `Quantity On Hand`,
    sih.BinLocation           AS `Bin Location`,
    sih.LastStocktakeQuantity AS `Last Stocktake Quantity`,
    sih.LastCostPrice         AS `Last Cost Price`,
    sih.ReorderLevel          AS `Reorder Level`,
    sih.TargetStockLevel      AS `Target Stock Level`,
    sih.StockItemID           AS `WWI Stock Item ID`
FROM Warehouse.StockItemHoldings AS sih
ORDER BY sih.StockItemID
""")

# COMMAND ----------
# Display the result set (equivalent to the T‑SQL SELECT output).
display(stock_holding_df)
