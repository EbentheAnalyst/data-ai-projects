import sys,json,time
from sq import con; from canon import summary
T=[('Movement','Movement','2016-05-31','2016-06-01'),('Transaction','Transaction','2016-05-31','2016-06-01'),('Order','Order','2016-05-31','2016-06-01'),('Purchase','Purchase','2016-05-30','2016-06-01'),('Sale','Sale','2016-05-31','2016-06-01'),('StockHolding','Stock Holding',None,None),('City','City','2015-01-01','2015-12-31'),('Customer','Customer','2012-12-31','2016-06-01'),('Employee','Employee','2016-05-24','2016-06-01'),('StockItem','Stock Item','2016-05-24','2016-06-01'),('Supplier','Supplier','2012-12-31','2016-06-01'),('PaymentMethod','Payment Method','2012-12-31','2016-06-01'),('TransactionType','Transaction Type','2012-12-31','2016-06-01')]
REN={'geography':'Location','WWI Saleperson ID':'WWI Salesperson ID','Transaction Occurred When':'Last Modifed When'}
C=con('WideWorldImportersDW'); c=C.cursor(); W=con('WideWorldImporters').cursor()
out={}
def ex(q,p=None): c.execute(q,p) if p else c.execute(q)
for n,t,a,b in T:
    t0=time.time()
    W.execute(f"EXEC Integration.Get{n}Updates '{a}','{b}'" if a else f"EXEC Integration.Get{n}Updates")
    h=[REN.get(d[0],d[0]) for d in W.description]
    c.execute(f"SELECT name FROM sys.columns WHERE object_id=object_id('Integration.{n}_Staging')"); s={r[0] for r in c.fetchall()}
    drop=[x for x in h if x not in s]
    # move rows across with one cross-database insert
    params=f"'{a}','{b}'" if a else ''
    ex(f"DELETE FROM Integration.{n}_Staging")
    L_=','.join('['+x+']' for x in h)
    ex(f"SELECT TOP 0 {L_} INTO #x FROM Integration.{n}_Staging")
    ex(f"INSERT #x ({L_}) EXEC WideWorldImporters.Integration.Get{n}Updates {params}")
    ex(f"INSERT Integration.{n}_Staging ({L_}) SELECT * FROM #x; DROP TABLE #x")
    ex(f"EXEC Integration.GetLineageKey N'{t}', '2016-06-02'"); 
    try: key=c.fetchone()
    except Exception as e: key=None
    ex(f"EXEC Integration.MigrateStaged{n}Data")
    sch='Dimension' if n in('City','Customer','Employee','StockItem','Supplier','PaymentMethod','TransactionType') else 'Fact'
    kcol={'StockItem':'Stock Item Key','PaymentMethod':'Payment Method Key','TransactionType':'Transaction Type Key','StockHolding':'Stock Holding Key'}.get(n,n+' Key')
    ex(f"SELECT * FROM {sch}.[{t}]"); r=c.fetchall(); cols=[d[0] for d in c.description]
    new=[x for x in r if x[cols.index('Lineage Key')]==key[0]]
    out[f'Migrate{n}']={'table':summary(cols,r,(kcol,'Lineage Key')),'new':len(new)}
    ex(f"SELECT [Table Name],[Was Successful],CASE WHEN [Data Load Completed] IS NULL THEN 0 ELSE 1 END FROM Integration.Lineage WHERE [Lineage Key]={key[0]}"); L=c.fetchall()
    ex(f"SELECT [Cutoff Time] FROM Integration.[ETL Cutoff] WHERE [Table Name]='{t}'"); cut=c.fetchall()
    out[f'Migrate{n}'].update(lineage=str(L),cutoff=str(cut))
    print(n,'drop',drop,'rows',len(r),'new',len(new),L,cut,round(time.time()-t0,1),flush=True)
import subprocess
json.dump(out,open('../results/base_write.json','w'))
