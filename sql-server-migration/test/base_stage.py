import sys,json,re
from sq import con; from canon import summary
src=open('base_write.py').read(); T=eval(re.search(r'^T=(.*)$',src,re.M)[1])
out={};c=con('WideWorldImporters').cursor()
for n,t,a,b in T:
    if not a: continue
    c.execute(f"EXEC Integration.Get{n}Updates '{a}','{b}'"); r=c.fetchall(); out[f'Get{n}Updates stage']=dict(summary([d[0] for d in c.description],r),window=[a,b]); print(n,len(r))
s={}
for p,x in [('Customers','Tailspin'),('Customers','tailspin'),('People','Kayla'),('StockItems','USB'),('StockItemsByTags','Vintage'),('Suppliers','con'),('Customers','zzzz')]:
    c.execute(f"EXEC Website.SearchFor{p} N'{x}', 10"); s[f'{p} {x}']=''.join(r[0] for r in c.fetchall())
out['json']=s
for k,v in s.items(): print(k,v[:420])
json.dump(out,open('../results/base_stage.json','w'))
