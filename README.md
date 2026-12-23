# Data and AI projects

Each project starts with a business question, tests the answer on public data and says plainly what the result does and doesn't prove. Every folder has its own code, tests and results.

| Project | Question | What I found |
|---|---|---|
| [who-to-contact](who-to-contact/) | Which customers act **because** you contacted them? | If emailing everyone brings 100 extra visits, emailing the right 55% still brings about 91. The usual model's 55% brings about 65. A simple rule did as well as the model. |
| [company-numbers-test](company-numbers-test/) | Can you trust AI with your company's numbers? | Working from the data alone, Claude matched the company's answer about two times in three. With one page of definitions, it matched every time. |
| [costly-complaints](costly-complaints/) | Which customer complaint will cost you money? | Reading the top fifth finds about 40 of every 100 payouts, against 20 in any order. Claude, never shown a past result, did about as well as a model trained on 97,000 complaints. Adding it to that model helped only a little. |

## Run a project

Open its folder and follow the README there. Each project lists its own requirements, so use a separate Python environment for each.

## Data

The projects use public data only and no client work. The data files are not stored here. Each README says where the data comes from.
