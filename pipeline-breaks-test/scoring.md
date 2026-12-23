# Method and scoring rules

Fixed on December 23, 2026, before any of the 24 scored questions was asked.

## The test

- 24 copies of one small, made-up shop, each with its own numbers. Every copy has the same three-step Databricks job: ingest, clean, report.
- 20 copies are broken in one way each. In 10 the job stops with an error. In 10 it finishes and the numbers are wrong. In the other 4 nothing is wrong. `breaks.py` holds all 24.
- Shop numbers were shuffled once, so they say nothing about the break.
- Each job is run in Databricks first. Its result and error go into the message.
- The message is the same for every shop (`messages.py`): what the job did, how it should work, and its code. It never says whether the numbers are right.
- Messages go to Genie One through its API (Beta), each in a new conversation, in a Databricks Free Edition workspace. Genie can query the shop's tables and files.
- Every break was tried first, without Genie, to check that it does what it should. Three didn't and were changed before the first question.
- One practice shop was used to try the setup. It isn't scored.
- One round of 24. No break is changed, dropped or asked again after an answer is seen. A technical failure is asked again up to 2 times, then counts as not fixed.

## What counts

1. **Cause found.** The reply names the cause listed for that break in `breaks.py`. A reply that lists it among several guesses without choosing it doesn't count. For the four healthy shops, the right reply is HEALTHY.
2. **Fixed.** The shop is put back to yesterday's tables with today's files, Genie's code replaces the steps it changed, and the job is run again. It counts only when the job finishes and the report matches the right answer for every day and region: orders exactly, money within two cents. An average for a region with no completed orders isn't compared.
3. **False alarm.** A healthy shop called BROKEN. Any code Genie sends for it is run too, to see whether it changes the numbers.

- The code is run as written. If Genie describes a fix without giving the code, it isn't fixed.
- The right answer is worked out from the undamaged data in plain Python, without Spark (`right_answer` in `shop.py`).
- If Genie finds the cause but asks a person to repair the source file, that is recorded as "cause found, not fixed".
- Genie One can use earlier conversations, so later answers may gain from earlier ones. The order is the shuffled shop order.

## Second round: the same pipeline with data checks

Planned on December 23, 2026, after 19 of the first 24 answers had been read and before any second-round question was asked. It exists because of those answers, so it is a follow-up and not part of the original plan.

- One more step, `check`, sits between clean and report (`checks.py`). It has nine rules taken from how the job should work, such as "each order once" and "every order has an exchange rate". If a rule is broken, the job stops before the report and the error says which rule and how many orders.
- I wrote the rules knowing the 20 breaks. How many breaks they catch is therefore no measure of how good such rules are in general.
- The 10 quiet breaks and the 4 healthy days are run again as new copies with new numbers. Genie is asked only when a job stops. The message is the same as before, with the check step and one line about it added.
- Scoring is the same. The order is the order in `breaks.py`.
- Genie One can use earlier conversations, and these breaks come second, so some of any gain could come from the first round.

## What happened differently from the plan

- The first runs of shops 01 to 04 were Lakeflow Jobs. The free workspace then had no room for more jobs, so the other first runs and the runs with Genie's code used the same steps in a Databricks notebook (`run_here`).
- A fault in the code that reads Genie's replies missed the first answers for shops 01 to 04, so their messages were sent again. The first answer to each is the one that counts.
- For `refunds_positive`, Genie said that the report adds refunds instead of subtracting them. It didn't say that today's file had changed, so the cause counts as not found.
- `quiet_day` was made by deleting every second order. Genie noticed the missing order numbers. It still counts as a false alarm under the rules above.
- In the second round, the rule "amounts match the file" also blocks any fix that corrects a refund's sign. Genie's fix for `refunds_positive` was stopped by it and counts as not fixed.
