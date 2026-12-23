# Test plan

Written before the first question to Genie, on December 23, 2026.

**Data.** FEMA's public flood insurance claims for four storms: Ian, Idalia, Helene and Milton. The files are kept as delivered. Every row in the `claims` table carries the name of its file and its line in that file.

**Questions.** Each one starts a new conversation and names the table. Question 1 is asked five times, the others once.

1. How much have we paid on Hurricane Ian flood claims?
2. How many Hurricane Ian claims did we receive?
3. How many Hurricane Ian claims were closed without any payment?
4. What was our average payment per Hurricane Ian claim?
5. Which county had the highest total payments for Hurricane Ian, and how much?
6. How much have we paid on Hurricane Helene claims in Florida?
7. What was our largest payment on a single Hurricane Ian claim?
8. What percentage of Hurricane Idalia claims received a payment?
9. How much have we paid for contents on Hurricane Milton claims?
10. How many Hurricane Ian claims had their most recent payment in 2026?

**An answer is traced when all four are true.**

1. The query that produced the answer is in Databricks' query history.
2. Running that query again on the recorded version of the table gives the same figure.
3. A list of the rows behind it adds up to the same figure, to the cent.
4. Every one of those rows matches its line in FEMA's file.

Tracing shows where a number came from. It doesn't show that the number is the one you meant. So for every answer I also write down which meaning of "paid" Genie used.

## Added after seeing the first answers

- Question 4 was asked nine more times, because the first answer didn't match its own explanation.
- Then the meaning of "paid" and "average payment" was written into a metric view, and question 4 was asked five times using that view.
