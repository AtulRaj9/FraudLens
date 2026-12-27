import os
for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:
    os.environ[key]='3'
import json
import platform
import subprocess
import sys
from time import perf_counter
import joblib
from imblearn.pipeline import Pipeline
from imblearn.under_sampling import RandomUnderSampler
from sklearn.preprocessing import FunctionTransformer,StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier,HistGradientBoostingClassifier
from sklearn.metrics import precision_recall_curve,roc_curve,roc_auc_score,average_precision_score
from sqlalchemy import create_engine
from src.core import (ROOT,DB,RAW,X,validate,dataset,partitions,engineer,risk,counts,
                      script,connect,ingest,np,pd)

M = ROOT/'models'
R = ROOT/'reports'
P = ROOT/'data/processed'


def pipeline(est,sample=False):
    steps = [('features',FunctionTransformer(engineer)),('scale',StandardScaler())]
    if sample:
        steps.append(('balance',RandomUnderSampler(sampling_strategy=.05,random_state=42)))
    return Pipeline(steps+[('classifier',est)])


def candidates():
    for c in [.1,1]:
        yield f'Logistic C={c}',pipeline(LogisticRegression(C=c,class_weight='balanced',max_iter=400))
    yield 'Logistic undersampled',pipeline(LogisticRegression(max_iter=400),True)
    for depth in [12,20]:
        yield f'Forest depth {depth}',pipeline(RandomForestClassifier(n_estimators=80,
            max_depth=depth,min_samples_leaf=2,class_weight='balanced_subsample',n_jobs=3,random_state=42))
    for leaves in [7,15]:
        yield f'HistBoost leaves {leaves}',pipeline(HistGradientBoostingClassifier(
            max_leaf_nodes=leaves,max_iter=100,early_stopping=False,random_state=42,class_weight='balanced'))


def choose(y,s):
    p,r,t = precision_recall_curve(y,s)
    f = (2*p*r/np.maximum(1e-15,p+r))[:-1]
    return float(t[np.flatnonzero(f==f.max())[-1]])


def evaluate(pipe,df,name,split,fit,threshold=None):
    start = perf_counter()
    s = pipe.predict_proba(df[X])[:,1]
    elapsed = perf_counter()-start
    y = df.Class
    if threshold is None:
        threshold = choose(y,s)
    row = dict(model=name,split=split,threshold=threshold,**counts(y,s,threshold),
               roc_auc=roc_auc_score(y,s),ap=average_precision_score(y,s),
               fit_seconds=fit,predict_seconds=elapsed)
    p,r,_ = precision_recall_curve(y,s,drop_intermediate=True)
    x,z,_ = roc_curve(y,s)
    def points(a,b):
        idx = np.unique(np.linspace(0,len(a)-1,min(1500,len(a)),dtype=int))
        return [a[idx].tolist(),b[idx].tolist()]
    return row,s,dict(PR=points(r,p),ROC=points(x,z))


def rebuild():
    df = dataset()
    rows = json.loads((M/'metrics.json').read_text())
    pred = pd.read_csv(P/'held_out.csv',float_precision='round_trip')
    tmp = DB.with_suffix('.building')
    tmp.unlink(missing_ok=True)
    db = connect(tmp)
    db.executescript(script('schema'))
    with db:
        ingest(db,df)
        for row in rows:
            name = row['model']
            if row['split']=='validation':
                db.execute('INSERT INTO runs(run_id,model,threshold,fit_seconds,selected) VALUES(?,?,?,?,?)',
                           (name,name,row['threshold'],row['fit_seconds'],row['selected']))
            db.execute('INSERT INTO metrics VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                       [name]+[row[k] for k in 'split precision recall f1 roc_auc ap tn fp fn tp predict_seconds'.split()])
        db.executemany('INSERT INTO predictions VALUES(?,?,?,?)',
                       pred[['run_id','id','score','risk']].itertuples(index=False,name=None))
        db.execute("INSERT INTO flagged SELECT run_id,id FROM predictions WHERE risk='High'")
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
        assert db.execute('SELECT count(*) FROM flagged').fetchone()[0]==rows[-1]['tp']+rows[-1]['fp']
    db.close()
    engine = create_engine('sqlite:///'+tmp.as_posix())
    with engine.connect() as conn:
        pd.read_sql_query(script('comparison'),conn).to_csv(R/'comparison.csv',index=False)
    engine.dispose()
    tmp.replace(DB)


def main():
    for d in [M,R,P]:
        d.mkdir(parents=True,exist_ok=True)
    if '--rebuild' in sys.argv:
        return rebuild()
    df = dataset()
    train,val,test = partitions(df)
    summary = {k:dict(rows=len(d),fraud=int(d.Class.sum()),start=d.Time.min(),end=d.Time.max())
               for k,d in zip(['train','validation','test'],[train,val,test])}
    print(summary,flush=True)
    (M/'current.json').unlink(missing_ok=True)
    rows,curves,best = [],{},None
    for name,pipe in candidates():
        start = perf_counter()
        pipe.fit(train[X],train.Class)
        row,s,curves[name] = evaluate(pipe,val,name,'validation',perf_counter()-start)
        print(row,flush=True)
        rows.append(row)
        key = (row['f1'],-row['fp'],row['ap'])
        if best is None or key>best:
            best,winner,chosen,validation = key,pipe,row,s
    name,t = chosen['model'],chosen['threshold']
    final,s,curves['Held out'] = evaluate(winner,test,name,'test',chosen['fit_seconds'],t)
    rows.append(final)
    for row in rows:
        row['selected'] = int(row['model']==name)
    pd.DataFrame({'Class':val.Class,'score':validation}).to_csv(P/'validation.csv',index=False)
    test[['Class']].assign(score=s,risk=risk(s,t),run_id=name).to_csv(P/'held_out.csv')
    joblib.dump(winner,M/'pipeline.joblib')
    joblib.dump(winner[:2],M/'preprocess.joblib')
    est = winner.steps[-1][1]
    importance = getattr(est,'feature_importances_',None)
    if hasattr(est,'coef_'):
        importance = np.abs(est.coef_[0])
    features = engineer(train[X]).columns.tolist()
    info = dict(model=name,threshold=t,schema=X,features=features,splits=summary,
                source=RAW.with_suffix('.source').read_text() if RAW.with_suffix('.source').exists() else 'Local CSV',
                importance={} if importance is None else dict(zip(features,importance.tolist())))
    for file,obj in [('metrics',rows),('curves',curves),('confusion',[[final['tn'],final['fp']],[final['fn'],final['tp']]])]:
        (M/f'{file}.json').write_text(json.dumps(obj,indent=2))
    df.corr().to_csv(R/'correlation.csv')
    df.groupby('Class')[['Time','Amount']].describe().to_csv(R/'statistics.csv')
    engineer(train[X]).describe().T.to_csv(R/'features.csv')
    (R/'environment.txt').write_text(platform.python_version()+'\n'+subprocess.check_output(
        [sys.executable,'-m','pip','freeze'],text=True))
    rebuild()
    (M/'current.json').write_text(json.dumps(info,indent=2))
    print(final)


if __name__=='__main__':
    main()
