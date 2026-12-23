# Databricks notebook source
"""The notebook cells that ran the tests, in order and as they ran. They are working notes, not a library.

Outcomes are in results/run_outcomes.json. The comparison code itself is easier to read in canon.py, harness.py,
readtest.py, writetest.py and sitetest.py, and the final version of every fix is in repair/fixes.py.
"""

# COMMAND ----------

import os,shutil,json
os.makedirs(VOL+'tests',exist_ok=True)
for f in ('canon.py','harness.py','readtest.py','writetest.py'): shutil.copyfile('/tmp/wwi/'+f, VOL+'tests/'+f)
open(VOL+'tests/B.json','w').write(json.dumps({'B':B,'MB':MB}))
print(os.listdir(VOL+'tests'), R, VOL)

# COMMAND ----------

import os, sys, json, time, shutil, base64, re, traceback
from databricks.sdk import WorkspaceClient
from databricks.sdk.service.workspace import ExportFormat
w=WorkspaceClient(); api=w.api_client.do
R='/Workspace/Users/'+w.current_user.me().user_name+'/genie-migrate'; W=R+'/lakebridge'; VOL='/Volumes/wideworldimporters/loading/files/'
os.makedirs('/tmp/wwi',exist_ok=True)
for f in os.listdir(VOL+'tests'): shutil.copyfile(VOL+'tests/'+f,'/tmp/wwi/'+f)
s=open('/tmp/wwi/harness.py').read()
if 'out["env"]' not in s:
  s=s.replace('    try:\n        exec(compile(code, "converted", "exec"), {"spark": spark, "dbutils": tools, "display": display, "__name__": "__main__"})','    env = out["env"] = {"spark": spark, "dbutils": tools, "display": display, "__name__": "__main__"}\n    try:\n        exec(compile(code, "converted", "exec"), env)')
  open('/tmp/wwi/harness.py','w').write(s)
print('out["env"]' in s)
if '/tmp/wwi' not in sys.path: sys.path.insert(0,'/tmp/wwi')
import canon, harness, readtest, writetest
J=json.load(open('/tmp/wwi/B.json')); B,MB=J['B'],J['MB']
def convert(inp,out,name):
    w.workspace.mkdirs(out)
    return api('POST','/api/2.1/jobs/runs/submit',body={'run_name':name,'tasks':[{'task_key':'switch','max_retries':0,'notebook_task':{'notebook_path':W+'/switch/notebooks/00_main','base_parameters':{'input_dir':inp,'output_dir':out,'source_tech':'mssql','catalog':'wideworldimporters','schema':'switch','foundation_model':'databricks-gpt-oss-120b','switch_config_path':W+'/switch/resources/switch_config.yml'}}}]})
MAIN='lakebridge_switch_20261223184623_fmpn'
def load_c():
  global C
  C={}
  for t in sorted(x.tableName for x in spark.sql('SHOW TABLES IN wideworldimporters.switch').collect() if x.tableName.startswith('lakebridge_switch')):
    if t<MAIN: continue
    for r in spark.table('wideworldimporters.switch.'+t).collect():
      k=os.path.basename(r.input_file_path)[:-4]
      if t==MAIN or r.result_content: C[k]=r
  print(len(C), sum(r.result_content is not None for r in C.values()))
print(len(B),len(MB), MB)

# COMMAND ----------

