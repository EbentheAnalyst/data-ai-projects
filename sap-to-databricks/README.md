# SAP says 100. It means 10,000.

An end-to-end move from SAP's table layouts to Databricks, with proof that the numbers match.

SAP stores 10,000 yen as `100.00`. Inside SAP you never notice. Copy the table and the rule stays behind. This project moves ten SAP-style tables to Databricks, puts SAP's rules back and checks the result against the company's own books.

**The company was built for this test, with a full answer key,** including customers, prices and exchange rates. The table and field names are SAP's. No SAP system was used, and SAP had no part in this project.

## Result

| Check | Result |
|---|---|
| Rows sent and received | 417,750 and 417,750, in 20 files |
| Order lines that match the books | 83,576 of 83,576, to the cent |
| Net orders, January to November 2026 | $315,103,384.09 in both |
| The same figure from a plain copy, with none of SAP's rules | 1,758,133,018.24, with currencies mixed together |
| Finance documents where debits equal credits | 85,218 of 85,218 |
| Customers whose open balance matches | 1,386 of 1,386 |
| Genie's answers that match the books | 10 of 10 |

## How it works

```
SAP-style files          Databricks (Unity Catalog)
vbak, vbap        ->  streaming tables, as delivered  ->  AUTO CDC, current version  -+
kna1, makt, t001  ->  tables, as delivered  ------------------------------------------+->  order_lines  ->  net_orders  ->  Genie
tcurx, tcurr, tcurf ->  tables, as delivered  ->  four functions with SAP's rules  ---+
bkpf, bseg        ->  tables, as delivered  ->  owed
                                                         the books  ->  final check, line by line
```

## Files

| File | What it does |
|---|---|
| `plan.md` | The question, the six rules and the pass marks, written before anything was loaded |
| `make_company.py` | Invents the company, saves its books, then writes the same business the way SAP stores it |
| `sql/1` to `sql/3` | Load the files, apply the changes and load the other tables |
| `sql/4_rules.sql` | SAP's storage rules as four functions |
| `sql/5` to `sql/7` | Order lines in plain words, what customers owe, and the metric view |
| `sql/8_proof.sql` | The checks against the books |
| `sql/9_switches.sql` | The total with each of the six rules on or off |
| `local_check.py` | The same total worked out in Python, as a second opinion |
| `questions.md`, `answers/genie.json`, `answer_key.py` | Ten questions for Genie, its answers and the right ones |
| `results/results.json` | The figures from December 23, 2026 |
| `sql/10_run_record.sql`, `results/run_record.json` | Databricks' own record of the run, and nine entries from it |

## Run it

Without Databricks (Python 3.10 or later):

```
pip install -r requirements.txt
python make_company.py out
python local_check.py out
python answer_key.py out
python -m pytest
```

In Databricks (Free Edition is enough):

1. Create the schema `workspace.sap_move` and two volumes in it, `landing` and `books`.
2. In a notebook, run `make_company.py` and copy its `landing` and `books` folders to the volumes. Leave out the `changes_` files for now.
3. Run `sql/1` to `sql/7` in order.
4. Copy the `changes_` files to `landing`. Refresh `vbak_raw` and `vbap_raw`, then `vbak` and `vbap`, then `order_lines`.
5. Run `sql/8_proof.sql`.

The script gives the same company every time, so your figures should match these.

## Limits

- A real SAP system has thousands of tables, custom fields and years of exceptions. This project follows documented storage rules on ten tables.
- The official SAP Business Data Cloud connector wasn't tested. It needs a paid SAP product.
- The size of each mistake depends on this test company.
- It is far too small to say anything about speed or cost.
