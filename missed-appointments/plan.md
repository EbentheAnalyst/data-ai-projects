# The plan, fixed before any model was trained

**Question.** A clinic group can predict which bookings will be missed. What should a manager do with that prediction: call, double-book or nothing? What is each choice worth, and who pays for it?

**The benchmark.** `make_bookings.py` writes two years of bookings for a group of 12 clinics, with a full answer key. For every booking the key holds two outcomes: what happens if nobody calls, and what happens if somebody does. Real records can only ever hold one of the two. The key is used for scoring only.

**What the group is matched to.** Bookings are missed for two reasons, forgetting and not being able to come. A call helps much more with the first. The size of the effect is set so that a call to a client with a 15% or higher chance of missing cuts missed visits by about a fifth, as in a randomized trial at Massachusetts General Hospital (29.2% without the call, 22.8% with it, PMC5130951). Every client already gets a text message, so a call is measured on top of that.

**Dates.**

- History: December 1, 2024 to June 30, 2026.
- Pilot, inside the history: March 2 to May 31, 2026. A coin flip decides who gets a call. This is how the group learns what a call changes.
- Settings are chosen on July and August 2026.
- Test: September 1 to November 30, 2026. Looked at once.

**The prediction** is made three days before the visit, using only what a front desk would know by then. Neighbourhood is left out of the model and used only to check fairness.

**The choices compared,** with the same number of calls each (six per clinic per day):

1. Nobody is called.
2. Calls picked at random.
3. A simple rule: missed the last visit first, then the longest wait since booking.
4. Highest predicted risk of missing.
5. Risk times the price of the visit.
6. The change a call is expected to make, learned from the pilot, times the price of the visit.
7. The answer key's own best list, as a ceiling no real clinic could reach.

**Money.** A visit that happens is worth its price. A slot given up in time is worth half its price, because half are assumed to be filled again. A call costs $4. All three can be changed.

**Double-booking.** The same riskiest slots, six per clinic per day, each get a second client instead of a call. Measured: how often both people come, and whose visits carry the waiting.

**Fairness.** A third of the neighbourhoods are harder to travel from. Measured: how much of the calling, and how much of the waiting, falls on the people who live there.

**What would make this fail.** If the simple rule does as well as the model, the article says so. If calls don't pay for themselves, the article says so.

---

**Added on December 24, 2026, after the settings months and before the test was opened.**

- A ninth choice: no fixed number of calls. Call only when *risk × price × the share a call wins back* is more than the cost of the call. The pilot sets that share. On July and August it did better than six calls a day with about half the calls, so it is the choice I would recommend if the test agrees.
- A second source: 49,593 real appointments from a rehabilitation centre in Brazil (CC BY 4.0). The benchmark says what a decision is worth. The real records say why people miss visits, in the words the staff wrote down.