open('/tmp/wwi/sitetest.py','w').write(r'''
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
        look={"ActivateWebsiteLogon": "SELECT PersonID,IsPermittedToLogon,LogonName,lower(regexp_replace(HashedPassword,'^0x','')) h,UserPreferences FROM Application.People WHERE PersonID=21"}),
    "ChangePassword": dict(
        given={"PersonID": 2, "OldPassword": "SQLRocks!00", "NewPassword": "New!pass1"}, tables=["Application.People"],
        look={"ChangePassword": "SELECT PersonID,IsPermittedToLogon,lower(regexp_replace(HashedPassword,'^0x','')) h FROM Application.People WHERE PersonID=2"}),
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
    want = {k: base[k] for k in case["look"]}
    return {"key": name, "error": out["error"], "exit": out["exit"], "unused": out["unused"], "same": got == want,
            "wrong": {k: got[k][:4] for k in got if got[k] != want[k]}}


def dates(spark, code, base):
    with PutBack(spark, [f"{DW}.Dimension.Date"]):
        out = run(spark, code, DW, {"YearNumber": 2017})
        df = spark.sql(f"SELECT * FROM {DW}.Dimension.Date WHERE `Date`>='2017-01-01'")
        rows = [tuple(r) for r in df.collect()]
        s = summary(df.columns, rows)
    return {"key": "PopulateDateDimensionForYear", "error": out["error"], "same": s["all"] == base, "rows": s["rows"],
            "first": [str(x) for x in rows[0]] if rows else None}


def lineage(spark, code):
    t = f"{DW}.Integration.Lineage"
    with PutBack(spark, [t]):
        old = spark.sql(f"SELECT max(`Lineage Key`) k FROM {t}").first().k
        out = run(spark, code, DW, {"TableName": "Sale", "NewCutoffTime": "2016-06-02"})
        new = [tuple(r) for r in spark.sql(f"SELECT `Lineage Key`,`Table Name`,`Was Successful`,`Source System Cutoff Time`,`Data Load Completed` IS NULL FROM {t} WHERE `Lineage Key`>{old} OR `Lineage Key` IS NULL").collect()]
    shown = [r for _, rows in out["shown"] for r in rows]
    ok = len(new) == 1 and new[0][0] is not None and [cell(x) for x in new[0][1:]] == ["Sale", "0", "2016-06-02 00:00:00.000000", "1"] and (new[0][0],) in shown
    return {"key": "GetLineageKey", "error": out["error"], "same": ok, "new": [[str(x) for x in r] for r in new], "shown": [str(x) for x in shown][:3]}
''')
SB=json.loads(r'''{"ActivateWebsiteLogon":[["21","1","reio.kabin","ec7c1bf7b057ffb31c66f9738557256fb43c28f8a1080fc4db12744702d30c79","{\"theme\":\"blitzer\",\"dateFormat\":\"yy-mm-dd\",\"timeZone\": \"PST\",\"table\":{\"pagingType\":\"full_numbers\",\"pageLength\": 25},\"favoritesOnDashboard\":true}"]],"ChangePassword":[["2","1","e13d9c433f65be2f25780cc8c890d5f72cee7016072562afabff8f9ca81839d7"]],"RecordColdRoomTemperatures":[["1","2016-06-01 00:00:20.000000","3.3"],["2","2016-06-01 00:00:10.000000","4.2"],["3","2016-05-31 23:59:24.000000","3"],["4","2016-05-31 23:59:24.000000","3.58"],["9","2016-06-01 00:00:20.000000","5"]],"RecordColdRoomTemperatures history":[["1","2016-05-31 23:59:24.000000","3.72"],["1","2016-06-01 00:00:10.000000","3.1"],["2","2016-05-31 23:59:24.000000","4.7"]],"RecordVehicleTemperature":[["WWI-321-A","1","2016-06-01 07:00:00.000000","3.96","{\"type\":\"Feature\",\"geometry\":{\"type\":\"Point\",\"coordinates\":[-89.7600464,50.4742420]},\"properties\":{\"rego\":\"WWI-321-A\",\"sensor\":1,\"when\":\"2016-06-01T07:00:00\",\"temp\":3.96}}","0"],["WWI-321-A","2","2016-06-01 07:00:00.000000","3.98","{\"type\":\"Feature\",\"geometry\":{\"type\":\"Point\",\"coordinates\":[-89.7600464,50.4742420]},\"properties\":{\"rego\":\"WWI-321-A\",\"sensor\":2,\"when\":\"2016-06-01T07:00:00\",\"temp\":3.98}}","0"]],"InsertCustomerOrders orders":[["1","3","1001","2016-06-10 00:00:00.000000","PO-1","1","first","door","2"],["401","3","2201","2016-06-11 00:00:00.000000","PO-2","0","NULL","NULL","2"]],"InsertCustomerOrders lines":[["1","1","USB missile launcher (Green)","7","10","25","15","0"],["1","3","Office cube periscope (Black)","7","2","18.5","15","0"],["401","1","USB missile launcher (Green)","7","5","25","15","0"]],"InvoiceCustomerOrders invoices":[["430","401","694","3","2059","2001","13","2","0","Unit 63, 506 Dikshit Lane","1","0","","","3"],["197","1","858","3","1393","1001","13","2","0","Suite 176, 103 Pulido Road","1","0","","","3"]],"InvoiceCustomerOrders lines":[["694","78","\"The Gu\" red shirt XML tag t-shirt (White) XS","7","120","18","15","324","1320","2484"],["858","86","\"The Gu\" red shirt XML tag t-shirt (White) 5XL","7","108","18","15","291.6","1080","2235.6"]],"InvoiceCustomerOrders stock moves":[["694","78","10","430","-120"],["858","86","10","197","-108"]],"InvoiceCustomerOrders customer":[["694","401","1","2160","324","2484","2484"],["858","1","1","1944","291.6","2235.6","2235.6"]],"InvoiceCustomerOrders stock":[["78","-104"],["86","-105"]]}''')
import importlib, sitetest; importlib.reload(sitetest)
BACK={} ; READ={}; SITE={}
ORD={'Movement':'WWI Stock Item Transaction ID','Order':'WWI Order ID','Purchase':'WWI Purchase Order ID','Sale':'WWI Invoice ID'}
WORDS={'SearchForCustomers':['Tailspin','tailspin','zzzz'],'SearchForPeople':['Kayla'],'SearchForStockItems':['USB'],'SearchForStockItemsByTags':['Vintage'],'SearchForSuppliers':['con']}
def test(k, code, store=READ, windows=True):
  n=k.split('_',2)[-1]; cat='wideworldimporters' if k.startswith('sales') else 'wideworldimportersdw'; t=time.time()
  try:
    if n.startswith('Get') and n.endswith('Updates'):
      e=n[3:-7]; col=ORD.get(e, None if e in('StockHolding','Transaction') else 'Valid From')
      r=[readtest.check(spark,code,cat,q,B.get(q),col) for q in B if q.split(' ')[0]==n and '..' not in q]
    elif n.startswith('Search'): r=[readtest.check(spark,code,cat,n+' '+x,None) for x in WORDS[n]]
    elif n=='GetLastETLCutoffTime': r=[readtest.check(spark,code,cat,n,B[n])]
    elif n in sitetest.CASES: r=[sitetest.site(spark,code,n,SB)]
    elif n=='PopulateDateDimensionForYear': r=[sitetest.dates(spark,code,'3c284b49dbbb')]
    elif n=='GetLineageKey': r=[sitetest.lineage(spark,code)]
    else: return
  except Exception as x: r=[{'key':n,'error':'HARNESS '+repr(x)[:500]}]
  store[k]=r
  for x in r: print(round(time.time()-t),'s',json.dumps({a:b for a,b in x.items() if b not in (None,[],{})},default=str)[:900])
