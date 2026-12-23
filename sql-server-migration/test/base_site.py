import sys,json
from sq import con; from canon import summary,cell
C=con('WideWorldImporters'); c=C.cursor(); out={}
def q(s):
    c.execute(s)
    while c.description is None:
        if not c.nextset(): return [],[]
    return [d[0] for d in c.description],c.fetchall()
def rows(k,s,show=True):
    h,r=q(s); out[k]=dict(columns=h,data=[[cell(x) for x in y] for y in r]); print(k,len(r)); [print('  ',x) for x in out[k]['data'][:6]] if show else 0
print(q("select top 2 PersonID,FullName,LogonName,IsPermittedToLogon,HashedPassword from Application.People where IsPermittedToLogon=1 and PersonID>1 order by PersonID"))
print(q("select PersonID, case when HashedPassword=HASHBYTES(N'SHA2_256', N'SQLRocks!00'+FullName) then 1 else 0 end from Application.People where PersonID in (2,3,4)"))
T=lambda s: 'BEGIN TRAN;'+s+';ROLLBACK;'
base="SET NOCOUNT ON;"
rows('ActivateWebsiteLogon',base+T("EXEC Website.ActivateWebsiteLogon 21,N'reio.kabin',N'Str0ng!pass'; SELECT PersonID,IsPermittedToLogon,LogonName,HashedPassword,UserPreferences FROM Application.People WHERE PersonID=21"))
rows('ChangePassword',base+T("EXEC Website.ChangePassword 2,N'SQLRocks!00',N'New!pass1'; SELECT PersonID,IsPermittedToLogon,HashedPassword FROM Application.People WHERE PersonID=2"))
rows('RecordColdRoomTemperatures',"SET NOCOUNT ON; DECLARE @s Website.SensorDataList; INSERT @s(ColdRoomSensorNumber,RecordedWhen,Temperature) VALUES(1,'2016-06-01 00:00:10',3.1),(2,'2016-06-01 00:00:10',4.2),(1,'2016-06-01 00:00:20',3.3),(9,'2016-06-01 00:00:20',5); EXEC Website.RecordColdRoomTemperatures @s; SELECT ColdRoomSensorNumber,RecordedWhen,Temperature FROM Warehouse.ColdRoomTemperatures ORDER BY 1")
rows('RecordColdRoomTemperatures history',"SELECT ColdRoomSensorNumber,RecordedWhen,Temperature FROM Warehouse.ColdRoomTemperatures_Archive WHERE ValidTo>'2016-06-02' ORDER BY 1,2")
J='{"Recordings":[{"type":"Feature","geometry":{"type":"Point","coordinates":[-89.7600464,50.4742420]},"properties":{"rego":"WWI-321-A","sensor":1,"when":"2016-06-01T07:00:00","temp":3.96}},{"type":"Feature","geometry":{"type":"Point","coordinates":[-89.7600464,50.4742420]},"properties":{"rego":"WWI-321-A","sensor":2,"when":"2016-06-01T07:00:00","temp":3.98}}]}'
rows('RecordVehicleTemperature',f"SET NOCOUNT ON; EXEC Website.RecordVehicleTemperature N'{J}'; SELECT VehicleRegistration,ChillerSensorNumber,RecordedWhen,Temperature,FullSensorData,IsCompressed FROM Warehouse.VehicleTemperatures WHERE RecordedWhen>='2016-06-01' ORDER BY 2")
O="DECLARE @o Website.OrderList,@l Website.OrderLineList; INSERT @o(OrderReference,CustomerID,ContactPersonID,ExpectedDeliveryDate,CustomerPurchaseOrderNumber,IsUndersupplyBackordered,Comments,DeliveryInstructions) VALUES(1,1,1001,'2016-06-10','PO-1',1,N'first',N'door'),(2,401,2201,'2016-06-11','PO-2',0,NULL,NULL); INSERT @l(OrderReference,StockItemID,Description,Quantity) VALUES(1,1,N'USB missile launcher (Green)',10),(1,3,N'Office cube periscope (Black)',2),(2,1,N'USB missile launcher (Green)',5);"
rows('InsertCustomerOrders orders',"SET NOCOUNT ON; DECLARE @m int=(SELECT MAX(OrderID) FROM Sales.Orders);"+O+"EXEC Website.InsertCustomerOrders @o,@l,2,3; SELECT CustomerID,SalespersonPersonID,ContactPersonID,ExpectedDeliveryDate,CustomerPurchaseOrderNumber,IsUndersupplyBackordered,Comments,DeliveryInstructions,LastEditedBy FROM Sales.Orders WHERE OrderID>@m ORDER BY 1")
rows('InsertCustomerOrders lines',"SELECT o.CustomerID,l.StockItemID,l.Description,l.PackageTypeID,l.Quantity,l.UnitPrice,l.TaxRate,l.PickedQuantity FROM Sales.Orders o JOIN Sales.OrderLines l ON l.OrderID=o.OrderID WHERE o.OrderID>73595 ORDER BY 1,2")
h,r=q("SELECT TOP 2 o.OrderID FROM Sales.Orders o WHERE NOT EXISTS(SELECT 1 FROM Sales.Invoices i WHERE i.OrderID=o.OrderID) AND o.OrderID<=73595 ORDER BY 1"); ids=[x[0] for x in r]; print(ids)
a,b=ids
rows('InvoiceCustomerOrders invoices',f"SET NOCOUNT ON; UPDATE Sales.OrderLines SET PickedQuantity=Quantity WHERE OrderID IN({a},{b}); UPDATE Sales.Orders SET PickingCompletedWhen='2016-05-31 12:00' WHERE OrderID IN({a},{b}); DECLARE @i Website.OrderIDList; INSERT @i VALUES({a}),({b}); EXEC Website.InvoiceCustomerOrders @i,2,3; SELECT CustomerID,BillToCustomerID,OrderID,DeliveryMethodID,ContactPersonID,AccountsPersonID,SalespersonPersonID,PackedByPersonID,IsCreditNote,DeliveryInstructions,TotalDryItems,TotalChillerItems,DeliveryRun,RunPosition,LastEditedBy FROM Sales.Invoices WHERE OrderID IN({a},{b}) ORDER BY OrderID")
rows('invoice delivery data',f"SELECT ReturnedDeliveryData FROM Sales.Invoices WHERE OrderID IN({a},{b}) ORDER BY OrderID")
rows('InvoiceCustomerOrders lines',f"SELECT i.OrderID,l.StockItemID,l.Description,l.PackageTypeID,l.Quantity,l.UnitPrice,l.TaxRate,l.TaxAmount,l.LineProfit,l.ExtendedPrice FROM Sales.Invoices i JOIN Sales.InvoiceLines l ON l.InvoiceID=i.InvoiceID WHERE i.OrderID IN({a},{b}) ORDER BY 1,2")
rows('InvoiceCustomerOrders stock moves',f"SELECT i.OrderID,t.StockItemID,t.TransactionTypeID,t.CustomerID,t.Quantity FROM Warehouse.StockItemTransactions t JOIN Sales.Invoices i ON i.InvoiceID=t.InvoiceID WHERE i.OrderID IN({a},{b}) ORDER BY 1,2")
rows('InvoiceCustomerOrders customer',f"SELECT i.OrderID,t.CustomerID,t.TransactionTypeID,t.AmountExcludingTax,t.TaxAmount,t.TransactionAmount,t.OutstandingBalance FROM Sales.CustomerTransactions t JOIN Sales.Invoices i ON i.InvoiceID=t.InvoiceID WHERE i.OrderID IN({a},{b}) ORDER BY 1")
rows('InvoiceCustomerOrders stock',f"SELECT StockItemID,QuantityOnHand FROM Warehouse.StockItemHoldings WHERE StockItemID IN (SELECT StockItemID FROM Sales.OrderLines WHERE OrderID IN({a},{b})) ORDER BY 1")
json.dump(out,open('../results/base_site.json','w'))
