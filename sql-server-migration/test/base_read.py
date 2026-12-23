import sys,json,time
from sq import con; from canon import summary
out={}
W=[('week','2016-05-24','2016-06-01'),('early','2013-06-30','2014-07-02')]
def run(db,q):
    c=con(db).cursor(); t=time.time(); c.execute(q); 
    while c.description is None:
        if not c.nextset(): return None
    r=c.fetchall(); return summary([d[0] for d in c.description],r),round(time.time()-t,1),r[:1]
for n in 'City Customer Employee Movement Order PaymentMethod Purchase Sale StockItem Supplier TransactionType Transaction'.split():
    for w,a,b in W:
        r=run('WideWorldImporters',f"EXEC Integration.Get{n}Updates '{a}','{b}'"); out[f'Get{n}Updates {w}']=r[0]; print(n,w,r[0]['rows'],r[1],flush=True)
def one(k,db,q):
    r=run(db,q); out[k]=r[0]; print(k,r[0]['rows'],r[1],str(r[2])[:200],flush=True)
one('GetStockHoldingUpdates','WideWorldImporters','EXEC Integration.GetStockHoldingUpdates')
for v in ('Customers','Suppliers','VehicleTemperatures'): one('Website.'+v,'WideWorldImporters',f'SELECT * FROM Website.{v}')
for p,s in [('SearchForCustomers','Tailspin'),('SearchForCustomers','tailspin'),('SearchForPeople','Kayla'),('SearchForStockItems','USB'),('SearchForStockItemsByTags','Vintage'),('SearchForSuppliers','con'),('SearchForCustomers','zzzz')]:
    one(f'{p} {s}','WideWorldImporters',f"EXEC Website.{p} N'{s}', 10")
one('CalculateCustomerPrice','WideWorldImporters',"""SELECT c.CustomerID, si.StockItemID, d.D, Website.CalculateCustomerPrice(c.CustomerID, si.StockItemID, d.D) AS Price
FROM (SELECT CustomerID FROM Sales.Customers WHERE CustomerID IN (1,2,401,402,801,802,0)) c CROSS JOIN Warehouse.StockItems si CROSS JOIN (VALUES (CAST('2015-06-15' AS date)),('2016-02-15'),('2016-05-15')) d(D)""")
one('GetLastETLCutoffTime','WideWorldImportersDW',"EXEC Integration.GetLastETLCutoffTime 'Sale'")
one('GenerateDateDimensionColumns','WideWorldImportersDW',"SELECT g.* FROM (SELECT DISTINCT [Date] D FROM Dimension.[Date]) x CROSS APPLY Integration.GenerateDateDimensionColumns(x.D) g")
json.dump(out,open('../results/base_read.json','w'))