load_c()
print([k for k,r in C.items() if r.result_python_parse_error or r.result_sql_parse_errors])

# COMMAND ----------

# Final test runner: quiet, covers every kind of program
import io, contextlib, hashlib, datetime as dt
from canon import cell, summary
for s_ in ('Integration','Website'): spark.sql(f'CREATE SCHEMA IF NOT EXISTS wideworldimporters.{s_}')
PRICES=[(c,i,d,{(401,1,'2016-02-15'):'2.5',(1,1,'2016-05-15'):'3.75'}.get((c,i,d),{1:'25',3:'18.5',80:'18',150:'16',220:'8.55'}[i])) for c in (1,401,802) for i in (1,3,80,150,220) for d in ('2015-06-15','2016-02-15','2016-05-15')]
JS={"SearchForCustomers Tailspin":["7622c01a1083","d944d4c53207",10],"SearchForCustomers tailspin":["7622c01a1083","d944d4c53207",10],"SearchForPeople Kayla":["cfa763ceff10","43f968cda344",1],"SearchForStockItems USB":["30b345acb3f7","8595fd26d863",10],"SearchForStockItemsByTags Vintage":["a2dc0320d7bc","8f0405951116",4],"SearchForSuppliers con":["007a8756e7da","4bd1e54f7b8b",2],"SearchForCustomers zzzz":[None,"4f53cda18c2b",0]}
DAYS=[f'{y}-{m:02d}-{d}' for y in (2013,2014,2015,2016) for m,d in ((1,1),(1,2),(1,5),(2,28),(6,15),(10,31),(11,1),(12,28),(12,31))]
def leaves(x):
  if isinstance(x,dict): return [y for v in x.values() for y in leaves(v)]
  if isinstance(x,(list,tuple)): return [y for v in x for y in leaves(v)]
  return [] if x is None else [str(x)]
hh=lambda o: hashlib.sha256(json.dumps(o).encode()).hexdigest()[:12]
def search(code,q,given,printed):
  buf=io.StringIO()
  with contextlib.redirect_stdout(buf): out=harness.run(spark,code,'wideworldimporters',given)
  want=JS[q]; r={'key':q,'error':out['error'],'same':False,'form':None}
  texts=[buf.getvalue()]+[str(x) for c,rs in out['shown'] for row in rs if len(row)==1 for x in row]+([str(out['exit'])] if out['exit'] else [])
  for t in texts:
    for m in re.findall(r'\{.*\}|\[.*\]',t,re.S):
      try: o=json.loads(m)
      except Exception: continue
      rows=list(o.values())[0] if isinstance(o,dict) and len(o)==1 else o
      if isinstance(rows,list):
        exact=hashlib.sha256(json.dumps(o,sort_keys=True).encode()).hexdigest()[:12]==want[0]
        if hh(sorted(sorted(leaves(x)) for x in rows))==want[1]: r.update(same=True,form='same JSON' if exact else 'JSON, different layout'); return r
  for c,rs in out['shown']:
    if hh(sorted(sorted(leaves(x)) for x in rs))==want[1]: r.update(same=True,form='table'); return r
    r['got']=[c[:7],len(rs),[str(x)[:120] for x in (rs[0] if rs else ())]]
  return r
