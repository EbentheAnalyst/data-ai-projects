# Databricks notebook source
# COMMAND ----------
# ------------------------------------------------------------
# Setup: define widgets for scalar input parameters
# ------------------------------------------------------------
dbutils.widgets.text("OrdersCreatedByPersonID", "")
dbutils.widgets.text("SalespersonPersonID", "")

# COMMAND ----------
# Retrieve widget values and convert to appropriate Python types
orders_created_by_person_id = int(dbutils.widgets.get("OrdersCreatedByPersonID"))
salesperson_person_id = int(dbutils.widgets.get("SalespersonPersonID"))

# COMMAND ----------
# ------------------------------------------------------------
# Note on table‑valued parameters (TVPs)
# ------------------------------------------------------------
# In the original T‑SQL procedure the parameters @Orders and @OrderLines are
# READONLY table‑valued parameters. In Databricks they can be supplied as
# temporary views (or Delta tables) that are created before this notebook runs.
# Here we assume they are materialised as the following Spark temporary views:
#   - tvp_orders      (matches the schema of Website.OrderList)
#   - tvp_orderlines  (matches the schema of Website.OrderLineList)
# If they are provided as Pandas DataFrames, you can register them as temp views:
#   df_orders.createOrReplaceTempView("tvp_orders")
#   df_orderlines.createOrReplaceTempView("tvp_orderlines")
# ------------------------------------------------------------

# ------------------------------------------------------------
# Capture pre‑update timestamps for rollback (Delta history)
# ------------------------------------------------------------
def _get_latest_timestamp(table_name: str):
    """Return the timestamp of the most recent version of a Delta table."""
    try:
        hist_df = spark.sql(f"DESCRIBE HISTORY {table_name} LIMIT 1")
        ts = hist_df.collect()[0]["timestamp"]
        return ts
    except Exception:
        return None

# COMMAND ----------
orders_hist_ts = _get_latest_timestamp("Sales.Orders")
orderlines_hist_ts = _get_latest_timestamp("Sales.OrderLines")

# COMMAND ----------
# ------------------------------------------------------------
# Create a helper DataFrame that assigns a new OrderID to each
# input order reference using a Delta sequence.
# ------------------------------------------------------------
# Databricks supports SQL sequences via NEXT VALUE FOR. The expression
# can be used directly in a SELECT statement, generating one value per row.
# We create a temporary view OrdersToGenerate that contains:
#   - OrderReference (from the TVP)
#   - OrderID       (generated from the sequence Sequences.OrderID)
# ------------------------------------------------------------
last_order = spark.sql("SELECT COALESCE(MAX(OrderID), 0) FROM Sales.Orders").first()[0]
spark.sql(f"""
CREATE OR REPLACE TEMP VIEW OrdersToGenerate AS
SELECT
    o.OrderReference,
    {last_order} + ROW_NUMBER() OVER (ORDER BY o.OrderReference) AS OrderID
FROM tvp_orders o
""")

# COMMAND ----------
# ------------------------------------------------------------
# Begin transactional‑style block using try / except / finally
# ------------------------------------------------------------
try:
    # --------------------------------------------------------
    # Insert parent orders into Sales.Orders
    # --------------------------------------------------------
    spark.sql(f"""
    INSERT INTO Sales.Orders (
        OrderID,
        CustomerID,
        SalespersonPersonID,
        PickedByPersonID,
        ContactPersonID,
        BackorderOrderID,
        OrderDate,
        ExpectedDeliveryDate,
        CustomerPurchaseOrderNumber,
        IsUndersupplyBackordered,
        Comments,
        DeliveryInstructions,
        PickingCompletedWhen,
        LastEditedBy,
        LastEditedWhen
    )
    SELECT
        otg.OrderID,
        o.CustomerID,
        {salesperson_person_id}                AS SalespersonPersonID,
        NULL                                    AS PickedByPersonID,
        o.ContactPersonID,
        NULL                                    AS BackorderOrderID,
        current_timestamp()                    AS OrderDate,
        o.ExpectedDeliveryDate,
        o.CustomerPurchaseOrderNumber,
        o.IsUndersupplyBackordered,
        o.Comments,
        o.DeliveryInstructions,
        NULL                                    AS PickingCompletedWhen,
        {orders_created_by_person_id}          AS LastEditedBy,
        current_timestamp()                    AS LastEditedWhen
    FROM OrdersToGenerate otg
    INNER JOIN tvp_orders o
        ON otg.OrderReference = o.OrderReference
    """)

    # --------------------------------------------------------
    # Insert order lines into Sales.OrderLines
    # --------------------------------------------------------
    spark.sql(f"""
    INSERT INTO Sales.OrderLines (
        OrderID,
        StockItemID,
        Description,
        PackageTypeID,
        Quantity,
        UnitPrice,
        TaxRate,
        PickedQuantity,
        PickingCompletedWhen,
        LastEditedBy,
        LastEditedWhen
    )
    SELECT
        otg.OrderID,
        ol.StockItemID,
        ol.Description,
        si.UnitPackageID,
        ol.Quantity,
        Website.CalculateCustomerPrice(o.CustomerID, ol.StockItemID, current_date()) AS UnitPrice,
        si.TaxRate,
        0                                   AS PickedQuantity,
        NULL                                AS PickingCompletedWhen,
        {orders_created_by_person_id}      AS LastEditedBy,
        current_timestamp()                AS LastEditedWhen
    FROM OrdersToGenerate otg
    INNER JOIN tvp_orderlines ol
        ON otg.OrderReference = ol.OrderReference
    INNER JOIN tvp_orders o
        ON ol.OrderReference = o.OrderReference
    INNER JOIN Warehouse.StockItems si
        ON ol.StockItemID = si.StockItemID
    """)
except Exception as e:
    # --------------------------------------------------------
    # Rollback logic: restore Orders and OrderLines to their
    # previous Delta versions if history timestamps were captured.
    # --------------------------------------------------------
    if orders_hist_ts is not None:
        spark.sql(f"RESTORE TABLE Sales.Orders TO TIMESTAMP AS OF '{orders_hist_ts}'")
    if orderlines_hist_ts is not None:
        spark.sql(f"RESTORE TABLE Sales.OrderLines TO TIMESTAMP AS OF '{orderlines_hist_ts}'")
    # Re‑raise the exception after attempting rollback
    raise e
finally:
    # No view drop here; view is needed for the final SELECT below.
    pass

# COMMAND ----------
# ------------------------------------------------------------
# Return the newly created orders (mirrors the final SELECT in T‑SQL)
# ------------------------------------------------------------
result_df = spark.sql(f"""
SELECT *
FROM Sales.Orders
WHERE OrderID IN (SELECT OrderID FROM OrdersToGenerate)
""")
display(result_df)

# COMMAND ----------
# ------------------------------------------------------------
# Clean‑up temporary view after its use
# ------------------------------------------------------------
spark.sql("DROP VIEW IF EXISTS OrdersToGenerate")
