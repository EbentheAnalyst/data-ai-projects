-- The list a clinic opens in the morning: visits three days out where a call is expected to win back more than it costs.
CREATE OR REPLACE VIEW workspace.missed_visits.call_list AS
SELECT clinic_id, visit_date, hour, client_id, service, price,
       round(risk, 2) AS chance_of_missing,
       round(gain, 2) AS call_is_worth,
       CASE WHEN missed_last = 1 THEN 'Missed the last visit'
            WHEN past_missed > 0 THEN 'Has missed before'
            WHEN NOT confirmed AND days_ahead >= 21 THEN 'Booked long ago, no reply to the text'
            WHEN NOT confirmed THEN 'No reply to the text'
            ELSE 'High price visit' END AS why
FROM workspace.missed_visits.scored
WHERE gain > 4;