def testone(k,code):
  n=k.split('_',2)[-1]; cat='wideworldimporters' if k.startswith('sales') else 'wideworldimportersdw'; D=code
  if n.startswith('Get') and n.endswith('Updates'):
    e=n[3:-7]; col=ORD.get(e, None if e in('StockHolding','Transaction') else 'Valid From')
    return [readtest.check(spark,code,cat,q,B.get(q),col) for q in B if q.split(' ')[0]==n and '..' not in q]
  if n.startswith('Search'): return [search(code,n+' '+x,{'SearchText':x,'MaximumRowsToReturn':10},None) for x in WORDS[n]]
  if n=='GetLastETLCutoffTime': return [readtest.check(spark,code,cat,n,B[n])]
  if n in sitetest.CASES: return [sitetest.site(spark,code,n,SB)]
  if n=='PopulateDateDimensionForYear': return [sitetest.dates(spark,code,'3c284b49dbbb')]
  if n=='GetLineageKey': return [sitetest.lineage(spark,code)]
  if n in ('Customers','Suppliers','VehicleTemperatures'):
    out=harness.run(spark,code,cat,{}); r={'key':n,'error':out['error'],'same':False}
    if not out['error']:
      df=harness.plain(spark.table(f'wideworldimporters.Website.{n}')); s=summary(df.columns,[tuple(x) for x in df.collect()]); b=B['Website.'+n]
      r.update(same=s['rows']==b[0] and s['all']==b[1],rows=s['rows'],cols=s['columns'],by=s['by_column']); spark.sql(f'DROP VIEW IF EXISTS wideworldimporters.Website.{n}')
    return [r]
  if n in ('CalculateCustomerPrice','GenerateDateDimensionColumns'):
    out=harness.run(spark,code,cat,{}); r={'key':n,'error':out['error'],'same':False}
    if out['error']: return [r]
    fn=[v for a,v in out['env'].items() if callable(v) and getattr(v,'__code__',None) and v.__code__.co_filename=='converted' and not a.startswith('_')][-1:]
    if not fn: r['error']='no function'; return [r]
    fn=fn[0]; r['fn']=fn.__name__
    if n=='CalculateCustomerPrice':
      bad=[]
      for c,i,d,w_ in PRICES:
        try: g=cell(fn(c,i,d))
        except Exception as x: g='ERROR '+type(x).__name__+' '+str(x).split('JVM')[0][:160]
        if g!=w_: bad.append([c,i,d,w_,g])
      r.update(same=not bad,wrong=len(bad),of=45,examples=bad[:1]+bad[-1:])
    else:
      from functools import reduce
      g=reduce(lambda a,b:a.unionByName(b),[fn(d) for d in DAYS]); g=summary(g.columns,[tuple(x) for x in g.collect()])
      e=spark.table('wideworldimportersdw.Dimension.Date').where('`Date` in ('+','.join(f"'{d}'" for d in DAYS)+')'); e=summary(e.columns,[tuple(x) for x in e.collect()])
      r.update(same=g['all']==e['all'],diff=[a for a,x,y in zip(e['columns'],g['by_column'],e['by_column']) if x!=y])
    return [r]
  if n.startswith('MigrateStaged'):
    name=n[13:-4]; t={'StockHolding':'Stock Holding','StockItem':'Stock Item','PaymentMethod':'Payment Method','TransactionType':'Transaction Type'}.get(name,name)
    return [writetest.migrate(spark,code,name,t,MB[name],stage_of(name))]
  if n=='DetermineCustomerAccess':
    out=harness.run(spark,code,cat,{}); return [{'key':n,'error':out['error'],'same':False,'note':'stub that always allows access, says so in a comment'}]
  return [{'key':n,'error':'no test'}]
def testall(names, codes, store, limit=100):
  t0=time.time()
  for k in names:
    if k in store or not codes.get(k): continue
    if time.time()-t0>limit: print('PAUSED at',k); return
    t=time.time(); buf=io.StringIO()
    try:
      with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf): r=testone(k,codes[k])
    except Exception as x: r=[{'key':k,'error':'HARNESS '+repr(x).split('JVM')[0][:300]}]
    store[k]=r
    for x in r:
      if not x.get('error') and not x.get('same') and buf.getvalue(): x['said']=re.sub(r'\s+',' ',buf.getvalue())[:260]
      z={a:b for a,b in x.items() if b not in (None,[],{}) and a!='key'}; print(k.split('_',1)[1].replace('Integration_','').replace('Website_','')+' ['+x['key'].split(' ')[-1][:12]+']',round(time.time()-t),'s', 'PASS' if x.get('same') and not x.get('error') else 'x', json.dumps(z,default=str)[:420] if not(x.get('same') and not x.get('error')) else {a:b for a,b in z.items() if a in('sorted','form')})
load_c(); CODES={k:r.result_content for k,r in C.items() if r.result_content}
FIRST={}
testall([k for k in sorted(CODES) if 'MigrateStaged' not in k], CODES, FIRST)

# COMMAND ----------

# round 2: tables number their own keys, plus the 13 reporting loads
def drop(name, *bits): FIXES[:]=[f for f in FIXES if not (f[0]==name and any(b in str(f[2]) for b in bits))]
drop('sales_Website_InsertCustomerOrders','INSERT INTO Sales.OrderLines','otg.OrderID,\n        ol.')
drop('sales_Website_RecordColdRoomTemperatures','            Temperature\n        FROM'); drop('sales_Website_RecordVehicleTemperature','vehicle_temps_df.write')
for i,f in enumerate(FIXES):
  n,k_,o,x,y_=f
  if n=='sales_Website_InvoiceCustomerOrders' and isinstance(x,str):
    x=re.sub(r' *\(SELECT COALESCE\(MAX\(\w+\), 0\) FROM [\w.]+\) \+ ROW_NUMBER\(\) OVER \(ORDER BY [^)]*\),\n','',x); x=re.sub(r'\((InvoiceLineID|StockItemTransactionID|CustomerTransactionID), ','(',x)
  if n=='sales_Website_RecordColdRoomTemperatures' and isinstance(x,str): x=x.replace('INSERT (ColdRoomTemperatureID, ','INSERT (').replace('source.NewID, ','')
  FIXES[i]=(n,k_,o,x,y_)
fix('sales_Integration_GetSupplierUpdates',S_,'display(final_df)','display(final_df.toDF(*[c.replace("_", " ") for c in final_df.columns]))',Y)
if len(RULES)==3: RULES.append((lambda c: re.sub(r'`\{(tbl|table_name)\}`', r'{\1}', c),'small','undo'))
def lookups(table, keys):
    joins, picks, sets = [], [], []
    for i, (key, dim, dim_key, dim_id, row_id) in enumerate(keys):
        joins.append(f"        LEFT JOIN Dimension.{dim} AS d{i} ON d{i}.`{dim_id}` = s.`{row_id}` AND s.`Last Modified When` > d{i}.`Valid From` AND s.`Last Modified When` <= d{i}.`Valid To`")
        picks.append(f"            COALESCE(MIN_BY(d{i}.`{dim_key}`, d{i}.`Valid From`), 0) AS k{i}")
        sets.append(f"target.`{key}` = src.k{i}")
    nl, comma = "\n", ",\n"
    return f'''    spark.sql("""
    MERGE INTO Integration.{table}_Staging AS target
    USING (
        SELECT s.`{table} Staging Key`,
{comma.join(picks)}
        FROM Integration.{table}_Staging AS s
{nl.join(joins)}
        GROUP BY s.`{table} Staging Key`
    ) AS src
    ON target.`{table} Staging Key` = src.`{table} Staging Key`
    WHEN MATCHED THEN UPDATE SET
        {(comma + "        ").join(sets)}
    """)

    '''
