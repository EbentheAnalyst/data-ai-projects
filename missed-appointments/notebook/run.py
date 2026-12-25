"""The steps the Databricks notebook runs, in order. make_bookings.py and decide.py sit beside it."""
import json

import mlflow
import pandas as pd

import decide
import make_bookings

SCHEMA = "workspace.missed_visits"


def load(spark):
    clients, bookings, key = make_bookings.make()
    bookings = bookings.assign(visit_date=bookings.visit_date.dt.date)
    for name, table in (("clients", clients), ("bookings", bookings), ("answer_key", key)):
        spark.createDataFrame(table).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{SCHEMA}.{name}")


def run(spark, span=decide.TEST):
    d = spark.table(f"{SCHEMA}.features").toPandas().sort_values("booking_id").reset_index(drop=True)
    d["visit_date"] = pd.to_datetime(d.visit_date)
    key = spark.table(f"{SCHEMA}.answer_key").toPandas()
    mlflow.set_registry_uri("databricks-uc")
    with mlflow.start_run(run_name="missed visits") as r:
        models = decide.train(d)
        s = decide.score(models, decide.between(d, span)).reset_index(drop=True)
        out = decide.report(s, key, models)
        mlflow.log_params({"train_from": decide.TRAIN_FROM, "train_to": decide.TRAIN_TO, "test": " to ".join(span)})
        mlflow.log_metrics({"auc": out["quality"]["auc"], "won_back": models["won_back"], "net_when_it_pays": out["choices"]["pays"]["net"]})
        mlflow.lightgbm.log_model(models["risk"], name="risk", input_example=decide.inputs(s).head(3), registered_model_name=f"{SCHEMA}.missed_visit_risk")
        out["run_id"] = r.info.run_id
    cols = [c for c in s.columns if c not in ("outcome", "called")]
    spark.createDataFrame(s[cols].assign(visit_date=s.visit_date.dt.date)).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{SCHEMA}.scored")
    return out
