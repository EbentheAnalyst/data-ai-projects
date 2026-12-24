# I broke my data pipeline 20 times. Could AI fix it?

A small test shop has a three-step Databricks pipeline: ingest, clean, report. This test breaks it in 20 ways, asks Genie One to find and fix each break, runs Genie's code, and compares the report with the right answer.

| | Cause found | Fixed |
|---|---|---|
| Job stopped with an error (10) | 9 | 8 |
| Job finished with wrong numbers (10) | 7 | 6 |
| The same quiet breaks, with nine data checks (10) | 10 | 7 |

Four healthy days were called broken in the first round. With the checks, none of them stopped the job, so Genie wasn't asked. With the checks, no wrong report was published.

## Files

- `shop.py`: the shop, its pipeline and the right answer, worked out without Spark
- `breaks.py`: the 20 breaks and 4 healthy days
- `checks.py`: the second round, with a step that checks the data before the report
- `messages.py`: the message sent to Genie
- `in_databricks.py`, `ask.py`: set up the shops, run the pipeline and ask Genie, inside a Databricks notebook
- `scoring.md`: method, scoring rules and what went differently
- `results/results.json`: a short record of each answer and what happened when its code ran
- `score.py`: adds up the results

## Run it

`python score.py` and `python -m pytest` work on any computer. The rest needs a Databricks notebook with Unity Catalog and the Genie One API (Beta). It creates one schema for each shop in the catalog `workspace`. Read Genie's code before you run it.

Tested on December 23, 2026, in a Databricks Free Edition workspace. All data was built for the test.