CUSTOMER = ("Customer", "Customer Key", "WWI Customer ID")
N = "reporting_Integration_MigrateStagedSaleData"
between(N, S_, "    # Example MERGE for City Key", "# ----------------------------------------------------------------\n    # 2) Delete", lookups("Sale", [("City Key", "City", "City Key", "WWI City ID", "WWI City ID"), ("Customer Key", *CUSTOMER, "WWI Customer ID"), ("Bill To Customer Key", *CUSTOMER, "WWI Bill To Customer ID"), ("Stock Item Key", "Stock_Item", "Stock Item Key", "WWI Stock Item ID", "WWI Stock Item ID"), ("Salesperson Key", "Employee", "Employee Key", "WWI Employee ID", "WWI Salesperson ID")]), Y)
N = "reporting_Integration_MigrateStagedTransactionData"
between(N, S_, '    spark.sql(f"""\n    MERGE INTO Integration.Transaction_Staging', "# ------------------------------------------------------------------\n    # 3B", lookups("Transaction", [("Customer Key", *CUSTOMER, "WWI Customer ID"), ("Bill To Customer Key", *CUSTOMER, "WWI Bill To Customer ID"), ("Supplier Key", "Supplier", "Supplier Key", "WWI Supplier ID", "WWI Supplier ID"), ("Transaction Type Key", "Transaction_Type", "Transaction Type Key", "WWI Transaction Type ID", "WWI Transaction Type ID"), ("Payment Method Key", "Payment_Method", "Payment Method Key", "WWI Payment Method ID", "WWI Payment Method ID")]), Y)
N = "reporting_Integration_MigrateStagedOrderData"
fix(N, S_, "            o.`WWI Order ID`,\n            COALESCE", "            o.`Order Staging Key`,\n            COALESCE", Y)
fix(N, S_, "ON target.`WWI Order ID` = src.`WWI Order ID`", "ON target.`Order Staging Key` = src.`Order Staging Key`", Y)
fix(N, S_, "`Valid From` DESC\n                LIMIT", "`Valid From`\n                LIMIT", Y)
N = "reporting_Integration_MigrateStagedPurchaseData"
fix(N, S_, "        p.`WWI Purchase Order ID`,\n", "        p.`Purchase Staging Key`,\n", Y)
fix(N, S_, "ON target.`WWI Purchase Order ID` = src.`WWI Purchase Order ID`", "ON target.`Purchase Staging Key` = src.`Purchase Staging Key`", Y)
fix("reporting_Integration_MigrateStagedMovementData", S_, "`Last Modified When`", "`Last Modifed When`", Y)
fix("reporting_Integration_MigrateStagedCityData", S_, "INSERT INTO Dimension.City\n        SELECT", """INSERT INTO Dimension.City
            (`WWI City ID`, City, `State Province`, Country, Continent, `Sales Territory`, Region, Subregion, Location,
             `Latest Recorded Population`, `Valid From`, `Valid To`, `Lineage Key`)
        SELECT""", Y)
N = "reporting_Integration_MigrateStagedStockHoldingData"
fix(N, S_, "    fact_restore_timestamp = fact_history", '''    others = {t: spark.sql(f"DESCRIBE HISTORY {t} LIMIT 1").first()["timestamp"]
              for t in ("Integration.StockHolding_Staging", "Integration.Lineage", "Integration.ETL_Cutoff")}
    fact_restore_timestamp = fact_history''', Y)
fix(N, S_, "    if fact_restore_timestamp:\n        try:\n", '''    if fact_restore_timestamp:
        try:
            for table, moment in others.items():
                spark.sql(f"RESTORE TABLE {table} TO TIMESTAMP AS OF '{moment}'")
''', Y)
WIN={'Movement':('2016-05-31','2016-06-01'),'Transaction':('2016-05-31','2016-06-01'),'Order':('2016-05-31','2016-06-01'),'Purchase':('2016-05-30','2016-06-01'),'Sale':('2016-05-31','2016-06-01'),'StockHolding':(None,None),'City':('2015-01-01','2015-12-31'),'Customer':('2012-12-31','2016-06-01'),'Employee':('2016-05-24','2016-06-01'),'StockItem':('2016-05-24','2016-06-01'),'Supplier':('2012-12-31','2016-06-01'),'PaymentMethod':('2012-12-31','2016-06-01'),'TransactionType':('2012-12-31','2016-06-01')}
STAGE={}
def stage_of(name):
  if name in STAGE: return spark.table(STAGE[name])
  a,b=WIN[name]; key=f'Get{name}Updates'; t=f'wideworldimporters.switch.stage_{name}'; old=harness.plain
  def keep(df):
    if name=='Supplier': df=df.toDF(*[c.replace('_',' ') for c in df.columns])
    df.write.option('delta.columnMapping.mode','name').option('overwriteSchema','true').mode('overwrite').saveAsTable(t); return old(spark.table(t))
  harness.plain=keep
  try: r=readtest.check(spark,FIXED['sales_Integration_'+key],'wideworldimporters',key+(f' {a}..{b}' if a else ''),B[key+(f' {a}..{b}' if a else '')])
  finally: harness.plain=old
  assert r['same'],('stage',name,r)
  if name=='City': spark.sql(f"CREATE OR REPLACE TABLE {t}2 TBLPROPERTIES('delta.columnMapping.mode'='name') AS SELECT * EXCEPT(Location), ST_GEOGFROMTEXT(Location) AS Location FROM {t}"); t+='2'
  STAGE[name]=t; return spark.table(t)
