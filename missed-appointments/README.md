# Your AI knows who will miss their appointment. Now what?

Predicting missed appointments is the easy half. This project tests what a clinic manager should do with the prediction: call everyone, call the patients most likely to miss, double-book or call only when the call is worth more than the staff time it takes.

**The 12 clinics are a benchmark built for this test, with a full answer key.** For every booking, the key holds what happens with a call and what happens without one. No real clinic or patient data is used in it.

## Result

Test months: September to November 2026, 20,904 bookings, opened once.

| Choice | Calls | Won back, minus the value of staff time |
|---|---|---|
| Call every patient | 20,904 | −$27,856 |
| A simple rule: missed the last visit, then the longest wait | 4,680 | −$2,595 |
| The six most likely to miss in each clinic, every day | 4,680 | $4,648 |
| **Only when the call pays: chance × price × share won back is more than $4** | 2,394 | **$7,829** |
| The same rule with perfect knowledge (a ceiling) | 4,036 | $11,214 |

**These figures count a missed visit as worth nothing.** If a quarter of its value comes back anyway, through a new booking or a walk-in, the best rule makes 1,220 calls and comes out $3,196 ahead, and the six most likely to miss come out $1,194 behind. At half, the best rule comes out only $411 ahead. `local_check.py` works this out.

Double-booking the six slots most likely to be missed filled 913 that would have been empty, and left two patients waiting for the same slot 3,220 times. Patients from neighbourhoods that are harder to travel from were crowded almost twice as often as everyone else (22.9% against 11.7% of bookings).

## Files

| File | What it does |
|---|---|
| `plan.md` | The question, the choices and the dates, written before any model was trained |
| `make_bookings.py` | Writes the clinics, two years of bookings and the answer key |
| `decide.py` | The features, the models, the choices and the scoring |
| `sql/` | The tables, the features and the call list in Databricks |
| `notebook/run.py` | The notebook's steps, in order |
| `local_check.py` | The same project without Databricks, plus the ranges and the ceiling |
| `real_records.py` | Counts the reasons in the real records from Brazil |
| `results/` | `results.json` from Databricks, `local.json` from the local run and totals from the real records |

## Run it

Without Databricks (Python 3.10 or later):

```
pip install -r requirements.txt
python make_bookings.py out
python local_check.py out
python -m pytest
```

In Databricks (Free Edition is enough), put `make_bookings.py` and `decide.py` beside the notebook. Run `sql/1_tables.sql`, call `load(spark)`, run `sql/2_features.sql`, call `run(spark)` and then run `sql/3_call_list.sql`. The SQL uses the schema `workspace.missed_visits`.

## The real records

`real_records.py` reads [Medical Appointments No-Show](https://doi.org/10.17632/wm6w2fvkfj.1) by Salazar and others, shared under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Download the English CSV and run `python real_records.py path/to/file.csv`. The file isn't included here, because it holds dates of birth. Only totals are published.

## Limits

The prices, the $4 of staff time for a call and the half of freed slots that are filled again are assumptions, and you can change them in `decide.py`. The strength of a call is set to match a randomized trial ([PMC5130951](https://pmc.ncbi.nlm.nih.gov/articles/PMC5130951/)). Your clinic will be different, so run a short pilot first.
