from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from pathlib import Path
import json

root=Path(__file__).resolve().parents[1]
reports=root/'reports'
reports.mkdir(exist_ok=True)
m=root/'models'
ready=(m/'current.json').exists()
c=Canvas(str(reports/'FraudLens.pdf'),pagesize=A4)
c.setTitle('FraudLens | Financial fraud detection')
W,H=A4


def line(x,y,text,size=11,color='#243553',bold=False):
    c.setFillColor(color)
    c.setFont('Helvetica-Bold' if bold else 'Helvetica',size)
    c.drawString(x,y,str(text))


def page(n,title):
    c.setFillColor('#0B1120')
    c.rect(0,H-128,W,128,fill=1,stroke=0)
    line(42,H-46,'FRAUDLENS    /    APPLIED MACHINE LEARNING',10,'#81B3FF',True)
    line(42,H-91,title,25,'#FFFFFF',True)
    line(42,32,'ULB  /  WORLDLINE     +     HISTORICAL CARD TRANSACTIONS',9,'#506580')
    line(W-63,32,f'{n:02}',10,'#2563EB',True)


def section(y,title,body):
    line(42,y,title,14,'#175CBF',True)
    y-=21
    for s in simpleSplit(body,'Helvetica',11,505):
        line(42,y,s)
        y-=16
    return y-20


page(1,'Financial fraud detection')
y=section(680,'The review decision','Which transactions should an analyst inspect first? FraudLens compares three families of classifiers. It measures both missed fraud and the review burden created by legitimate payments that trigger alerts.')
y=section(y,'Evidence status','Training completed. See the next page for measured results.' if ready else 'Implementation report only. The dataset and fitted models are unavailable in this build. No experimental results or performance claims are included.')
y=section(y,'Historical source','OpenML dataset 1597 covers two days in September 2013. Expected counts are 284,807 transactions and 492 fraud labels. Inputs are elapsed seconds, transaction amount and 28 anonymised PCA components. Class supplies the outcome.')
y=section(y,'Preparation and modelling','The loader checks field names, finite values, amounts, times and label counts. Repeated records and outliers remain because their origin is uncertain. Log amount, elapsed hours and a daily sine and cosine pair join the components. Scaling is fitted on training data only.')
y=section(y,'Evaluation protocol','Chronological blocks target 60% training, 20% validation and 20% testing. Weighted logistic regression, random forest and histogram boosting compete with training-only undersampling. Validation F1 determines the cutoff and winner. Fewer false alerts break ties before average precision.')
y=section(y,'Interpretation','The SQL dashboard distinguishes confirmed labels from held-out flags. Scores are uncalibrated. The medium band begins at half the cutoff. A short historical sample cannot establish performance on current payments or support automated blocking.')
section(y,'Attribution','Machine Learning Group, Universite Libre de Bruxelles and Worldline. OpenML 1597. See METHOD.md for source links, database and contents licensing.')
c.showPage()
if ready:
    from src.core import dataset
    d=dataset()
    info=json.loads((m/'current.json').read_text())
    rows=json.loads((m/'metrics.json').read_text())
    f=rows[-1]
    page(2,'Measured results')
    y=section(681,'Data review',f"{len(d):,} rows, {int(d.Class.sum())} confirmed cases ({d.Class.mean():.3%}), {int(d.duplicated().sum()):,} repeated rows and {int(d.isna().sum().sum())} missing cells. Median amounts were {d[d.Class==1].Amount.median():.2f} for fraud and {d[d.Class==0].Amount.median():.2f} for legitimate payments.")
    for k,v in info['splits'].items():
        line(42,y,f"{k.title()}     {v['rows']:,} records     /     {v['fraud']} frauds")
        y-=18
    y-=24
    for row in [None]+rows:
        labels=['Candidate','Precision','Recall','F1','ROC-AUC','AP'] if not row else [row['model'] if row['split']=='validation' else 'TEST / frozen winner']+[f'{row[k]:.4f}' for k in ['precision','recall','f1','roc_auc','ap']]
        for x,s in zip([42,220,290,350,408,490],labels):
            line(x,y,s,10,bold=not row or row['split']=='test')
        y-=23
    y=section(y-14,'Selection',f"{f['model']} won the validation comparison at cutoff {f['threshold']:.8g}. Training took {f['fit_seconds']:.2f} seconds. Test scoring took {f['predict_seconds']:.3f} seconds.")
    section(y,'Review workload',f"Of {f['tp']+f['fp']} alerts, {f['tp']} were correct and {f['fp']} were false alarms. The model missed {f['fn']} frauds and correctly cleared {f['tn']} legitimate payments.")
    c.showPage()
c.save()
