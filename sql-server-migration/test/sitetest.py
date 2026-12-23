"""Test the converted programs that the website and the loading job call. Every table is put back after each test."""
from canon import cell, summary
from harness import run
from writetest import PutBack

S, DW = "wideworldimporters", "wideworldimportersdw"
ORDERS = """SELECT * FROM VALUES
 (1, 1, 1001, DATE'2016-06-10', 'PO-1', true, 'first', 'door'),
 (2, 401, 2201, DATE'2016-06-11', 'PO-2', false, CAST(NULL AS STRING), CAST(NULL AS STRING))
 AS t(OrderReference, CustomerID, ContactPersonID, ExpectedDeliveryDate, CustomerPurchaseOrderNumber, IsUndersupplyBackordered, Comments, DeliveryInstructions)"""
ORDER_LINES = """SELECT * FROM VALUES
 (1, 1, 'USB missile launcher (Green)', 10), (1, 3, 'Office cube periscope (Black)', 2), (2, 1, 'USB missile launcher (Green)', 5)
 AS t(OrderReference, StockItemID, Description, Quantity)"""
READINGS = """SELECT * FROM VALUES
 (1, 1, TIMESTAMP'2016-06-01 00:00:10', CAST(3.1 AS DECIMAL(18,2))), (2, 2, TIMESTAMP'2016-06-01 00:00:10', CAST(4.2 AS DECIMAL(18,2))),
 (3, 1, TIMESTAMP'2016-06-01 00:00:20', CAST(3.3 AS DECIMAL(18,2))), (4, 9, TIMESTAMP'2016-06-01 00:00:20', CAST(5 AS DECIMAL(18,2)))
 AS t(SensorDataListID, ColdRoomSensorNumber, RecordedWhen, Temperature)"""
ONE = '{"type":"Feature","geometry":{"type":"Point","coordinates":[-89.7600464,50.4742420]},"properties":{"rego":"WWI-321-A","sensor":%d,"when":"2016-06-01T07:00:00","temp":%s}}'
JSON = '{"Recordings":[' + ONE % (1, "3.96") + "," + ONE % (2, "3.98") + "]}"
NEW = "i.OrderID IN (694, 858)"
CASES = {
    "ActivateWebsiteLogon": dict(
        given={"PersonID": 21, "LogonName": "reio.kabin", "InitialPassword": "Str0ng!pass"}, tables=["Application.People"],
        look={"ActivateWebsiteLogon": "SELECT PersonID,IsPermittedToLogon,LogonName,lower(hex(HashedPassword)) h,UserPreferences FROM Application.People WHERE PersonID=21"}),
    "ChangePassword": dict(
        given={"PersonID": 2, "OldPassword": "SQLRocks!00", "NewPassword": "New!pass1"}, tables=["Application.People"],
        look={"ChangePassword": "SELECT PersonID,IsPermittedToLogon,lower(hex(HashedPassword)) h FROM Application.People WHERE PersonID=2"}),
    "RecordColdRoomTemperatures": dict(
        given={"SensorReadingsTable": "readings", "SensorReadings": "readings"}, views={"readings": READINGS, "SensorReadings": READINGS, "sensor_readings": READINGS},
        tables=["Warehouse.ColdRoomTemperatures", "Warehouse.ColdRoomTemperatures_Archive"],
        look={"RecordColdRoomTemperatures": "SELECT ColdRoomSensorNumber,RecordedWhen,Temperature FROM Warehouse.ColdRoomTemperatures ORDER BY 1",
              "RecordColdRoomTemperatures history": "SELECT ColdRoomSensorNumber,RecordedWhen,Temperature FROM Warehouse.ColdRoomTemperatures_Archive WHERE ValidTo>'2016-06-02' AND ValidTo<'9999-01-01' ORDER BY 1,2"}),
    "RecordVehicleTemperature": dict(
        given={"FullSensorDataArray": JSON}, tables=["Warehouse.VehicleTemperatures"],
        look={"RecordVehicleTemperature": "SELECT VehicleRegistration,ChillerSensorNumber,RecordedWhen,Temperature,FullSensorData,IsCompressed FROM Warehouse.VehicleTemperatures WHERE RecordedWhen>='2016-06-01' ORDER BY 2"}),
    "InsertCustomerOrders": dict(
        given={"OrdersCreatedByPersonID": 2, "SalespersonPersonID": 3}, tables=["Sales.Orders", "Sales.OrderLines"],
        views={n: ORDERS for n in ("tvp_orders", "orders", "Orders_input")} | {n: ORDER_LINES for n in ("tvp_orderlines", "order_lines", "orderlines")},
        look={"InsertCustomerOrders orders": "SELECT CustomerID,SalespersonPersonID,ContactPersonID,ExpectedDeliveryDate,CustomerPurchaseOrderNumber,IsUndersupplyBackordered,Comments,DeliveryInstructions,LastEditedBy FROM Sales.Orders WHERE OrderID>73595 ORDER BY 1",
              "InsertCustomerOrders lines": "SELECT o.CustomerID,l.StockItemID,l.Description,l.PackageTypeID,l.Quantity,l.UnitPrice,l.TaxRate,l.PickedQuantity FROM Sales.Orders o JOIN Sales.OrderLines l ON l.OrderID=o.OrderID WHERE o.OrderID>73595 ORDER BY 1,2"}),
    "InvoiceCustomerOrders": dict(
        given={"PackedByPersonID": 2, "InvoicedByPersonID": 3, "OrdersToInvoice": "694,858"},
        before=["UPDATE Sales.OrderLines SET PickedQuantity=Quantity WHERE OrderID IN (694,858)", "UPDATE Sales.Orders SET PickingCompletedWhen=TIMESTAMP'2016-05-31 12:00' WHERE OrderID IN (694,858)"],
        tables=["Sales.Orders", "Sales.OrderLines", "Sales.Invoices", "Sales.InvoiceLines", "Sales.CustomerTransactions", "Warehouse.StockItemTransactions", "Warehouse.StockItemHoldings"],
        look={"InvoiceCustomerOrders invoices": f"SELECT CustomerID,BillToCustomerID,OrderID,DeliveryMethodID,ContactPersonID,AccountsPersonID,SalespersonPersonID,PackedByPersonID,IsCreditNote,DeliveryInstructions,TotalDryItems,TotalChillerItems,DeliveryRun,RunPosition,LastEditedBy FROM Sales.Invoices i WHERE {NEW} ORDER BY OrderID",
              "InvoiceCustomerOrders lines": f"SELECT i.OrderID,l.StockItemID,l.Description,l.PackageTypeID,l.Quantity,l.UnitPrice,l.TaxRate,l.TaxAmount,l.LineProfit,l.ExtendedPrice FROM Sales.Invoices i JOIN Sales.InvoiceLines l ON l.InvoiceID=i.InvoiceID WHERE {NEW} ORDER BY 1,2",
              "InvoiceCustomerOrders stock moves": f"SELECT i.OrderID,t.StockItemID,t.TransactionTypeID,t.CustomerID,t.Quantity FROM Warehouse.StockItemTransactions t JOIN Sales.Invoices i ON i.InvoiceID=t.InvoiceID WHERE {NEW} ORDER BY 1,2",
              "InvoiceCustomerOrders customer": f"SELECT i.OrderID,t.CustomerID,t.TransactionTypeID,t.AmountExcludingTax,t.TaxAmount,t.TransactionAmount,t.OutstandingBalance FROM Sales.CustomerTransactions t JOIN Sales.Invoices i ON i.InvoiceID=t.InvoiceID WHERE {NEW} ORDER BY 1",
              "InvoiceCustomerOrders stock": "SELECT StockItemID,QuantityOnHand FROM Warehouse.StockItemHoldings WHERE StockItemID IN (SELECT StockItemID FROM Sales.OrderLines WHERE OrderID IN (694,858)) ORDER BY 1"}),
}


