import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import joblib
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from src.core import ROOT,DB,X,query,script,counts,risk,read_batch,pd,np

from src.workspace import shell

M = ROOT/'models'
R = ROOT/'reports'
pages = ['Overview','Transaction Explorer','Fraud Analytics','Predict Transaction','Model Performance','Methodology']
page = shell(pages)
if not (M/'current.json').exists() or not DB.exists():
    st.info('No completed training run. Run setup.ps1 from the project folder.')
    st.stop()
version = (DB.stat().st_mtime_ns,(M/'current.json').stat().st_mtime_ns)
info = json.loads((M/'current.json').read_text())
model,t = info['model'],info['threshold']
st.title(page)
st.caption(f'{model}  /  Review threshold {t:.4f}  /  Historical card data')
colors = ['#3B82F6','#EF4444','#10B981','#F59E0B','#A78BFA','#38BDF8','#FB7185','#F8FAFC']
levels = dict(High=colors[1],Medium=colors[3],Low=colors[2])


@st.cache_data(max_entries=80,show_spinner='Reading local records…')
def read(sql,args,stamp):
    return query(sql,args)


def q(sql,*args):
    return read(sql,args,version)


@st.cache_resource
def load(stamp):
    return joblib.load(M/'pipeline.joblib')


def chart(title,fig,height=300):
    with st.container(border=True):
        st.subheader(title)
        fig.update_layout(height=height,margin=dict(l=10,r=10,t=12,b=10),
                          paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='rgba(0,0,0,0)',
                          colorway=colors,font_color='#F8FAFC',legend=dict(orientation='h',y=-.26))
        fig.update_yaxes(gridcolor='#263349')
        st.plotly_chart(fig,width="stretch",theme=None,config={'displaylogo':False})


def cards(items):
    for col,(key,val) in zip(st.columns(len(items)),items):
        col.metric(key,val)


def table(frame):
    st.dataframe(frame,hide_index=True,width='stretch')


def display_rows(data):
    df = data.copy()
    df['Class'] = df.Class.map({0:'Legitimate',1:'Fraud'})
    df['Time'] = df.Time.map(lambda n:f'{int(n)//3600:02d}:{int(n)%3600//60:02d}:{int(n)%60:02d}')
    df['score'] = pd.to_numeric(df.score).round(5)
    if 'risk' in df:
        df['risk'] = df.risk.fillna('Unscored')
    return df.rename(columns={'id':'Transaction ID','Class':'Actual label','Time':'Elapsed (h:m:s)','score':'Model score','risk':'Risk'})


def high():
    st.subheader('Recent alerts in the test period')
    data = q(script('high'),model)
    if data.empty:
        st.info('No records reached the cutoff.')
    else:
        table(display_rows(data))


def inspect(i):
    df = q('SELECT * FROM transactions WHERE id=?',i)
    if df.empty:
        st.info('Unknown transaction ID.')
        return
    st.caption(f"Source row {i:,}   /   Confirmed label {df.Class.iloc[0]}   /   Elapsed {df.Time.iloc[0]:,.0f} s")
    with st.expander('View all 30 model inputs'):
        st.dataframe(df[X],hide_index=True,width='stretch')
    return df[X]


def predict(df):
    scores = load(version).predict_proba(df)[:,1]
    return df.assign(score=scores,risk=risk(scores,t),flagged=scores>=t)


if page in pages[:3]:
    st.caption('Scores and alerts cover the test period only. Amounts use the original dataset units.')
    seg = q(script('risk'),model)
    hourly = q(script('distribution'))
if page==pages[0]:
    a = q(script('fraud_rate')).iloc[0]
    b = seg[seg.risk=='High']
    cards([('All transactions',f'{a.total:,.0f}'),('Confirmed fraud',f'{a.fraud:,.0f}'),('Actual fraud rate',f'{a.rate:.3%}')])
    cards([('Total value',f'{a.value:,.2f}'),('Test alerts',f'{b.volume.sum():,}'),('Flagged value',f'{b.amount.sum():,.2f}')])
    chart('Volume by elapsed hour · full history',px.area(hourly,x='hour',y='volume'),215)
    left,right = st.columns(2)
    with left:
        chart('Confirmed fraud by hour',px.bar(hourly,x='hour',y='fraud',color_discrete_sequence=[colors[1]]),220)
    with right:
        chart('Test risk distribution',px.pie(seg,names='risk',values='volume',color='risk',color_discrete_map=levels,hole=.68),220)
    high()
