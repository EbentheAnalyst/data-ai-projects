# Databricks notebook source
# Keep this next to the other files, in a Databricks workspace where you may create a schema.
# The guardrails need the Unity Gateway Service Policies preview (beta).
from databricks.sdk import WorkspaceClient

import run
import setup
from agent import SCHEMA as S

api = WorkspaceClient().api_client
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {S}")
spark.sql(f"CREATE VOLUME IF NOT EXISTS {S}.files")
out = f"/Volumes/{S.replace('.', '/')}/files/answers"

# COMMAND ----------
# Setups 1 to 3 use the open table. Run this cell again until it says "0 new".
setup.tables(spark)
setup.guardrails(api)  # wait a minute or two for new guardrails to start
run.run(api, spark, [1, 2, 3], [1], out)

# COMMAND ----------
# Setups 4 and 5 use the locked column.
setup.lock_down(spark)
run.run(api, spark, [4, 5], [1], out)
