# Plan for the second reading, written before it was run

The first test (2,000 complaints, all banks together) found no clear gain from adding generative AI. Looking further, I noticed a gain when complaints were ranked inside one bank at a time. That was found after seeing the results, so it needs a fresh check.

- **New complaints:** 1,000 drawn at random from January to June 2026, none read before, from the eight companies with at least 1,000 complaints in that period and a payout rate above 5%.
- **Same reading:** same prompt, same AI model, outcomes hidden.
- **Two scores, both fixed before the reading:** the full model without generative AI, and the full model plus the AI's own guess, combined with weights learned from the first 3,000 complaints only.
- **The measure that decides:** the chance that a complaint that was paid ranks above one that was not, compared inside the same company (AUC within company). The gain is confirmed if the 95% range for the difference is above zero.
- **Also reported:** the share of payouts found when each company reads its top fifth.
