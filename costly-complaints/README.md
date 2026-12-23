# Which customer complaint will cost you money?

About one in six US bank account and credit card complaints ends with the company paying the customer. This project ranks complaints by how likely that is, and tests whether adding generative AI makes the ranking better.

## Result

Share of payouts found when each of eight large companies reads only its top fifth (1,000 new complaints, 172 payouts):

| Who chooses | Payouts found | AUC inside a company |
|---|---|---|
| Any order | 20% | 0.50 |
| Trained model: form, words and dollar amounts, 97,000 past complaints | 40% (35 to 47) | 0.75 (0.70 to 0.79) |
| Claude's own estimate, never shown a past result | 39% (33 to 46) | 0.76 (0.72 to 0.80) |
| Both together | 40% (34 to 47) | 0.77 (0.73 to 0.81) |

- **With no history, generative AI kept up with the trained model.** The gap between them is too small to separate.
- **Added to a good model, it helped a little.** The AUC gain inside a company was 0.02 (0.01 to 0.04). The number of payouts found in the top fifth didn't change.
- **Across all companies together, the first test found no clear gain.** See below.

## How it was tested

1. Models learned from complaints received July 2024 to September 2025. Tests used January to June 2026.
2. Claude read 1,000 complaints from late 2025, used to learn how to combine its answers with the model, and 2,000 from 2026, used for the first test. Adding all its answers changed the AUC by less than 0.01, with a range that includes zero.
3. A gain appeared when complaints were ranked inside one company at a time. That was noticed after seeing the results, so `ai/confirm-plan.md` was written before 1,000 new complaints were read. The gain held.

Claude Opus 5.6 did the reading as 40 fresh subagent sessions of 100 complaints in Claude Code on the web, on December 23, 2026. No API key was used. Sessions got `ai/prompt.md` and one file of complaints with random numbers. They were told not to open other files, but this was not enforced. The prompt says that about 15 in 100 complaints end in a payout. Stories over 6,000 characters were cut. One batch read twice gave nearly the same ranking (rank correlation 0.96).

## Files

- `complaints.py`: cleaning and the models that work without generative AI
- `compare.py`: both tests
- `run.py`: everything from download to `results/results.json`
- `ai/`: the prompts, the plan for the second test, all 4,000 answers, the repeat reading and five sample case summaries

## Run it

```
pip install -r requirements.txt
python run.py data        # downloads about 1.4 GB the first time
python -m pytest
```

## Limits

- The data says that a payout happened, not how much it was.
- Companies differ in how readily they pay, and a model learns their habits, fair or not.
- Only customers who agreed to publish their story are included.
- The complaints are public, so Claude may have seen some of them before.

## Data

[CFPB consumer complaint database, narratives archive](https://www.consumerfinance.gov/foia-requests/foia-electronic-reading-room/cfpb-consumer-complaint-database-narratives-archive/), US Consumer Financial Protection Bureau. The complaints are not included here, only their public numbers.