elif page==pages[1]:
    bounds = q('SELECT max(Time) AS seconds,max(Amount) AS amount FROM transactions').iloc[0]
    a,b,c = st.columns(3)
    sid = a.text_input('Transaction ID',placeholder='All source rows')
    level = b.selectbox('Risk',['All',*levels,'Unscored'])
    label = c.selectbox('Confirmed label',['All','Fraud','Legitimate'])
    a,b = st.columns(2)
    lo,hi = a.slider('Amount',0.,float(bounds.amount),(0.,float(bounds.amount)),step=.01)
    start,end = b.slider('Elapsed seconds',0,int(bounds.seconds),(0,int(bounds.seconds)))
    sql = """ FROM transactions t LEFT JOIN predictions p ON p.id=t.id AND p.run_id=?
        WHERE Amount BETWEEN ? AND ? AND Time BETWEEN ? AND ?"""
    args = [model,lo,hi,start,end]
    if sid:
        if not sid.isdecimal() or len(sid)>9:
            st.warning('Enter a numeric source row ID.')
            st.stop()
        sql+=' AND t.id=?'
        args.append(int(sid))
    if label!='All':
        sql+=' AND Class=?'
        args.append(int(label=='Fraud'))
    if level=='Unscored':
        sql+=' AND score IS NULL'
    elif level!='All':
        sql+=' AND risk=?'
        args.append(level)
    n = int(q('SELECT count(*)'+sql,*args).iat[0,0])
    if not n:
        st.info('No matches. Widen the filters.')
        st.stop()
    a,b,c = st.columns(3)
    order = a.selectbox('Sort by',['Time','Amount','score','t.id'])
    direction = b.selectbox('Order',['DESC','ASC'])
    last = (n+49)//50
    num = c.number_input(f'Page of {last:,}',1,last,1)
    sql = 'SELECT t.id,Time,Amount,Class,score,risk'+sql+f' ORDER BY {order} {direction},t.id'
    data = q(sql+' LIMIT 50 OFFSET ?',*args,(num-1)*50)
    st.caption(f'{n:,} matches · 50 per page · scores available for test rows only')
    table(display_rows(data))
    if st.checkbox('Prepare all filtered matches'):
        st.download_button('Download filtered CSV',query(sql,args).to_csv(index=False),'matches.csv','text/csv')
    inspect(int(st.selectbox('Inspect source row',data.id.tolist())))
elif page==pages[2]:
    table(q(script('amounts')))
    bins = q('SELECT Class,round(log10(1+Amount),1) AS magnitude,count(*) AS volume FROM transactions GROUP BY Class,magnitude')
    bins['group'] = bins.Class.map({0:'Legitimate',1:'Fraud'})
    bins['share'] = bins.volume/bins.groupby('group').volume.transform('sum')
    chart('Amount distribution · share within class',px.line(bins,x='magnitude',y='share',color='group',labels={'magnitude':'log10(1 + amount)'}))
    hourly['rate'] = hourly.fraud/hourly.volume
    peak = hourly.loc[hourly.fraud.idxmax()]
    st.write(f"The busiest fraud hour began at elapsed hour {int(peak.hour)} with {int(peak.fraud)} confirmed cases among {int(peak.volume):,} transactions.")
    chart('Observed fraud rate by elapsed hour',px.bar(hourly,x='hour',y='rate',hover_data=['fraud','volume']).update_yaxes(tickformat='.2%'))
    st.subheader('Test segmentation')
    table(seg)
    high()
    corr = pd.read_csv(R/'correlation.csv',index_col=0)
    chart('Pearson correlation · full history',px.imshow(corr,zmin=-1,zmax=1,color_continuous_scale=['#EF4444','#151F32','#3B82F6']),600)
