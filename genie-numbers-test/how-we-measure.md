# How we measure sales

One page, agreed by finance and sales. Use these rules for every sales question.

**The data**
- The `sales_lines` table has one row for each line of an invoice. `amount` = quantity x unit price, in pounds. Returns are negative.
- `line_type` says what each row is. Only "product sale" and "product return" rows are products.
- The data ends on December 9, 2011.

**What our words mean**
- **Sales**: product amounts after returns. Returns count in the period they were recorded.
- **Sales before returns**: "product sale" rows only.
- **Order**: an invoice with at least one "product sale" row.
- **Average order value**: sales before returns, divided by the number of orders.
- **Return rate**: the value of returned products, divided by sales before returns.
- **Customer**: a customer number with at least one order. Lines with no customer number count in sales but not in customer counts.

**Rules for answering**
- Never compare a part period with a full one. Compare the same days in each year.
- If the data can't answer the question, say so and say what is missing. Don't estimate it.
