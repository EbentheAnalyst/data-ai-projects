# Would you sign your name under that AI answer? Now you can.

I asked Databricks Genie questions about real flood insurance claims, then traced every answer back to the lines in the public file it came from.

## Result

- **All 28 answers were traced.** Each figure matches the one worked out directly from FEMA's files, without using the table that Genie read.
- **The word "average" had two meanings.** Asked ten times for the average payment per Hurricane Ian claim, Genie said $110,066 four times and $100,686 six times. Both are correct calculations. The first uses payments before any money was returned and skips 4,137 claims with blank amounts. The second uses payments after returns, where those claims are zero.
- **One written definition settled it.** With the definition in a metric view, Genie said $125,445 five times out of five and said which claims were left out.
- **An old answer can only be repeated if the data is kept.** After a made-up update, the same query gave $125,457.46. The earlier table version and the saved copy both still gave $125,444.70. By default, an old version can be read for seven days.

## How it was run

- Data: 134,132 claims for hurricanes Ian, Idalia, Helene and Milton, loaded into a Databricks Free Edition workspace on December 23, 2026.
- Questions went to Genie One through the Databricks Genie connector. Each one started a new conversation, and all 28 were answered on the first attempt.
- `plan.md` holds the questions and the rules, written before the first question. It also lists what was added after seeing the first answers.
- Every row in the `claims` table keeps its source file and line number. All 134,132 rows were compared with their lines, and none differed.
- The queries behind the answers were found in the `system.query.history` table about ten minutes after they ran. The table lineage records appeared later the same day.

## Files

| File | What it does |
|---|---|
| `get_claims.py` | Downloads the claims from OpenFEMA into a volume, inside a Databricks notebook |
| `sql/1` to `sql/3` | Load the raw lines, build the `claims` table and define the metric view |
| `sql/4_receipt.sql` | Writes the receipt for one answer and keeps a copy of its rows |
| `sql/5_trace_answers.sql`, `sql/6_check_rows.sql` | Work out each answer from the source lines and compare every row with its line |
| `sql/7` to `sql/9` | The made-up update, the replay and the expired version |
| `answers/genie.json` | Genie's 28 answers and their queries |
| `results/from_source.json` | The figures worked out from the source files |
| `results/run_records.json` | Run records copied from Databricks: table history, query history and lineage |
| `trace_answers.py` | Compares the answers with the source figures |

The answers were copied by hand from Genie's replies. Links to my workspace were removed. Each answer shows only its final query, and the query for question 8 is condensed.

## Run it

The comparison runs anywhere:

```
pip install -r requirements.txt
python trace_answers.py
python -m pytest
```

To repeat the whole test, run `get_claims.py` in a Databricks notebook and then the SQL files in order. FEMA updates the data about once a month, so your figures may differ. `7_made_up_update.sql` changes the table on purpose, and `8_replay.sql` puts it back.

## Limits

One dataset, one day, and only two questions asked more than once. The definition of an average payment is mine. The table was built for tracing, which most company tables are not. This tests Genie One through the connector, not a Genie Agent set up for one team.

## Data

Federal Emergency Management Agency, [OpenFEMA dataset: NFIP Redacted Claims, v3](https://www.fema.gov/openfema-data-page/nfip-redacted-claims-v3). This is not an official federal report, and FEMA did not review or endorse it. The data is not included here.
