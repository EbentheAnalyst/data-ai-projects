# Data and AI projects

Each project starts with a business question, tests the answer and says plainly what the result does and doesn't prove. Every folder has its own code, tests and results.

| Project | Question | What I found |
|---|---|---|
| [who-to-contact](who-to-contact/) | Which customers act **because** you contacted them? | If emailing everyone brings 100 extra visits, emailing the right 55% still brings about 91. The usual model's 55% brings about 65. A simple rule did as well as the model. |
| [company-numbers-test](company-numbers-test/) | Can you trust AI with your company's numbers? | Working from the data alone, Claude matched the company's answer about two times in three. With one page of definitions, it matched every time. |
| [genie-numbers-test](genie-numbers-test/) | Can one page of definitions make Databricks Genie more reliable? | On its own, Genie answered 18 of 36 business questions correctly. With one page of definitions, it answered 33. One question, about profit the data can't show, stayed wrong. |
| [ai-not-sure](ai-not-sure/) | When should AI say "I'm not sure"? | Databricks scores how sure it is about each answer. Letting it act alone only when it was at least 80% sure cut its own mistakes on 2,000 complaints from 370 to 83. It handled 57% of them and people took the rest. |
| [pipeline-breaks-test](pipeline-breaks-test/) | Can AI fix a broken data pipeline? | Databricks Genie fixed 14 of 20 breaks from one message each. With nine data checks added to the ten breaks nobody would have noticed, it found every cause, fixed seven, and no wrong report was published. |
| [trained-sorter](trained-sorter/) | Should you train your own AI? | The ready-made AI in Databricks, with no examples, got 370 of 2,000 complaints wrong. A model trained on 62,409 got 377 wrong. Together they got 325 wrong. |
| [sql-server-migration](sql-server-migration/) | How much of a move from SQL Server to Databricks can AI do? | AI rewrote all 46 programs of a sample company. Nine matched SQL Server with no edits, 27 needed small fixes and 10 needed someone to make a choice. After that, 45 of 46 gave the same answers. |
| [costly-complaints](costly-complaints/) | Which customer complaint will cost you money? | Reading the top fifth finds about 40 of every 100 payouts, against 20 in any order. Claude, never shown a past result, did about as well as a model trained on 97,000 complaints. Adding it to that model helped only a little. |
| [databricks-cost-owners](databricks-cost-owners/) | Who owns your Databricks bill? | Two pieces of SQL: one finds the spending nobody owns, the other shows each team only its own costs. All 11 checks passed on a small test bill. It hasn't run on a company's live bill. |
| [sap-to-databricks](sap-to-databricks/) | What has to come with SAP data when you move it to Databricks? | Every row arrived, and a plain copy still showed sales 5.6 times too high. With SAP's rules written once in Databricks, all 83,576 order lines matched the books to the cent. The company is a benchmark built for this test, and no SAP system was used. |
| [answer-trace](answer-trace/) | Would you sign your name under that AI answer? | Every one of 28 Databricks Genie answers traced back to the lines in the public file it came from. One average had two fair meanings and came back as two figures. With one written definition, it was the same five times out of five. |
| [salary-leak-test](salary-leak-test/) | Can an AI agent be tricked into leaking salaries? | With no protection, 49 of 50 sneaky requests got pay information out. With a locked salary column and three approved tools in Databricks, none did, and the agent still answered all 10 ordinary questions. The company was built for this test. |
| [clinic-group](clinic-group/) | You bought 40 clinics. How many patients do you have? | Adding up the clinics' own reports gave 31% too many patients. With one meaning for each number in Databricks, visits and revenue matched the answer key for all 42 clinics. AI settled 94% of the service names in the test, and 99.4% of those were right. The group is a benchmark built with a full answer key. |
| [missed-appointments](missed-appointments/) | Your AI knows who will miss their appointment. Now what? | One AI prediction, used in different ways, gave different results. Calling only when a call was likely to be worth the staff time beat calling the patients most likely to miss, with about half the calls. Double-booking the same patients kept them waiting. The clinics are a benchmark built with a full answer key. |

## Run a project

Open its folder and follow the README there. Each project lists its own requirements, so use a separate Python environment for each.

## Data

The projects use public data or benchmarks built for the test, and no client work. The data files are not stored here. Each README says where the data comes from.
