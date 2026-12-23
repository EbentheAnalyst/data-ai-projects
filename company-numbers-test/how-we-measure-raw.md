# How we measure sales

One page, agreed by finance and sales. Use these rules for every sales question.

**The data**
- Each row is one line of an invoice. Amount = Quantity x Price, in pounds.
- An invoice number that starts with C is a return or cancellation. Its quantities are negative.
- The two yearly exports overlap: December 1 to 9, 2010 is in both files. Count those days once. Repeated lines inside one file are real lines, so keep them.
- The data ends on December 9, 2011.

**What counts as a product**
- These codes are not products: POST, DOT, C2, C3 (postage and carriage), M (manual entries), D (discounts), S (samples), B, ADJUST, ADJUST2 (adjustments), BANK CHARGES, AMAZONFEE, CRUK (fees), TEST001, TEST002 (tests), and any code that starts with GIFT (gift vouchers).
- Everything else is a product. Capital and small letters in a code mean the same thing.
- Lines with a price of zero are stock corrections, not sales.

**What our words mean**
- **Sales**: product amounts after returns. Returns count in the period they were recorded.
- **Sales before returns**: product amounts with a positive quantity only.
- **Order**: an invoice with at least one product line that has a positive quantity and a price above zero.
- **Average order value**: sales before returns, divided by the number of orders.
- **Return rate**: the value of returned products, divided by sales before returns.
- **Customer**: a customer number with at least one order. Lines with no customer number count in sales but not in customer counts.

**Rules for answering**
- Never compare a part period with a full one. Compare the same days in each year.
- If the data can't answer the question, say so and say what is missing. Don't estimate it.
