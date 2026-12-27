SELECT id,Time,Amount,Class,score FROM review JOIN flagged USING(run_id,id) WHERE run_id=? ORDER BY Time DESC,id DESC LIMIT 12
