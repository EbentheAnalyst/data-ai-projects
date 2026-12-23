-- 7. The number itself, defined once for people, dashboards and Genie.
CREATE OR REPLACE VIEW workspace.sap_move.net_orders
WITH METRICS LANGUAGE YAML AS $$
version: 1.1
comment: "Net orders from SAP: orders minus returns and credits, without rejected or deleted lines."
source: workspace.sap_move.order_lines
dimensions:
  - name: order_date
    expr: order_date
    comment: "Date of the order"
  - name: order_month
    expr: date_trunc('MONTH', order_date)
    comment: "Month of the order"
  - name: country
    expr: country
    comment: "Country of the company that sold it"
  - name: customer
    expr: customer
    comment: "Customer name. The same name can belong to one customer only."
  - name: product
    expr: product
    comment: "Product name in English"
  - name: kind
    expr: kind
    comment: "Order, Return or Credit"
  - name: currency
    expr: currency
    comment: "Currency of the order"
measures:
  - name: net_orders_cad
    expr: SUM(amount_cad)
    comment: "Net orders in Canadian dollars. Use this for sales, revenue or orders in money."
    display_name: "Net orders (CAD)"
    synonyms: ["sales", "net sales", "revenue"]
  - name: orders
    expr: COUNT(DISTINCT order_no) FILTER (WHERE kind = 'Order')
    comment: "Number of orders with at least one line that counts"
  - name: returned_cad
    expr: -SUM(amount_cad) FILTER (WHERE kind = 'Return')
    comment: "Value of returns in Canadian dollars, as a positive number"
$$;
