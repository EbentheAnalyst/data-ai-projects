# The plan, written before the main run

December 23, 2026. A 60-complaint pilot checks that the SQL works. It is not part of any result.

The pilot changed one thing. The first wording sent complaints about lenders to `credit_report` whenever a credit report was mentioned (43 of 60 right). One sentence of instruction and a clearer label fixed most of that (47 of 60). The wording was then frozen.

**Question.** When AI sorts customer complaints and says how sure it is, can that score decide which ones a person should check?

**Data.** US public complaints from the CFPB, January to July 2026, with a story. One row per complaint, copied stories removed. Stories are cut at 6,000 characters.

- Setting: 1,000 complaints received January to April, used to choose the limit.
- Checking: 2,000 complaints received May to July, used to test it. All headline numbers come from these.

**Task.** Send each complaint to one of 11 teams, using only the story.

**Right answer.** The product the customer chose on the form. It isn't perfect, because customers choose the wrong box too. Any mismatch counts as a mistake by the AI.

**Runs.** Databricks `ai_classify` version 2.1 with confidence scores, once per complaint, first answer kept.

1. *Score:* 11 teams, all 3,000 complaints.
2. *Not sure button:* the same, plus a twelfth label, `not_sure`, on the 2,000 checking complaints. A `not_sure` answer goes to a person.
3. *Repeat:* run 1 again on the first 300 checking complaints.

**What is measured.**

- How often the AI is right at each level of confidence.
- For every limit from 0 to 1: the share AI handles alone, and how many of those are wrong.
- The chosen limit: the lowest one at which no more than 5 in 100 of the complaints AI handles alone are wrong in the setting group, with at least 100 complaints handled. If no limit reaches 5, use 10. If none reaches 10, report that. The same limit is then applied to the checking group, whatever it shows.
- Score against button: when both send the same number of complaints to a person, which leaves fewer mistakes behind.
- Failed calls and answers without a score are counted and go to a person.