def site(spark, code, name, base):
    """Run one website program and compare the rows it changed with SQL Server."""
    case = CASES[name]
    spark.sql(f"USE CATALOG {S}")
    for view, query in case.get("views", {}).items():
        spark.sql(f"CREATE OR REPLACE TEMP VIEW {view} AS {query}")
    with PutBack(spark, [f"{S}.{t}" for t in case["tables"]]):
        for sql in case.get("before", []):
            spark.sql(sql)
        out = run(spark, code, S, case["given"])
        spark.sql(f"USE CATALOG {S}")
        got = {k: [[cell(v) for v in r] for r in spark.sql(q).collect()] for k, q in case["look"].items()}
    want = {k: base[k]["data"] for k in case["look"]}
    return {"key": name, "error": out["error"], "exit": out["exit"], "unused": out["unused"], "same": got == want,
            "wrong": {k: got[k][:4] for k in got if got[k] != want[k]}}


def dates(spark, code, base):
    """PopulateDateDimensionForYear for 2017."""
    with PutBack(spark, [f"{DW}.Dimension.Date"]):
        out = run(spark, code, DW, {"YearNumber": 2017})
        df = spark.sql(f"SELECT * FROM {DW}.Dimension.Date WHERE `Date`>='2017-01-01'")
        rows = [tuple(r) for r in df.collect()]
        s = summary(df.columns, rows)
    return {"key": "PopulateDateDimensionForYear", "error": out["error"], "same": s["all"] == base["all"], "rows": s["rows"],
            "first": [str(x) for x in rows[0]] if rows else None}


def lineage(spark, code):
    """GetLineageKey must add one unfinished row and return its key."""
    t = f"{DW}.Integration.Lineage"
    with PutBack(spark, [t]):
        old = spark.sql(f"SELECT max(`Lineage Key`) k FROM {t}").first().k
        out = run(spark, code, DW, {"TableName": "Sale", "NewCutoffTime": "2016-06-02"})
        new = [tuple(r) for r in spark.sql(f"SELECT `Lineage Key`,`Table Name`,`Was Successful`,`Source System Cutoff Time`,`Data Load Completed` IS NULL FROM {t} WHERE `Lineage Key`>{old} OR `Lineage Key` IS NULL").collect()]
    shown = [r for _, rows in out["shown"] for r in rows]
    ok = len(new) == 1 and new[0][0] is not None and [cell(x) for x in new[0][1:]] == ["Sale", "0", "2016-06-02 00:00:00.000000", "1"] and (new[0][0],) in shown
    return {"key": "GetLineageKey", "error": out["error"], "same": ok, "new": [[str(x) for x in r] for r in new], "shown": [str(x) for x in shown][:3]}
