SELECT risk,count(*) AS volume,sum(Class) AS confirmed,sum(Amount) AS amount,avg(Class) AS fraud_rate FROM review WHERE run_id=? GROUP BY risk
