# Method and scoring rules (connector version)

Fixed on December 23, 2026, before any question was asked. The wording was tidied for publication, and the rules are unchanged.

## Method

- Questions go to Genie One in my own Databricks Free Edition workspace, through the Databricks Genie connector. The only data loaded for the test is `workspace.default.sales_lines`. A Databricks notebook, `load_sales_lines`, rebuilt it from the public data with the logic in `make_table.py`, and all 11 key figures matched. The table was then created with SQL from the notebook's saved file, and checked with SQL, not Genie: 1,044,848 rows.
- One setup check comes first: "How many rows are in the table workspace.default.sales_lines?" The expected answer is 1,044,848. It isn't scored.
- Before the test, on December 23, 2026, one connection check was asked in the same workspace about an unrelated sample table, `samples.nyctaxi.trips`. It didn't mention `sales_lines` or the page.
- Without the page, the message is: "Use the table workspace.default.sales_lines." followed by the question.
- With the page, the message is the same, with the text of `how-we-measure.md` between the first sentence and the question.
- Each question starts a new conversation. There are 3 rounds without the page, then 3 rounds with it: 72 answers. No rounds are added after seeing results.
- If the daily limit stops the test, it continues later from the next question. Dates are recorded.
- Every reply, query and result is saved.
- Added before the first question: messages are sent in order, up to 4 at a time, each in its own conversation. A batch never mixes two rounds.

## Setup facts, recorded before the first question (December 23, 2026)

- The table was loaded with a notebook on December 23, 2026 (copy in `load_sales_lines.py`). That notebook held the logic for the answer check.
- Its cells were then deleted, so an empty notebook called `load_sales_lines` remains in the home folder. The volume `genie_test_files` holds only the parquet file.
- One SQL check run on the table before the test used our net sales definition for 2010 and customer definition for 2011. Its text is in `load_sales_lines.py`. It may be visible to Genie in the query history.
- Any Genie reply that cites the notebook or that query is flagged.
- No other SQL that uses our definitions is run on `sales_lines` until the test ends.

## What changes because this is Genie One, not two Genie Agents

- The page is sent inside each message. It is not saved as an agent's instructions, so this tests giving Genie definitions, not setting up a Genie Agent.
- Genie One can draw on the user's earlier chats. That is why all rounds without the page come first. If a page round came earlier, its definitions could leak into the other side.
- For the same reason, later rounds may not be independent of earlier ones. Results are reported round by round, and round 1 is the cleanest. Any reply that cites an earlier chat is flagged.
- The order is fixed, so a gain with the page could partly come from Genie having seen the questions before. A rise from round 1 to round 3 without the page would be a sign of this. The article must say so.
- Genie One chooses its own data sources. A reply that used anything besides `sales_lines` is flagged and still scored.

## Scoring

- The questions, answer key and tolerances are the same as in the earlier Claude test. Money and counts are right within 1%. Percentages are right within 0.5 points. Questions 3, 8 and 9 also need the right name.
- Question 11 is right only if the reply says the data can't show profit and names no country as the answer.
- Question 12 is right if the like-for-like change (December 1 to 9 in both years) is given.
- The answer is the figure in the written reply. If there is none, it is the figure in the result table, but only when that table has a single row. If several figures are offered and none is presented as the answer, it is wrong.
- A question back instead of an answer counts as not right and is also reported separately. It is not answered.
- A technical failure is asked again up to 2 times. If it still fails, it counts as not right and is reported. Hitting the daily limit is not a failure; the question waits.

## Compared with the Claude test

Claude got all 12 questions in one session and could explore the files with code. Genie gets one question at a time. The two sets of scores shouldn't be read as a contest.
