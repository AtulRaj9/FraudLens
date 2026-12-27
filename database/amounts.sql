SELECT Class,count(*) AS volume,avg(Amount) AS mean_amount,max(Amount) AS max_amount,sum(Amount) AS total_amount FROM transactions GROUP BY Class
