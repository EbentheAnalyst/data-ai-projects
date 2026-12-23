# The plan, fixed before anything was loaded into Databricks

Written December 23, 2026.

**Question.** When SAP tables are copied to Databricks, what has to come with them so the sales number is still right?

**The company is made up.** I wrote the business first, in plain terms: who ordered what, in which currency, and what came back. The script saves that as the books. Only then does it turn the same orders into SAP's table layouts, following SAP's storage rules. The books are the answer key. They stay out of the build and are loaded only for the final check.

**The number.** Net orders, January to November 2026, in Canadian dollars. Net means orders minus returns and credits, without rejected or deleted lines, after all the changes that arrived in the first five days of December.

**Six things to get right,** each switched on or off by itself to see what it does to the number:

1. Leave out the training system (field `MANDT`)
2. Subtract returns and credits, and leave out rejected lines (`VBTYP`, `ABGRU`)
3. Put the decimal point back (table `TCURX`)
4. Convert to Canadian dollars (tables `TCURR` and `TCURF`)
5. Use one language for product names (`SPRAS`)
6. Apply the changes that came after the first copy

**The move passes only if all of these hold:**

- Every row in every file is in Databricks.
- Every order line matches the books to the cent, with none missing and none extra.
- The total, each country and each product match the books.
- In the finance tables, debits equal credits in every document.
- What customers owe on November 30 matches the books, by customer.

**Then Genie.** Ten questions, one new conversation each, asked once, scored against the books.
