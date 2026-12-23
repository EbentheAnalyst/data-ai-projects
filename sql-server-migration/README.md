# What AI can move for you

Microsoft's Wide World Importers sample, moved from SQL Server to Databricks. An AI converter rewrote its 46 stored procedures, functions and views. Then every program ran on both sides with the same inputs, and the answers were compared row by row.

Nine programs matched with no edits, 27 needed small fixes and 10 needed someone to make a choice. After the fixes, 45 of 46 gave the same answer as SQL Server. The last one decides who may see which customer, so its answer depends on your own groups.

The 13 nightly loads were also stopped on purpose at their last step. All 13 put their tables back, with no rows left behind.

The article: [What AI can move for you](https://ebenezerkwakye.com/blog/what-ai-can-move-for-you/)

## Files

- `scoring.md`: the method and the rules for a pass, written before anything was converted
- `originals/`: the 46 programs as they stand in Microsoft's published backup
- `load/`: reads the backup inside Databricks and creates the tables, with no SQL Server needed
- `converted/`: the 46 programs exactly as the converter delivered them
- `repair/fixes.py`: every change I made, with its reason, marked as a small fix or a decision
- `repair/price_function.sql`: the price rule as a Unity Catalog function, used when new orders are priced
- `repaired/`: the programs after those changes
- `test/`: the scripts that run each program on both sides. `base_*.py` ran in SQL Server, and `databricks_notebook.py` holds the notebook cells that ran in Databricks
- `results/`: SQL Server's answers (`base_*.json`), the outcome of every run (`run_outcomes.json`), and `results.json` with one entry for each program and the run records. In `run_outcomes.json`, `first` is the untouched code, `second` the repaired code, `undo` the loads that were stopped on purpose, and `names` a check of column names. That check shows `false` for `GenerateDateDimensionColumns` because the program only defines a function and shows no table by itself. I compared its column names by reading the code

## Use it

1. In a Databricks notebook, run `load/load_sample.py`. It downloads the sample from Microsoft and creates two catalogs, `wideworldimporters` and `wideworldimportersdw`.
2. Run `repair/price_function.sql`.
3. Open any program in `repaired/` as a notebook, choose the catalog with `USE CATALOG`, and run it. Names that start with `sales_` belong to `wideworldimporters`, and names that start with `reporting_` to `wideworldimportersdw`.

Don't run the programs in `converted/` against data you care about. Several have mistakes, which is the point of the test.

To rebuild `repaired/` after a change in `fixes.py`, run `python repair/build.py`.

## What was tested

- December 23, 2026, Databricks Free Edition with serverless compute, and SQL Server 2022 for the original answers.
- Converter: Switch 0.2.0, part of Lakebridge 0.17.0, which Databricks labels experimental. Standard settings, the model `databricks-gpt-oss-120b`, no special instructions.
- 44 programs were converted in the first run. Two hit a limit on requests per minute and were sent once more.

## Limits

- A tidy public sample, one tool, one model, one run.
- The 3.65 million oldest cold room readings were not loaded. None of the 46 programs reads them.
- The access program needs your own groups. The version here lets workspace admins see everything and expects a group for each sales territory.
- Running numbers continue from the highest number in use. Two people placing orders at the same moment could get the same number, so use an identity column or a database built for apps in a live system.

## Licence

The sample and its programs are copyright (c) Microsoft Corporation, under the MIT licence. See `LICENSE-Microsoft.txt`.
