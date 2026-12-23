import sys,json
from sq import con; from canon import summary,cell
out={}
def run(db,q,skip=()):
    c=con(db).cursor(); c.execute(q)
    while c.description is None:
        if not c.nextset(): return None
    r=c.fetchall(); return summary([d[0] for d in c.description],r,skip),r[:3]
for n in ('Customer','PaymentMethod','Supplier','TransactionType'):
    r=run('WideWorldImporters',f"EXEC Integration.Get{n}Updates '2012-12-31','2016-06-01'"); out[f'Get{n}Updates all']=r[0]; print(n,r[0]['rows'])
r=run('WideWorldImportersDW',"SET NOCOUNT ON; BEGIN TRAN; EXEC Integration.PopulateDateDimensionForYear 2017; SELECT * FROM Dimension.[Date] WHERE [Date]>='2017-01-01'; ROLLBACK"); out['PopulateDateDimensionForYear']=r[0]; print(r[0]['rows'],r[1][:1])
r=run('WideWorldImportersDW',"SET NOCOUNT ON; BEGIN TRAN; DECLARE @t TABLE(k int); INSERT @t EXEC Integration.GetLineageKey N'Sale','2016-06-02'; SELECT [Table Name],[Was Successful],[Source System Cutoff Time], CASE WHEN [Data Load Completed] IS NULL THEN 1 ELSE 0 END n,(SELECT k FROM @t)-[Lineage Key] d FROM Integration.Lineage WHERE [Lineage Key]=(SELECT k FROM @t); ROLLBACK"); out['GetLineageKey']=[[cell(x) for x in y] for y in r[1]]; print(r)
px=[]
c=con('WideWorldImporters').cursor()
for cu in (1,401,802):
  for si in (1,3,80,150,220):
    for d in ('2015-06-15','2016-02-15','2016-05-15'):
      c.execute(f"SELECT Website.CalculateCustomerPrice({cu},{si},'{d}')"); px.append([cu,si,d,cell(c.fetchone()[0])])
out['CalculateCustomerPrice each']=px; print(px)
json.dump(out,open('../results/base_rest.json','w'))
