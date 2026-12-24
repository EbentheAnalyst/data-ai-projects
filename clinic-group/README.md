# You bought 40 clinics. How many patients do you have?

A benchmark group of health clinics, brought together in Databricks. Each clinic keeps its own system, codes and meaning of "patient". The project shows how far off the added-up reports are, lets AI match the clinics' service names and checks everything against an answer key.

**The group was built for this test, with a full answer key.** No real clinic or patient data is used.

## Result

| Check | Result |
|---|---|
| Patients, adding up the first 40 clinics' reports | 45,149, against 34,523 with one shared meaning |
| Visits and revenue that match the answer key | 42 of 42 clinics, to the cent |
| Active patients, all 42 clinics | 36,412, against 36,410 in the answer key |
| Names the AI matched correctly | 95.2% of 1,489 |
| Names it settled alone in the test (clinics 11 to 40) | 1,048 of 1,113, and 1,042 were right |
| Two more clinics, one on an unknown system | About ten minutes from files to matching numbers |
| Genie's answers | 9 of 10 |

## Files

| File | What it does |
|---|---|
| `plan.md` | The question, definitions and pass marks, written before anything was loaded |
| `make_group.py` | Invents the group, saves the answer key, then writes each clinic's files the way its system would |
| `local_check.py` | The same numbers in Python, as a second opinion |
| `sql/1` to `sql/4` | Load the files, describe each system, put lines in shared words and match patient files |
| `sql/5_answer_key.sql` | Loads the answer key, used only for scoring and to stand in for the person who decides |
| `sql/6_match_names.sql` | The AI matching, its scores and the cut-off |
| `sql/7_add_clinics.sql` | Adds clinics 41 and 42 |
| `sql/8_group_numbers.sql` | Reports as sent, the metric view and why clinics differ |
| `sql/9_checks.sql` | The checks |
| `dashboard.json` | The leaders' dashboard |
| `questions.json`, `results/` | Ten questions for Genie, its answers, the figures and the run record |

## Run it

Without Databricks (Python 3.10 or later):

```
pip install -r requirements.txt
python make_group.py out
python local_check.py out
python -m pytest
```

In Databricks (Free Edition is enough), run `sql/1_landing.sql` up to the volumes, upload `out/landing` for clinics 1 to 40 and `out/books`, then run the files in order. Upload clinics 41 and 42 just before `sql/7_add_clinics.sql`. The SQL uses the schema `workspace.clinic_group`. The AI steps cost usage and can give slightly different answers each time.

## Limits

Real files are messier than these. The person matching is good enough for counting and must never be used to merge medical records.
