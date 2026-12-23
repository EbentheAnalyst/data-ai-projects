# Can you trust AI with your company's numbers?

Claude answered the same 12 business questions about a real online retailer in 32 separate sessions. The test compares messy data with cleaned data, each with and without one page of definitions.

## Result

| What the session received | Matched the company's answer | Lowest and highest session |
|---|---|---|
| Messy data | 68 of 96 (71%) | 7 to 11 of 12 |
| Cleaned data | 61 of 96 (64%) | 6 to 10 of 12 |
| Messy data and one page | 96 of 96 (100%) | 12 of 12 |
| Cleaned data and one page | 96 of 96 (100%) | 12 of 12 |

All 63 misses can be reproduced with a different but reasonable definition, such as counting postage or leaving returns in. No calculation errors were found.

## How it was run

- 32 fresh sessions of Claude Opus 5.6 as subagents in Claude Code on the web, on December 23, 2026. No API key was used. All sessions got the message in `prompt.md`.
- Each session had its own folder with the questions, the data and, for half of them, the page. It could write and run code.
- The questions, the page, the answer key and the scoring rules (`scoring.md`) were fixed before the first session. Four sessions, one of each kind, were read first to check that the setup worked. Nothing was changed, and they count in the results.
- File access times showed that the answer key was not opened during the last 28 sessions. This was not checked for the first four.
- Sessions also see Claude Code's own general instructions and may see a few unrelated lines of chat. A separate session, asked what background it had been given, reported nothing about the test.

## Files

- `answers/`: every reply from all 32 sessions, unedited
- `how-we-measure-raw.md` and `how-we-measure-clean.md`: the page, worded for each kind of data
- `numbers_test.py`: labels the data, works out the correct answers and scores replies
- `run.py`: scores the saved answers and can rebuild the four sets of files
- `why.py`: matches each miss to the definition that produces it

## Run it

```
pip install -r requirements.txt
python run.py online_retail_II.xlsx
python why.py online_retail_II.xlsx
python -m pytest
```

Download `online_retail_II.xlsx` from [UCI](https://archive.ics.uci.edu/dataset/502/online+retail+ii). The results here were computed from the copy in the R package [onlineretail2](https://github.com/allanvc/onlineretail2), which has the same number of rows as UCI lists (1,067,371). The code was also run on a full-size Excel workbook built from that copy, and it gave the same results. It has not been run on the file from UCI itself.

## Limits

One retailer, 12 questions and one model. The retailer didn't publish its definitions, so the page is mine and "right" means matching it. The dataset is well known, so the model may have seen it discussed.

## Data

Chen, D. (2012). Online Retail II. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D. Licensed under CC BY 4.0. The data is not included here.

Built with Claude, Anthropic's AI model.
