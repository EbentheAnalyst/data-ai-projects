# The plan, written before any result

December 23, 2026. A follow-up to [ai-not-sure](../ai-not-sure/), where Databricks `ai_classify` sorted 2,000 complaints to 11 teams and got 370 wrong with no training.

**Question.** If a model learns from complaints that were already sorted, how many of those 370 mistakes disappear?

**Data.** The same public CFPB files, cleaned by the same code.

- Training: every complaint received January to April 2026, except the 1,060 already used as the pilot and setting groups.
- Setting: the same 1,000 complaints from January to April. All choices are made here.
- Checking: the same 2,000 complaints from May to July. They are scored once, at the end, after every choice is fixed.

**Right answer.** The product the customer chose, as before. It isn't perfect, because customers choose the wrong box too.

**What is compared, on the 2,000 checking complaints.**

1. *AI alone:* the saved `ai_classify` answers (370 wrong).
2. *Trained model alone:* word patterns, with or without letter patterns, and logistic regression. A few settings are tried and the one with the fewest mistakes in the setting group is kept.
3. *Both together:* a small model, fitted on the setting group, that weighs the trained model's probabilities and the AI's answer and score.
4. *Two opinions:* act alone only when the AI and the trained model agree, and send the rest to a person.

**What is measured.**

- Main number: mistakes out of 2,000 for 1, 2 and 3, with a paired test (McNemar) against the AI alone.
- Mistakes among the 1,144 complaints each is most sure about, because the AI left 83 wrong at that amount of work. Ties are shared out evenly.
- For 4: how many complaints are handled alone and how many of those are wrong.
- Results for each team, small teams included.
- How the result changes with 1,000, 10,000 and all training complaints.

Whatever it shows is reported, including no improvement.

## Settings, chosen on the setting group before the checking group was scored

**One change to the training data.** A check in the code stopped the first run: some training complaints opened with the same words as test complaints. Many people send the same template letter, so 1,155 near copies of setting or checking complaints were taken out of the training data. That left 62,409. A near copy shares at least a quarter of its eight-word runs with the other complaint, measured on the shorter of the two. The settings below were chosen after this.

The AI got 212 of the 1,000 setting complaints wrong. The trained model:

| Uses | Strength 1 | 3 | 10 |
|---|---|---|---|
| Words | 216 | 206 | **204** |
| Words and letters | 206 | 205 | 224 |

Words with strength 10 is kept. The strength of the small model that weighs both opinions is picked from five values by cross-validation inside the setting group.