elif page==pages[3]:
    st.write(f'High risk begins at {t:.8g}. Medium begins at {t/2:.8g}. Lower scores are low risk. Scores rank suspicion and are uncalibrated.')
    st.caption('Replay any source row. Earlier rows may have been used in training or validation. Only held-out results measure final performance.')
    row = inspect(st.number_input('Transaction ID',1,int(q('SELECT count(*) FROM transactions').iat[0,0]),int(q('SELECT min(id) FROM predictions').iat[0,0])))
    if st.button('Score transaction',type='primary'):
        result = predict(row).iloc[0]
        cards([('Score',f'{result.score:.8g}'),('Risk',result.risk),('Review flag','Yes' if result.flagged else 'No')])
    st.divider()
    st.subheader('Batch scoring')
    st.caption('Provide all 30 numeric fields, without Class or ID. Each output row follows the input order.')
    st.download_button('Download sample CSV',row.to_csv(index=False),'sample.csv','text/csv')
    upload = st.file_uploader('Upload transactions',type=['csv'])
    if upload:
        try:
            batch = read_batch(upload)
            out = predict(batch)
            table(out[['score','risk','flagged']].head(50))
            st.download_button('Download predictions',out.to_csv(index=False),'predictions.csv','text/csv')
        except (ValueError,OverflowError) as exc:
            st.error(str(exc))
elif page==pages[4]:
    metrics = q(script('comparison'))
    final = metrics[metrics.split=='test'].iloc[0]
    st.write(f'{model} led on validation F1. Ties favor fewer false positives, then higher average precision. The fixed cutoff is {t:.8g}.')
    st.subheader('Test results')
    cards([(label,f'{final[k]:.2%}') for label,k in zip(['Precision','Recall','F1 score','ROC AUC','Average precision'],['precision','recall','f1','roc_auc','ap'])])
    table(metrics.round(4).rename(columns={'model':'Candidate','split':'Partition','ap':'Average precision','roc_auc':'ROC AUC','fit_seconds':'Training (s)','predict_seconds':'Scoring (s)'}))
    st.caption('AP = average precision. Times measure fitting and scoring the indicated partition in seconds.')
    curves = json.loads((M/'curves.json').read_text())
    for col,k,x,y in zip(st.columns(2),['ROC','PR'],['False positive rate','Recall'],['True positive rate','Precision']):
        with col:
            fig = go.Figure()
            for name,lines in curves.items():
                fig.add_scatter(x=lines[k][0],y=lines[k][1],name=name,mode='lines',visible=True if name in [model,'Held out'] else 'legendonly')
            chart(k+' · validation vs held out',fig.update_layout(xaxis_title=x,yaxis_title=y),420)
    st.subheader('Test a different threshold')
    st.caption('Changing this cutoff only updates the validation results below.')
    threshold = st.number_input('Trial cutoff',0.,1.,float(t),step=.001,format='%.9f')
    val = pd.read_csv(ROOT/'data/processed/validation.csv',float_precision='round_trip')
    trial = counts(val.Class,val.score,threshold)
    cards([(k,f'{trial[k]:.4f}') for k in ['precision','recall','f1']])
    for col,title,d in zip(st.columns(2),['Validation · trial','Test · frozen'],[trial,final]):
        with col:
            chart(title,px.imshow([[int(d['tn']),int(d['fp'])],[int(d['fn']),int(d['tp'])]],x=['Clear','Flag'],y=['Legitimate','Fraud'],text_auto=True,color_continuous_scale='Blues',labels={'x':'Prediction','y':'Actual'}))
    if info['importance']:
        imp = pd.Series(info['importance']).nlargest(12).sort_values()
        chart('Top features · absolute scaled coefficient or forest impurity decrease',px.bar(x=imp.values,y=imp.index,orientation='h'),400)
    else:
        st.caption('The selected histogram booster has no built-in feature importance.')
else:
    st.markdown((ROOT/'METHOD.md').read_text(encoding='utf8'))
    st.write('Cached source',info['source'])
    st.dataframe(pd.DataFrame(info['splits']).T,width='stretch')
