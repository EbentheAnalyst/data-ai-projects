"""Connects to a local SQL Server 2022 and restores the sample backups. Set MSSQL_PASSWORD first."""
import os
import pymssql,sys,time
def con(db='master'): return pymssql.connect('127.0.0.1','sa',os.environ['MSSQL_PASSWORD'],db,autocommit=True)
if __name__=='__main__':
    c=con().cursor()
    for db,f in [x for x in [('WideWorldImporters','WideWorldImporters-Full.bak'),('WideWorldImportersDW','WideWorldImportersDW-Full.bak')] if len(sys.argv)<2 or x[0]==sys.argv[1]]:
        c.execute(f"RESTORE FILELISTONLY FROM DISK='/bak/{f}'"); r=c.fetchall()
        mv=','.join(f"MOVE '{x[0]}' TO '/var/opt/mssql/data/{db}_{x[0]}'" for x in r)
        t=time.time(); c.execute(f"RESTORE DATABASE [{db}] FROM DISK='/bak/{f}' WITH REPLACE,{mv}"); 
        while c.nextset(): pass
        print(db,time.time()-t)
    c.execute("select name,state_desc from sys.databases"); print(c.fetchall())
