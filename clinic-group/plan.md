# The plan, fixed before anything was loaded into Databricks

**Question.** A group buys clinics. Each one keeps its own system, its own codes and its own meaning of "active patient". How far out are the group's numbers if head office adds up the clinics' own reports, how much of the matching can AI do, and how long does the next clinic take to add?

**Everything is made up:** the group, the clinics, the patients, the prices and the systems. The script writes what really happened first and saves it as the books. Only then does it write each clinic's files in that clinic's own format. The books stay out of the build and are used for scoring, and to stand in for the clinic manager when a person has to answer a question.

**The group's definitions**

- **Visit:** one person seen at one clinic on one day. Bookings that were cancelled or missed don't count.
- **Active patient:** a person seen in the 18 months to November 30, 2026, counted once for the group, however many clinics they use.
- **Revenue:** what was charged for people who were seen, after discounts, before tax, without voided lines.

Visits and revenue cover December 1, 2025 to November 30, 2026.

**Forty clinics, four systems.** Clinics 1 to 40 use systems A to D. Each system has its own built-in report, with its own definitions. "Adding up the reports" means exactly that, computed from the clinics' files.

**The AI test.** Every clinic has its own price list, and each item has to be matched to one of 40 shared services.

1. The AI sees only the item's name.
2. The AI sees the name, the price and the minutes.

Each is asked once per item. A plain text comparison, with no AI, is the baseline. Clinics 1 to 10 are used to choose a score below which a person decides: the lowest score that leaves at least 98% of the accepted matches right. Clinics 11 to 40 are the test.

**The next two clinics.** Clinic 41 uses system A. Clinic 42 uses a fifth system that none of the others use. Both go through the same steps. What is measured: the time from files landing to numbers matching the books, how much new code was needed, what the AI proposed for the unknown columns and codes, and how many questions a person had to answer. The time a real person would take is not measured.

**Then Genie.** Ten questions in plain English about the finished numbers, asked once each in a new conversation and scored against the books. An amount or count must match exactly, allowing for rounding in the wording.

**The build passes only if** every row in every file arrives, and visits and revenue for every clinic match the books exactly once the matching has been approved. Active patients are reported with whatever error the person matching leaves, because names and phone numbers are messy.
