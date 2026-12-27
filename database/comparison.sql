SELECT model,split,threshold,precision,recall,f1,roc_auc,ap,tn,fp,fn,tp,fit_seconds,predict_seconds,selected FROM metrics JOIN runs USING(run_id) ORDER BY trained_at DESC,split,f1 DESC
