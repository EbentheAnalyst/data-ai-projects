# Who should you actually contact?

Most customer models predict who will buy. This project predicts who will act **because** you contacted them, using a public randomized email experiment with 64,000 retail customers.

## Result

For the women's merchandise email, contacting the 55% of customers with the highest predicted uplift kept **91%** of the extra website visits (95% range 80% to 106%). The usual approach, ranking people by how likely they are to visit, kept **65%** with the same number of emails.

| Who gets the email | Share contacted | Extra visits kept |
|---|---|---|
| Everyone | 100% | 100% |
| Uplift model | 55% | 91% |
| Customers who bought women's items before (a rule, no model) | 55% | 92% |
| Usual model: most likely to visit | 55% | 65% |
| Random pick | 55% | 55% |

Two findings matter as much as the headline:

- **A one-line rule matched the model.** I would put the rule into production.
- **The men's email needs no targeting.** It worked for nearly everyone, and no model could rank people usefully.

## Model scores

Women's email, on the locked-away customers:

| Score | Uplift model | Usual model |
|---|---|---|
| AUC for predicting visits | 0.56 | 0.63 |
| Recall in the chosen 55% | 67% | 69% |
| Precision in the chosen 55% | 18% | 19% |
| **Qini score** (extra visits per 1,000 customers above random, averaged over list sizes) | **8.7** (5.8 to 12.0) | 4.4 (1.4 to 7.3) |

The usual model is better at predicting visits and worse at finding the visits an email causes.

## Run it

```
pip install -r requirements.txt
python run.py          # downloads the data, trains, tests and writes results/results.json (a few minutes)
python -m pytest       # checks the method on benchmark customers whose true answers are known
```

`uplift.py` holds the models and the measurements. `run.py` runs the project from start to finish.

## How it was tested

- Models were compared by cross-validation on 60% of the customers. The other 40% were used once, for the results above.
- The women's email comparison was repeated on 30 other splits. The uplift model beat the usual model in all 30 (median 89% against 69%).
- The usual model was built four ways. The version reported is the strongest, and the uplift model beat all four.
- The uplift model's lead is clear when 45% to 80% of customers are contacted. On shorter lists the two are too close to separate.
- The record of who was emailed was shuffled 100 times. No shuffle scored as well as the real data.
- Ranges come from 1,000 bootstrap resamples of the test customers, with the trained models held fixed.

## Limits

- Visits are the outcome. Fewer than 1% of customers bought within the two weeks, so the split of sales between contacted and skipped customers is uncertain.
- Sending the men's email to everyone brought more visits than the women's email did, and choosing the best email for each person did no better.
- This is one retailer in 2008. Run your own test before you use the numbers.
- Group averages across the full data were viewed before the test customers were set aside, so the simple rule was not a completely blind guess.

## Data

[MineThatData E-Mail Analytics and Data Mining Challenge](https://blog.minethatdata.com/2008/03/minethatdata-e-mail-analytics-and-data.html), released by Kevin Hillstrom in 2008. The source states no licence, so the data is not included here. `run.py` downloads the copy hosted for the scikit-uplift library and checks that it is the expected file.
