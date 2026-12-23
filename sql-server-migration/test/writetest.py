"""Run the converted programs that change data, compare the tables with SQL Server, then put every table back."""
from canon import summary
from harness import plain, run

DW = "wideworldimportersdw"
DIMS = ("City", "Customer", "Employee", "Stock Item", "Supplier", "Payment Method", "Transaction Type")
RENAME = {"geography": "Location", "WWI Saleperson ID": "WWI Salesperson ID", "Transaction Occurred When": "Last Modifed When"}


def version(spark, t):
    return spark.sql(f"DESCRIBE HISTORY {t} LIMIT 1").first()["version"]


class PutBack:
    """Remembers the version of each table and restores the ones that changed."""

    def __init__(self, spark, tables):
        self.spark, self.tables = spark, tables

    def __enter__(self):
        self.v = {t: version(self.spark, t) for t in self.tables}

    def __exit__(self, *_):
        for t, v in self.v.items():
            if version(self.spark, t) != v: self.spark.sql(f"RESTORE TABLE {t} TO VERSION AS OF {v}")


def migrate(spark, code, name, table, base, stage):
    """stage is a frame with the rows that the reporting database should load."""
    t = table.replace(" ", "_")
    target = f"{DW}.{'Dimension' if table in DIMS else 'Fact'}.{t}"
    staging = f"{DW}.Integration.{name}_Staging"
    line, cut = f"{DW}.Integration.Lineage", f"{DW}.Integration.ETL_Cutoff"
    with PutBack(spark, [target, staging, line, cut]):
        spark.sql(f"DELETE FROM {staging}")
        stage.createOrReplaceTempView("stage_rows")
        cols = [(c, RENAME.get(c, c)) for c in stage.columns]
        spark.sql(f"INSERT INTO {staging} ({', '.join(f'`{b}`' for a, b in cols)}) SELECT {', '.join(f'`{a}`' for a, b in cols)} FROM stage_rows")
        spark.sql(f"INSERT INTO {line} (`Data Load Started`, `Table Name`, `Was Successful`, `Source System Cutoff Time`) VALUES (current_timestamp(), '{table}', false, TIMESTAMP'2016-06-02')")
        key = spark.sql(f"SELECT max(`Lineage Key`) k FROM {line}").first().k
        out = run(spark, code, DW, {})
        df = plain(spark.table(target))
        rows = [tuple(r) for r in df.collect()]
        i = df.columns.index("Lineage Key")
        s = summary(df.columns, rows, (f"{table} Key", "Lineage Key"))
        l = spark.sql(f"SELECT `Was Successful` ok, `Data Load Completed` IS NOT NULL done FROM {line} WHERE `Lineage Key`={key}").first()
        c = spark.sql(f"SELECT `Cutoff Time` c FROM {cut} WHERE `Table Name`='{table}'").first().c
        res = {"key": "Migrate" + name, "error": out["error"], "rows": s["rows"], "new": sum(r[i] == key for r in rows),
               "lineage": (l.ok, l.done), "cutoff": str(c)}
        res["same"] = (s["all"] == base[1] and res["new"] == base[2] and l.ok and l.done and str(c).startswith("2016-06-02 00:00:00"))
        if s["all"] != base[1]: res["got"] = (s["columns"], s["by_column"])
    return res
