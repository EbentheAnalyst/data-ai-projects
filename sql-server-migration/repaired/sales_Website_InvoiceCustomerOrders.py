# Databricks notebook source
# COMMAND ----------
# ----------------------------------------------------------------------
# Setup imports (Databricks provides a Spark session by default)
# ----------------------------------------------------------------------
from pyspark.sql import functions as F

# COMMAND ----------
# ----------------------------------------------------------------------
# Create widgets for scalar input parameters
# ----------------------------------------------------------------------
dbutils.widgets.text("PackedByPersonID", "")
dbutils.widgets.text("InvoicedByPersonID", "")
# COMMAND ----------
# The list of OrderIDs to invoice is passed as a comma‑separated string.
# Example: "1001,1002,1003"
dbutils.widgets.text("OrdersToInvoice", "")

# COMMAND ----------
# ----------------------------------------------------------------------
# Retrieve and convert widget values
# ----------------------------------------------------------------------
packed_by_person_id = int(dbutils.widgets.get("PackedByPersonID"))
invoiced_by_person_id = int(dbutils.widgets.get("InvoicedByPersonID"))
orders_csv = dbutils.widgets.get("OrdersToInvoice").strip()

# COMMAND ----------
# Convert the CSV string into a DataFrame with a single column OrderID (int)
if orders_csv:
    orders_list = [int(x) for x in orders_csv.split(",") if x.strip().isdigit()]
    orders_df = spark.createDataFrame([(oid,) for oid in orders_list], ["OrderID"])
else:
    orders_df = spark.createDataFrame([], ["OrderID"])

# COMMAND ----------
# Register the DataFrame as a temporary view to mimic the TVP @OrdersToInvoice
orders_df.createOrReplaceTempView("OrdersToInvoice")

# COMMAND ----------
# ----------------------------------------------------------------------
# Helper: obtain a starting InvoiceID from the Sequences table (if it exists)
# ----------------------------------------------------------------------
# Databricks does not support the T‑SQL `NEXT VALUE FOR` syntax.
# As an alternative we fetch the current max InvoiceID and add a row number.
seq_start_row = spark.sql(
    "SELECT COALESCE(MAX(InvoiceID), 0) AS max_id FROM Sales.Invoices"
).collect()[0]
# Continue the numbers from the highest one in use; an identity column is the other choice.
seq_start = seq_start_row["max_id"] + 1

# COMMAND ----------
# ----------------------------------------------------------------------
# Begin transactional block (simulated with try / except / finally)
# ----------------------------------------------------------------------
# Capture the latest version timestamps for tables that will be modified.
# These timestamps are used to restore the tables if any step fails.
tables_to_track = [
    "Sales.Invoices",
    "Sales.InvoiceLines",
    "Warehouse.StockItemTransactions",
    "Warehouse.StockItemHoldings",
    "Sales.CustomerTransactions"
]

# COMMAND ----------
history_ts = {}
for tbl in tables_to_track:
    try:
        ts = spark.sql(f"DESCRIBE HISTORY {tbl} LIMIT 1").collect()[0]["timestamp"]
        history_ts[tbl] = ts
    except Exception:
        # Table might be empty or history not available; continue without a timestamp.
        pass

