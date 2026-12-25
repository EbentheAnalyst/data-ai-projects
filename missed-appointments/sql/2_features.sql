-- What a front desk knows three days before each visit. A window over dates makes sure nothing later slips in.
CREATE OR REPLACE TABLE workspace.missed_visits.features AS
SELECT b.booking_id, b.client_id, b.clinic_id, b.visit_date, b.hour, b.service, b.minutes, b.price, b.days_ahead,
       b.booked_online, b.confirmed, b.called, b.outcome,
       c.age, c.distance_km, c.neighbourhood,
       weekday(b.visit_date) AS weekday,
       CAST(count(*) OVER known AS INT) AS past_visits,
       CAST(coalesce(sum(CASE WHEN b.outcome = 'missed' THEN 1 ELSE 0 END) OVER known, 0) AS INT) AS past_missed,
       CAST(coalesce(last_value(CASE WHEN b.outcome = 'missed' THEN 1 ELSE 0 END) OVER known, 0) AS INT) AS missed_last
FROM workspace.missed_visits.bookings b
JOIN workspace.missed_visits.clients c USING (client_id)
WINDOW known AS (PARTITION BY b.client_id ORDER BY b.visit_date
                 RANGE BETWEEN UNBOUNDED PRECEDING AND INTERVAL 4 DAYS PRECEDING);
