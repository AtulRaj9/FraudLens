SELECT CAST(Time/3600 AS INTEGER) AS hour,count(*) AS volume,sum(Class) AS fraud FROM transactions GROUP BY hour ORDER BY hour