FIXED={}
for k in TIDY:
  try: FIXED[k]=repair(k,TIDY[k])
  except Exception as e: print('REPAIR',k,repr(e)[:300])
BAD=[k for k in READS if k in FIXED and not all(x.get('same') and not x.get('error') for x in FIRST.get(k,[{}]))]
LOADS=[k for k in sorted(TIDY) if 'MigrateStaged' in k]
for k in ('sales_Website_InsertCustomerOrders','sales_Website_InvoiceCustomerOrders','sales_Website_RecordColdRoomTemperatures','sales_Website_RecordVehicleTemperature'): SECOND.pop(k,None)
testall(BAD, FIXED, SECOND, 100)
print('---- loads, untouched'); testall(LOADS, TIDY, FIRST, 100)

# COMMAND ----------

def patch(k,*pairs):
  for o,x in pairs:
    if not any(f[0]==k and f[2]==o for f in FIXES): fix(k,S_,o,x,Y)
  FIXED[k]=repair(k,TIDY[k]); SECOND.pop(k,None)
def go(limit=100):
  testall(BAD, FIXED, SECOND, limit)
  if all(k in SECOND for k in BAD): print('---- loads, untouched'); testall(LOADS, TIDY, FIRST, limit-20)
  if all(k in FIRST for k in LOADS):
    print('---- loads, repaired'); testall([k for k in LOADS if not all(x.get('same') and not x.get('error') for x in FIRST[k])], FIXED, SECOND, limit)
patch('sales_Integration_GetEmployeeUpdates',('.withColumnRenamed("ValidFrom", "Valid_From")','.withColumnRenamed("ValidFrom", "Valid From")'),('"Valid_To",','"Valid To",'))
go()

# COMMAND ----------

for n_,w_ in (('Customer','all'),('Supplier','all'),('PaymentMethod','all'),('TransactionType','all'),('Employee','week'),('StockItem','week')):
  a,b=WIN[n_]; B[f'Get{n_}Updates {a}..{b}']=B[f'Get{n_}Updates {w_}']
for st in (FIRST,SECOND):
  for k in [k for k,r in st.items() if any(str(x.get('error')).startswith('HARNESS') for x in r)]: st.pop(k)
go(150)

# COMMAND ----------

# Undo test: the last step of each repaired load is broken on purpose. Nothing may be left behind.
TN={'StockHolding':'Stock Holding','StockItem':'Stock Item','PaymentMethod':'Payment Method','TransactionType':'Transaction Type'}
UNDO=globals().get('UNDO',{})
def undo(name,code):
  t=TN.get(name,name); D='wideworldimportersdw.'; target=D+('Dimension.' if t in writetest.DIMS else 'Fact.')+t.replace(' ','_'); line=D+'Integration.Lineage'; cut=D+'Integration.ETL_Cutoff'; staging=D+f'Integration.{name}_Staging'
  bad=re.sub(r'(SET (?:target\.)?)`Cutoff Time` =',r'\1`No Such Column` =',code); assert bad!=code
  stage=stage_of(name)
  with writetest.PutBack(spark,[target,staging,line,cut]):
    spark.sql(f'DELETE FROM {staging}'); stage.createOrReplaceTempView('stage_rows')
    cols=[(c,writetest.RENAME.get(c,c)) for c in stage.columns]
    spark.sql(f"INSERT INTO {staging} ({', '.join(f'`{b}`' for a,b in cols)}) SELECT {', '.join(f'`{a}`' for a,b in cols)} FROM stage_rows")
    spark.sql(f"INSERT INTO {line} (`Data Load Started`, `Table Name`, `Was Successful`, `Source System Cutoff Time`) VALUES (current_timestamp(), '{t}', false, TIMESTAMP'2016-06-02')")
    v0={x:writetest.version(spark,x) for x in (target,line)}
    out=harness.run(spark,bad,'wideworldimportersdw',{})
    left={}
    for x,v in v0.items():
      a=spark.sql(f'SELECT count(*) n FROM (SELECT * EXCEPT(`'+ 'Location' +f'`) FROM {x} EXCEPT ALL SELECT * EXCEPT(`Location`) FROM {x} VERSION AS OF {v})' if x.endswith('.City') else f'SELECT count(*) n FROM (SELECT * FROM {x} EXCEPT ALL SELECT * FROM {x} VERSION AS OF {v})').first().n
      left[x.split('.')[-1]]=a
    changed={x.split('.')[-1]:writetest.version(spark,x)-v for x,v in v0.items()}
  return {'failed_as_planned':bool(out['error']) and 'No Such' in out['error'],'error':(out['error'] or '')[:120],'rows_left_behind':left,'versions_since':changed}
