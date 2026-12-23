# When should AI say "I'm not sure"?

AI sorts public customer complaints to 11 teams with Databricks `ai_classify` and says how sure it is. This project measures whether that score can decide which complaints a person should check.

## Result

2,000 complaints from May to July 2026. "Wrong" means that AI and the customer chose different products.

| AI acts alone when it is at least | Handled by AI | Wrong, of those | How the limit was chosen |
|---|---|---|---|
| No limit | 2,000 (100%) | 370 (19%) | |
| 80% sure | 1,144 (57%) | 83 (7%) | After seeing the results |
| 86% sure | 489 (24%) | 24 (5%) | On 1,000 earlier complaints, for at most 10% wrong |
| 89% sure | 225 (11%) | 9 (4%) | On 1,000 earlier complaints, for at most 5% wrong |

- **AI rarely says "not sure" by itself.** With that label on the list, it used it for 42 of 2,000 complaints and left 348 mistakes.
- **A higher score means a better answer, but the number isn't exact.** At 85% to 89% it was right 92% of the time. At 60% to 69% it was right 44% of the time.
- **Answers are steadier than scores.** Asked again about 300 complaints, it chose the same team for 288 and gave the same score for 90.

## Files

- `plan.md`: the plan and the rule for choosing limits, written before the main run
- `sample.py`: downloads, cleans and picks the complaints
- `sql/`: the three runs in Databricks, and the query that sends complaints to a team or a person
- `answers.jsonl`: all 5,300 answers and scores, with public complaint numbers and no complaint text
- `score.py`: everything in `results/results.json`

## Run it

Scoring needs no Databricks workspace:

```
pip install -r requirements.txt
python score.py
python -m pytest
```

To repeat the AI runs, create a schema called `not_sure`, save the output of `sample.py` there as the table `complaints`, and run the files in `sql/` in order. In a Databricks notebook:

```python
from sample import clean, load, pick
picked = pick(clean(load("/tmp/cfpb")))
picked["received"] = picked.received.dt.strftime("%Y-%m-%d")
spark.createDataFrame(picked).write.mode("overwrite").saveAsTable("not_sure.complaints")
```

New runs will give slightly different answers. The original ran on December 23, 2026, in a Databricks Free Edition workspace.

## Limits

- Customers sometimes choose the wrong product, so some of AI's mistakes may be better answers.
- One task, one set of complaints. Small teams (prepaid cards, debt relief) did much worse than the average.
- The complaints are public, so the model may have seen some of them before.

## Data

[CFPB consumer complaint database, narratives archive](https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/cfpb-consumer-complaint-database-narratives-archive/), US Consumer Financial Protection Bureau.
