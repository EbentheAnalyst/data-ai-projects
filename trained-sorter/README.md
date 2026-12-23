# Should you train your own AI?

A ready-made AI and a trained model sort the same 2,000 public customer complaints to 11 teams. This project measures whether training on past complaints beats Databricks `ai_classify` with no examples, and what happens when the two work together. It follows [ai-not-sure](../ai-not-sure/).

## Result

Complaints from May to July 2026. "Wrong" means that the answer and the customer's own choice differ.

| Sorter | Examples it learned from | Wrong of 2,000 | Wrong among the 1,144 it is most sure about |
|---|---|---|---|
| Ready-made AI | 0 | 370 | 83 |
| Trained model | 62,409 | 377 | 54 |
| Both together | 62,409, plus 1,000 to weigh the two | 325 | 46 |

- **The ready-made AI and the trained model did equally well** (p = 0.73).
- **Together they made 45 fewer mistakes than the AI alone** (95% range: 19 to 70, p = 0.0007).
- **A simple rule works too.** The two agreed on 1,637 complaints, and 159 of those answers were wrong.
- **More examples help less and less.** With 1,000 the model got 596 wrong, with 10,000 it got 404 and with 62,409 it got 377.

## Files

- `plan.md`: the plan, written before any result, and the settings chosen before the final test
- `sample.py`: downloads, cleans and picks the complaints, the same as in `ai-not-sure`
- `tune.py`: tries six versions of the model on 1,000 separate complaints
- `train.py`: removes near copies of test complaints, trains the model and saves its answers
- `compare.py`: everything in `results/results.json`
- `answers.jsonl`: the AI's saved answers, from `ai-not-sure`
- `predictions.jsonl`: the trained model's probability for each team, with public complaint numbers and no complaint text

## Run it

```
pip install -r requirements.txt
python compare.py
python -m pytest
```

That repeats the comparison from the saved answers. `python train.py` downloads the public files and trains again. The original ran on December 23, 2026, on serverless compute in a Databricks Free Edition workspace.

## Limits

- One task and one set of public complaints. Your own data may give a different answer.
- The model is a simple one. A tuned large language model wasn't tested.
- Small teams (debt relief, prepaid cards) did poorly, and the AI alone did better than both together on personal loans and credit reports.
- Customers sometimes choose the wrong product, so some mistakes may be better answers.

## Data

[CFPB consumer complaint database, narratives archive](https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/cfpb-consumer-complaint-database-narratives-archive/), US Consumer Financial Protection Bureau.