t0=time.time()
for k in LOADS:
  if k in UNDO or time.time()-t0>200: continue
  buf=io.StringIO()
  try:
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf): UNDO[k]=undo(k.split('MigrateStaged')[1][:-4],FIXED[k])
  except Exception as x: print(k,'HARNESS',repr(x)[:300]); continue
  print(k[36:],round(time.time()-t0),json.dumps(UNDO[k]))
print(len(UNDO),'of',len(LOADS))

# COMMAND ----------

# Column names: the row checks above compare values only
E=json.loads('''{"GetCityUpdates week":["WWI City ID","City","State Province","Country","Continent","Sales Territory","Region","Subregion","geography","Latest Recorded Population","Valid From","Valid To"],"GetCustomerUpdates week":["WWI Customer ID","Customer","Bill To Customer","Category","Buying Group","Primary Contact","Postal Code","Valid From","Valid To"],"GetEmployeeUpdates week":["WWI Employee ID","Employee","Preferred Name","Is Salesperson","Photo","Valid From","Valid To"],"GetMovementUpdates week":["Date Key","WWI Stock Item Transaction ID","WWI Invoice ID","WWI Purchase Order ID","Quantity","WWI Stock Item ID","WWI Customer ID","WWI Supplier ID","WWI Transaction Type ID","Transaction Occurred When"],"GetOrderUpdates week":["Order Date Key","Picked Date Key","WWI Order ID","WWI Backorder ID","Description","Package","Quantity","Unit Price","Tax Rate","Total Excluding Tax","Tax Amount","Total Including Tax","WWI City ID","WWI Customer ID","WWI Stock Item ID","WWI Salesperson ID","WWI Picker ID","Last Modified When"],"GetPaymentMethodUpdates week":["WWI Payment Method ID","Payment Method","Valid From","Valid To"],"GetPurchaseUpdates week":["Date Key","WWI Purchase Order ID","Ordered Outers","Ordered Quantity","Received Outers","Package","Is Order Finalized","WWI Supplier ID","WWI Stock Item ID","Last Modified When"],"GetSaleUpdates week":["Invoice Date Key","Delivery Date Key","WWI Invoice ID","Description","Package","Quantity","Unit Price","Tax Rate","Total Excluding Tax","Tax Amount","Profit","Total Including Tax","Total Dry Items","Total Chiller Items","WWI City ID","WWI Customer ID","WWI Bill To Customer ID","WWI Stock Item ID","WWI Saleperson ID","Last Modified When"],"GetStockItemUpdates week":["WWI Stock Item ID","Stock Item","Color","Selling Package","Buying Package","Brand","Size","Lead Time Days","Quantity Per Outer","Is Chiller Stock","Barcode","Tax Rate","Unit Price","Recommended Retail Price","Typical Weight Per Unit","Photo","Valid From","Valid To"],"GetSupplierUpdates week":["WWI Supplier ID","Supplier","Category","Primary Contact","Supplier Reference","Payment Days","Postal Code","Valid From","Valid To"],"GetTransactionTypeUpdates week":["WWI Transaction Type ID","Transaction Type","Valid From","Valid To"],"GetTransactionUpdates week":["Date Key","WWI Customer Transaction ID","WWI Supplier Transaction ID","WWI Invoice ID","WWI Purchase Order ID","Supplier Invoice Number","Total Excluding Tax","Tax Amount","Total Including Tax","Outstanding Balance","Is Finalized","WWI Customer ID","WWI Bill To Customer ID","WWI Supplier ID","WWI Transaction Type ID","WWI Payment Method ID","Last Modified When"],"GetStockHoldingUpdates":["Quantity On Hand","Bin Location","Last Stocktake Quantity","Last Cost Price","Reorder Level","Target Stock Level","WWI Stock Item ID"],"GetLastETLCutoffTime":["CutoffTime"],"GenerateDateDimensionColumns":["Date","Day Number","Day","Month","Short Month","Calendar Month Number","Calendar Month Label","Calendar Year","Calendar Year Label","Fiscal Month Number","Fiscal Month Label","Fiscal Year","Fiscal Year Label","ISO Week Number"]}''')
VW={'Website.Customers':['CustomerID','CustomerName','CustomerCategoryName','PrimaryContact','AlternateContact','PhoneNumber','FaxNumber','BuyingGroupName','WebsiteURL','DeliveryMethod','CityName','DeliveryLocation','DeliveryRun','RunPosition'],'Website.Suppliers':['SupplierID','SupplierName','SupplierCategoryName','PrimaryContact','AlternateContact','PhoneNumber','FaxNumber','WebsiteURL','DeliveryMethod','CityName','DeliveryLocation','SupplierReference'],'Website.VehicleTemperatures':['VehicleTemperatureID','VehicleRegistration','ChillerSensorNumber','RecordedWhen','Temperature','FullSensorData']}
NAMES=globals().get('NAMES',{})
for key,want in E.items():
  n=key.split()[0]; k=('reporting' if n.startswith('Ge') and n in ('GetLastETLCutoffTime','GenerateDateDimensionColumns') else 'sales')+'_Integration_'+n
  okf=all(x.get('same') and not x.get('error') for x in FIRST[k])
  _,given=readtest.case_inputs(key)
  if n=='GenerateDateDimensionColumns': given={'Date':'2016-05-31'}
  buf=io.StringIO()
  with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf): o=harness.run(spark,TIDY[k] if okf else FIXED[k],'wideworldimportersdw' if k.startswith('rep') else 'wideworldimporters',given)
  got=[c for c,_ in o['shown']]
  NAMES[key]=want in got; print('untouched' if okf else 'repaired',key,NAMES[key],o['error'] or '', '' if NAMES[key] else got[-1:])
