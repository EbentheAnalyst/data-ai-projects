-- The rule: AI acts only when it is sure enough. An answer without a score goes to a person.
SELECT CASE WHEN answer:response[0].confidence_score::double >= 0.80
            THEN answer:response[0].value::string
            ELSE 'a person' END AS goes_to,
       count(*) AS complaints
FROM not_sure.answers
WHERE part = 'checking' AND run = 'score'
GROUP BY goes_to
ORDER BY complaints DESC;
