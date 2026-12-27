import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT/'data/raw/creditcard.csv'
DB = ROOT/'database/fraudlens.db'
V = [f'V{i}' for i in range(1,29)]
X = ['Time', *V, 'Amount']
ALL = X + ['Class']
BACKUP = 'https://storage.googleapis.com/download.tensorflow.org/data/creditcard.csv'


def validate(frame, full=False):
    columns = ALL if full else X
    if set(frame) != set(columns) or len(frame.columns) != len(columns) or frame.empty:
        raise ValueError('Expected a nonempty table with exactly ' + ', '.join(columns))
    df = frame[columns].apply(pd.to_numeric, errors='raise').astype(float)
    if not np.isfinite(df.values).all() or (df[['Time','Amount']] < 0).any().any():
        raise ValueError('Use finite numbers and nonnegative Time and Amount.')
    if full:
        if len(df)!=284807 or not df.Class.isin([0,1]).all() or df.Class.sum()!=492:
            raise ValueError('Unexpected dataset size or labels')
        df['Class'] = df.Class.astype(int)
    return df


def read_batch(file):
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("error", pd.errors.ParserWarning)
        try:
            return validate(pd.read_csv(file,index_col=False))
        except pd.errors.ParserWarning as error:
            raise ValueError("Unexpected extra CSV fields") from error


def openml_frame(obj):
    # OpenML labels Time as a row identifier, so sklearn drops it.
    if 'Time' not in obj.data:
        import gzip
        path, = (ROOT/'.cache').rglob('creditcard.arff.gz')
        with gzip.open(path,'rt',encoding='utf8') as stream:
            fields = []
            for line in stream:
                if line.lower().startswith('@attribute '):
                    fields.append(line.split()[1])
                if line.strip().lower()=='@data':
                    break
            if fields != ALL:
                raise ValueError('Unexpected OpenML ARFF fields')
            frame = pd.read_csv(stream,header=None,names=fields,quotechar="'")
        if not np.array_equal(frame.Class,obj.target.astype(int)):
            raise ValueError('OpenML labels do not match')
        return frame
    return obj.data.assign(Class=obj.target.astype(str))


def dataset():
    RAW.parent.mkdir(exist_ok=True, parents=True)
    if not RAW.exists():
        tmp = RAW.with_suffix('.part')
        try:
            from sklearn.datasets import fetch_openml
            source = 'OpenML 1597'
            obj = fetch_openml(data_id=1597, as_frame=True, data_home=str(ROOT/'.cache'))
            frame = openml_frame(obj)
            validate(frame, True)
            frame.to_csv(tmp,index=False)
        except Exception as exc:
            print('OpenML unavailable',exc)
            from urllib.request import urlopen
            from shutil import copyfileobj
            source = BACKUP
            with urlopen(source,timeout=120) as response, tmp.open('wb') as f:
                copyfileobj(response,f)
            validate(pd.read_csv(tmp),True)
        tmp.replace(RAW)
        RAW.with_suffix('.source').write_text(source)
    df = validate(pd.read_csv(RAW),True)
    df.index = pd.RangeIndex(1,len(df)+1,name='id')
    return df.sort_values('Time',kind='stable')


def partitions(df):
    times = df.Time.to_numpy()
    a,b = times.searchsorted(times[[int(len(df)*p) for p in (.6,.8)]])
    return df.iloc[:a],df.iloc[a:b],df.iloc[b:]


def engineer(df):
    hour = df.Time/3600
    return df[V].assign(log_amount=np.log1p(df.Amount), elapsed_hours=hour,
                        sin24=np.sin(hour*np.pi/12),cos24=np.cos(hour*np.pi/12))


def risk(scores, threshold):
    scores = np.asarray(scores)
    return np.select([scores>=threshold,scores>=threshold/2],['High','Medium'],'Low')


def counts(y, scores, threshold):
    pos = np.asarray(y)==1
    flag = np.asarray(scores)>=threshold
    tn,fp,fn,tp = map(int,np.bincount(2*pos.astype(int)+flag,minlength=4))
    return dict(tn=tn,fp=fp,fn=fn,tp=tp,precision=tp/max(1,tp+fp),
                recall=tp/max(1,tp+fn),f1=2*tp/max(1,2*tp+fp+fn))


def connect(path=DB):
    db = sqlite3.connect(path)
    db.execute('PRAGMA foreign_keys=ON')
    return db


def query(sql,params=(),path=DB):
    db = connect(path)
    try:
        return pd.read_sql_query(sql,db,params=params)
    finally:
        db.close()


def script(name):
    return (ROOT/'database'/f'{name}.sql').read_text()


def ingest(db,df):
    db.executemany(script('ingest'),df[ALL].itertuples(name=None))