# COMMAND ----------
try:
    # ------------------------------------------------------------------
    # Step 1: Build the InvoicesToGenerate temporary view
    # ------------------------------------------------------------------
    spark.sql(f"""
        WITH OrderDryChiller AS (
            SELECT
                o.OrderID,
                /* Count of non‑chiller items */
                COALESCE(SUM(CASE WHEN si.IsChillerStock = true THEN 0 ELSE 1 END), 0) AS TotalDryItems,
                /* Count of chiller items */
                COALESCE(SUM(CASE WHEN si.IsChillerStock = true THEN 1 ELSE 0 END), 0) AS TotalChillerItems
            FROM OrdersToInvoice oti
            JOIN Sales.Orders o        ON oti.OrderID = o.OrderID
            JOIN Sales.OrderLines ol  ON o.OrderID = ol.OrderID
            JOIN Warehouse.StockItems si ON ol.StockItemID = si.StockItemID
            GROUP BY o.OrderID
        ),
        InvoiceSeq AS (
            SELECT
                OrderID,
                ({seq_start} + ROW_NUMBER() OVER (ORDER BY OrderID) - 1) AS InvoiceID
            FROM OrdersToInvoice
        )
        SELECT
            seq.OrderID,
            seq.InvoiceID,
            d.TotalDryItems,
            d.TotalChillerItems
        FROM InvoiceSeq seq
        JOIN OrderDryChiller d ON seq.OrderID = d.OrderID
    """).createOrReplaceTempView("InvoicesToGenerate")

    # ------------------------------------------------------------------
    # Step 2: Validate that every requested OrderID is eligible for invoicing
    # ------------------------------------------------------------------
    validation_df = spark.sql("""
        SELECT oti.OrderID
        FROM OrdersToInvoice oti
        LEFT JOIN InvoicesToGenerate itg ON oti.OrderID = itg.OrderID
        LEFT JOIN Sales.Orders o ON oti.OrderID = o.OrderID
        LEFT JOIN Sales.Invoices i ON oti.OrderID = i.OrderID
        WHERE itg.OrderID IS NULL OR o.PickingCompletedWhen IS NULL OR i.InvoiceID IS NOT NULL
    """)
    if validation_df.count() > 0:
        raise Exception(
            "At least one order ID either does not exist, is not picked, or is already invoiced"
        )

    # ------------------------------------------------------------------
    # Step 3: Insert rows into Sales.Invoices
    # ------------------------------------------------------------------
    spark.sql(f"""
        INSERT INTO Sales.Invoices
            (InvoiceID, CustomerID, BillToCustomerID, OrderID, DeliveryMethodID, ContactPersonID, AccountsPersonID, SalespersonPersonID,
             PackedByPersonID, InvoiceDate, CustomerPurchaseOrderNumber, IsCreditNote, CreditNoteReason, Comments, DeliveryInstructions,
             InternalComments, TotalDryItems, TotalChillerItems, DeliveryRun, RunPosition, ReturnedDeliveryData, LastEditedBy, LastEditedWhen)
        SELECT
            itg.InvoiceID,
            c.CustomerID,
            c.BillToCustomerID,
            itg.OrderID,
            c.DeliveryMethodID,
            o.ContactPersonID,
            btc.PrimaryContactPersonID,
            o.SalespersonPersonID,
            {packed_by_person_id}               AS PackedByPersonID,
            current_timestamp()                AS InvoiceDate,
            o.CustomerPurchaseOrderNumber,
            false                               AS IsCreditNote,
            NULL                                AS CreditNoteReason,
            NULL                                AS Comments,
            c.DeliveryAddressLine1 || ', ' || c.DeliveryAddressLine2 AS DeliveryInstructions,
            NULL                                AS InternalComments,
            itg.TotalDryItems,
            itg.TotalChillerItems,
            c.DeliveryRun,
            c.RunPosition,
            '{{"Events":[{{"Event":"Ready for collection","EventTime":"' || date_format(current_timestamp(), "yyyy-MM-dd'T'HH:mm:ss")
                || '","ConNote":"EAN-125-' || (itg.InvoiceID + 1050) || '"}}]}}' AS ReturnedDeliveryData,
            {invoiced_by_person_id}             AS LastEditedBy,
            current_timestamp()                AS LastEditedWhen
        FROM InvoicesToGenerate itg
        JOIN Sales.Orders o          ON itg.OrderID = o.OrderID
        JOIN Sales.Customers c       ON o.CustomerID = c.CustomerID
        JOIN Sales.Customers btc    ON btc.CustomerID = c.BillToCustomerID
    """)

    # ------------------------------------------------------------------
    # Step 4: Insert rows into Sales.InvoiceLines
    # ------------------------------------------------------------------
    spark.sql(f"""
        INSERT INTO Sales.InvoiceLines
            (InvoiceID, StockItemID, Description, PackageTypeID, Quantity, UnitPrice, TaxRate, TaxAmount, LineProfit,
             ExtendedPrice, LastEditedBy, LastEditedWhen)
        SELECT
            itg.InvoiceID,
            ol.StockItemID,
            ol.`Description`,
            ol.PackageTypeID,
            ol.PickedQuantity,
            ol.UnitPrice,
            ol.TaxRate,
            ROUND(ol.PickedQuantity * ol.UnitPrice * ol.TaxRate / 100.0, 2)         AS TaxAmount,
            ROUND(ol.PickedQuantity * (ol.UnitPrice - sih.LastCostPrice), 2)       AS LineProfit,
            ROUND(ol.PickedQuantity * ol.UnitPrice, 2) +
                ROUND(ol.PickedQuantity * ol.UnitPrice * ol.TaxRate / 100.0, 2)   AS ExtendedPrice,
            {invoiced_by_person_id}                                                  AS LastEditedBy,
            current_timestamp()                                                     AS LastEditedWhen
        FROM InvoicesToGenerate itg
        JOIN Sales.OrderLines ol      ON itg.OrderID = ol.OrderID
        JOIN Warehouse.StockItems si ON ol.StockItemID = si.StockItemID
        JOIN Warehouse.StockItemHoldings sih ON si.StockItemID = sih.StockItemID
    """)

    # ------------------------------------------------------------------
    # Step 5: Insert rows into Warehouse.StockItemTransactions
    # ------------------------------------------------------------------
    spark.sql(f"""
        INSERT INTO Warehouse.StockItemTransactions
            (StockItemID, TransactionTypeID, CustomerID, InvoiceID, SupplierID, PurchaseOrderID,
             TransactionOccurredWhen, Quantity, LastEditedBy, LastEditedWhen)
        SELECT
            il.StockItemID,
            tt.TransactionTypeID,
            i.CustomerID,
            i.InvoiceID,
            NULL                     AS SupplierID,
            NULL                     AS PurchaseOrderID,
            current_timestamp()     AS TransactionOccurredWhen,
            -il.Quantity             AS Quantity,
            {invoiced_by_person_id} AS LastEditedBy,
            current_timestamp()     AS LastEditedWhen
        FROM InvoicesToGenerate itg
        JOIN Sales.InvoiceLines il   ON itg.InvoiceID = il.InvoiceID
        JOIN Sales.Invoices i        ON il.InvoiceID = i.InvoiceID
        CROSS JOIN (
            SELECT TransactionTypeID
            FROM `Application`.TransactionTypes
            WHERE TransactionTypeName = 'Stock Issue'
        ) tt
    """)

    # ------------------------------------------------------------------
    # Step 6: Update Warehouse.StockItemHoldings (quantity on hand)
    # ------------------------------------------------------------------
    spark.sql("""
        CREATE OR REPLACE TEMP VIEW StockItemTotals AS
        SELECT
            il.StockItemID,
            SUM(il.Quantity) AS TotalQuantity
        FROM Sales.InvoiceLines il
        WHERE il.InvoiceID IN (SELECT InvoiceID FROM InvoicesToGenerate)
        GROUP BY il.StockItemID
    """)

    spark.sql(f"""
        MERGE INTO Warehouse.StockItemHoldings AS target
        USING StockItemTotals AS src
        ON target.StockItemID = src.StockItemID
        WHEN MATCHED THEN UPDATE SET
            target.QuantityOnHand = target.QuantityOnHand - src.TotalQuantity,
            target.LastEditedBy = {invoiced_by_person_id},
            target.LastEditedWhen = current_timestamp()
    """)

    # ------------------------------------------------------------------
    # Step 7: Insert rows into Sales.CustomerTransactions
    # ------------------------------------------------------------------
    spark.sql(f"""
        INSERT INTO Sales.CustomerTransactions
            (CustomerID, TransactionTypeID, InvoiceID, PaymentMethodID, TransactionDate, AmountExcludingTax, TaxAmount,
             TransactionAmount, OutstandingBalance, FinalizationDate, LastEditedBy, LastEditedWhen)
        SELECT
            i.BillToCustomerID                                      AS CustomerID,
            tt.TransactionTypeID                                    AS TransactionTypeID,
            itg.InvoiceID                                           AS InvoiceID,
            NULL                                                    AS PaymentMethodID,
            current_timestamp()                                     AS TransactionDate,
            subtotal.ExcludingTax                                    AS AmountExcludingTax,
            subtotal.TaxAmount                                      AS TaxAmount,
            (subtotal.ExcludingTax + subtotal.TaxAmount)            AS TransactionAmount,
            (subtotal.ExcludingTax + subtotal.TaxAmount)            AS OutstandingBalance,
            NULL                                                    AS FinalizationDate,
            {invoiced_by_person_id}                                 AS LastEditedBy,
            current_timestamp()                                     AS LastEditedWhen
        FROM InvoicesToGenerate itg
        JOIN Sales.Invoices i ON itg.InvoiceID = i.InvoiceID
        CROSS JOIN (
            SELECT TransactionTypeID
            FROM `Application`.TransactionTypes
            WHERE TransactionTypeName = 'Customer Invoice'
        ) tt
        CROSS JOIN LATERAL (
            SELECT
                SUM(il.ExtendedPrice - il.TaxAmount) AS ExcludingTax,
                SUM(il.TaxAmount)                     AS TaxAmount
            FROM Sales.InvoiceLines il
            WHERE il.InvoiceID = itg.InvoiceID
        ) subtotal
    """)

    # ------------------------------------------------------------------
    # All operations succeeded.
    # ------------------------------------------------------------------

except Exception as e:
    # ------------------------------------------------------------------
    # Rollback: restore each modified table to its previous version if a
    # timestamp was captured earlier.
    # ------------------------------------------------------------------
    for tbl, ts in history_ts.items():
        try:
            spark.sql(f"RESTORE TABLE {tbl} TO TIMESTAMP AS OF '{ts}'")
        except Exception as restore_err:
            print(f"Failed to restore {tbl}: {restore_err}")

    # Re‑raise the original exception after attempting restores.
    raise

finally:
    # ------------------------------------------------------------------
    # Cleanup temporary objects
    # ------------------------------------------------------------------
    spark.sql("DROP VIEW IF EXISTS InvoicesToGenerate")
    spark.sql("DROP VIEW IF EXISTS StockItemTotals")
    spark.sql("DROP VIEW IF EXISTS OrdersToInvoice")