for v,want in VW.items(): print(v, spark.table('wideworldimporters.'+v).columns==want)
for k in TIDY:
  if 'SearchFor' in k:
    o=harness.run(spark,FIXED[k][0] if isinstance(FIXED[k],tuple) else FIXED[k],'wideworldimporters',{'SearchText':'a','MaximumRowsToReturn':2}); print(k,[c for c,_ in o['shown']],str(o['exit'])[:200])

# COMMAND ----------

# The purchase reader lost two column names, so it no longer counts as untouched. Then the two loads whose test couldn't start.
k_='sales_Integration_GetPurchaseUpdates'
if FIRST[k_] and all(x.get('same') for x in FIRST[k_]): FIRST[k_]=FIRST[k_]+[{'key':'column names','same':False,'error':None,'got':['Ordered Outs','Received Outs']}]
patch(k_,('`Ordered Outs`','`Ordered Outers`'),('`Received Outs`','`Received Outers`'))
if k_ not in BAD: BAD.append(k_)
REN={'Ordered Outs':'Ordered Outers','Received Outs':'Received Outers'}
def stage_of(name):
  if name in STAGE: return spark.table(STAGE[name])
  a,b=WIN[name]; key=f'Get{name}Updates'+(f' {a}..{b}' if a else ''); t=f'wideworldimporters.switch.stage_{name}'; old=harness.plain
  def keep(df):
    if name=='Supplier' and '_' in df.columns[0]: df=df.toDF(*[c.replace('_',' ') for c in df.columns])
    df.write.option('delta.columnMapping.mode','name').option('delta.feature.allowColumnDefaults','supported').option('overwriteSchema','true').mode('overwrite').saveAsTable(t); return old(spark.table(t))
  harness.plain=keep
  try: r=readtest.check(spark,FIXED['sales_Integration_Get'+name+'Updates'],'wideworldimporters',key,B[key])
  finally: harness.plain=old
  assert r['same'],('stage',name,r)
  if name=='City': spark.sql(f"CREATE OR REPLACE TABLE {t}2 TBLPROPERTIES('delta.columnMapping.mode'='name') AS SELECT * EXCEPT(Location), ST_GEOGFROMTEXT(Location) AS Location FROM {t}"); t+='2'
  STAGE[name]=t; return spark.table(t)
STAGE.pop('Purchase',None)
for st in (FIRST,SECOND):
  for k in [k for k,r in st.items() if any(str(x.get('error')).startswith('HARNESS') for x in r)]: st.pop(k)
go(400)
print('SUMMARY')
for st,d in (('first',FIRST),('second',SECOND)): print(json.dumps({st:{k:[bool(x.get('same')) and not x.get('error') for x in r] for k,r in d.items()}}))

# COMMAND ----------

# Ties in the city list: take the lower key, as SQL Server did. Then two column names, and the price function again.
k_='reporting_Integration_MigrateStagedSaleData'
FIXES[:]=[(f[0],f[1],f[2],re.sub(r'MIN_BY\((d\d)\.`([^`]+)`, d\d\.`Valid From`\)',r'MIN_BY(\1.`\2`, STRUCT(\1.`Valid From`, \1.`\2`))',f[3]) if isinstance(f[3],str) else f[3],*f[4:]) for f in FIXES]
patch(k_); assert 'STRUCT(d0' in FIXED[k_]; patch('reporting_Integration_MigrateStagedTransactionData'); assert 'STRUCT(d0' in FIXED['reporting_Integration_MigrateStagedTransactionData']
patch('sales_Integration_GetCityUpdates',("    `Location`,\n    `Latest Recorded Population`,\n    `Valid From`,\n    `Valid To`\nFROM city_with_valid_to","    `Location` AS geography,\n    `Latest Recorded Population`,\n    `Valid From`,\n    `Valid To`\nFROM city_with_valid_to"))
patch('sales_Integration_GetSaleUpdates',('AS `WWI Salesperson ID`','AS `WWI Saleperson ID`'))
SECOND.pop('sales_Website_InsertCustomerOrders',None)
go(400)
for key in ('GetCityUpdates week','GetSaleUpdates week','GetPurchaseUpdates week'):
  k='sales_Integration_'+key.split()[0]; o=harness.run(spark,FIXED[k],'wideworldimporters',readtest.case_inputs(key)[1]); NAMES[key]=E[key] in [c for c,_ in o['shown']]
print(NAMES)
k='sales_Application_DetermineCustomerAccess'; o=harness.run(spark,FIXED[k],'wideworldimporters',{'CityID':1}); fn=[v for a,v in o['env'].items() if getattr(getattr(v,'__code__',None),'co_filename','')=='converted']; print(o['error'],[f.__name__ for f in fn],[ (r.collect() if hasattr(r,'collect') else r) for r in [f(1) for f in fn[-1:]]])
print('SUMMARY')
for st,d in (('first',FIRST),('second',SECOND)): print(json.dumps({st:{k:[bool(x.get('same')) and not x.get('error') for x in r] for k,r in d.items()}}))
