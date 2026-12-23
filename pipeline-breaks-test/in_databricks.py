"""Runs in a Databricks notebook, next to shop.py and breaks.py: sets up each shop, runs its job, reads the report."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from databricks.sdk import WorkspaceClient
from databricks.sdk.service import jobs
from databricks.sdk.service.workspace import ImportFormat, Language
from pyspark.sql import SparkSession, functions as F

import breaks
import shop

w = WorkspaceClient()
spark = SparkSession.builder.getOrCreate()
HOME = f"/Users/{w.current_user.me().user_name}/shops"
STEPS = ["ingest", "clean", "report"]


def set_up(shop_name, case, fixed=None):
    """Tables as they stood yesterday, plus today's files and code. fixed: {step: code} to try."""
    b = breaks.build(shop_name, case)
    schema, files = f"workspace.{shop_name}", f"/Volumes/workspace/{shop_name}/files"
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    spark.sql(f"CREATE VOLUME IF NOT EXISTS {schema}.files")
    for name, text in {**b["files"], **b["files_before_today"]}.items():
        os.makedirs(os.path.dirname(f"{files}/{name}"), exist_ok=True)
        with open(f"{files}/{name}", "w") as f:
            f.write(text)

    columns = ["order_id", "customer_id", "order_time", "amount", "currency", "status"]
    spark.sql(f"CREATE OR REPLACE TABLE {schema}.orders_raw (order_id STRING NOT NULL, customer_id STRING, "
              "order_time STRING, amount STRING, currency STRING, status STRING, load_day STRING)")
    earlier = [f"{files}/orders/orders_{d}.csv" for d in shop.DAYS[:-1]]
    (spark.read.option("header", True).csv(earlier).select(*columns, F.col("_metadata.file_name").substr(8, 10).alias("load_day"))
     .write.mode("append").saveAsTable(f"{schema}.orders_raw"))
    for name in ("customers", "rates"):
        (spark.read.option("header", True).csv(f"{files}/{name}.csv")
         .write.mode("overwrite").option("overwriteSchema", True).saveAsTable(f"{schema}.{name}_raw"))
    exec(b["healthy_code"]["clean"], {"spark": spark})
    spark.sql(f"CREATE OR REPLACE TABLE {schema}.daily_sales (order_day DATE, region STRING, orders BIGINT, "
              "revenue_cad DOUBLE, average_order_cad DOUBLE)")
    rows = ", ".join(f"(DATE'{k[:10]}', '{k[11:]}', {v[0]}, {v[1]}, {'NULL' if v[2] is None else v[2]})"
                     for k, v in b["truth"].items() if k[:10] < shop.TODAY)
    spark.sql(f"INSERT INTO {schema}.daily_sales VALUES {rows}")

    for name in ("customers.csv", "rates.csv"):  # today's versions
        with open(f"{files}/{name}", "w") as f:
            f.write(b["files"][name])
    w.workspace.mkdirs(f"{HOME}/{shop_name}")
    for step, code in {**b["code"], **(fixed or {})}.items():
        w.workspace.upload(f"{HOME}/{shop_name}/{step}", ("# Databricks notebook source\n" + code).encode(),
                           format=ImportFormat.SOURCE, language=Language.PYTHON, overwrite=True)


def run(shop_name):
    """Run the three-step job once. Returns its state, the failed step and the error."""
    name = f"daily_sales_{shop_name}"
    tasks = [jobs.Task(task_key=s, max_retries=0, disable_auto_optimization=True,
                       notebook_task=jobs.NotebookTask(notebook_path=f"{HOME}/{shop_name}/{s}"),
                       depends_on=[jobs.TaskDependency(STEPS[i - 1])] if i else None) for i, s in enumerate(STEPS)]
    found = list(w.jobs.list(name=name))
    job_id = found[0].job_id if found else w.jobs.create(name=name, tasks=tasks).job_id
    started = w.jobs.run_now(job_id)
    try:
        started.result(timeout=timedelta(minutes=25))
    except Exception:
        pass  # a failed job raises; its state is read below
    done = w.jobs.get_run(started.run_id)
    out = {"shop": shop_name, "state": done.state.result_state.value if done.state.result_state else "NONE", "step": None, "error": None}
    for task in done.tasks:
        if task.state.result_state and task.state.result_state.value == "FAILED":
            out["step"], out["error"] = task.task_key, w.jobs.get_run_output(task.run_id).error
    out["report"] = {f"{r.order_day} {r.region}": [r.orders, r.revenue_cad, r.average_order_cad]
                     for r in spark.table(f"workspace.{shop_name}.daily_sales").collect()}
    return out


def set_up_and_run(shop_name, case, fixed=None):
    try:
        set_up(shop_name, case, fixed)
        return run(shop_name)
    except Exception as e:
        return {"shop": shop_name, "harness_error": f"{type(e).__name__}: {str(e)[:600]}"}


def many(items, at_once=4):
    with ThreadPoolExecutor(at_once) as pool:
        for out in pool.map(lambda a: set_up_and_run(*a), items):
            print(json.dumps(out, default=str))


def run_here(shop_name, code):
    """The same steps in this notebook, for when the workspace has no room for another job. code: {step: code}, in order.
    The report step uses a temporary view, so don't run two report steps at the same time."""
    out = {"shop": shop_name, "state": "SUCCESS", "step": None, "error": None}
    for step, text in code.items():
        try:
            exec(text, {"spark": spark})
        except Exception as e:
            error = str(e).split("JVM stacktrace")[0].strip()
            out.update(state="FAILED", step=step, error=error if error.startswith(("[", "(")) else f"{type(e).__name__}: {error}")
            break
    out["report"] = {f"{r.order_day} {r.region}": [r.orders, r.revenue_cad, r.average_order_cad]
                     for r in spark.table(f"workspace.{shop_name}.daily_sales").collect()}
    return out
