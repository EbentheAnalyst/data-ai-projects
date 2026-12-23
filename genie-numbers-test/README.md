# One page took Databricks Genie from 50% to 92%

I asked Databricks Genie the same 12 business questions about a real online retailer, three times without help and three times with one page of definitions.

## Result

| What Genie received | Right | By round |
|---|---|---|
| The question | 18 of 36 (50%) | 6, 6 and 6 of 12 |
| The question and one page | 33 of 36 (92%) | 11, 11 and 11 of 12 |

- Without the page, Genie gave the same figure in all three rounds for every question, right or wrong.
- Of the 18 right answers without the page, 3 matched the answer key exactly. The other 15 used a different definition and landed inside the tolerance. With the page, 32 of 33 matched exactly. This exact-match check was added after seeing the results.
- The profit question was wrong all six times. The data has no costs, and Genie used sales as profit.

## How it was run

- 72 questions to Genie One through the Databricks Genie connector, in a Databricks Free Edition workspace, on December 23, 2026. Each question started a new conversation.
- The questions, the page, the answer key and the scoring rules (`scoring.md`) were fixed before the first question.
- All rounds without the page came first, because Genie One can use earlier conversations.
- All 72 questions were answered on the first attempt, and all 72 count.

## Files

- `messages.json`: the 72 messages in the order they were sent
- `how-we-measure.md`: the page of definitions
- `answers/`: Genie's replies, queries and result tables. `00.json` is a setup check and isn't scored.
- `score.py`: scores the replies and writes `results/results.json`
- `make_table.py`: builds the table from the public data and checks it against the answer key
- `load_sales_lines.py`: the notebook code that loaded the table into Databricks

Links and identifiers that point to my workspace were removed from the replies. Some result tables were copied from the reply or from Genie's progress steps, as the note in each file says.

## Run it

```
pip install -r requirements.txt
python score.py
python -m pytest
```

`score.py` reads the answer key from the [company-numbers-test](../company-numbers-test) folder. To rebuild the table, download `onlineretail2.rda` from the R package [onlineretail2](https://github.com/allanvc/onlineretail2) and run `python make_table.py onlineretail2.rda ../company-numbers-test`.

## Limits

One retailer, 12 questions and one day. The retailer didn't publish its definitions, so the page is mine and "right" means matching it. The order was fixed, with the page rounds last. The page was sent inside each message, so this doesn't test Pages, metric views or a tuned Genie Agent. No cost was measured.

## Data

Chen, D. (2012). Online Retail II. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D. Licensed under CC BY 4.0. The data is not included here.
