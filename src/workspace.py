from urllib.parse import quote
import plotly.graph_objects as go
import streamlit as st
from src.core import ROOT,pd
from src.india import annual,screen,inr,SOURCE

ICONS=[
'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
'M3 5h18v14H3z M3 10h18 M7 15h3',
'M4 19V5h16v14z M8 9h8 M8 13h6',
'M3 21V3 M3 21h18 M7 16l5-6 3 3 6-8',
'M12 2l8 4v6q0 6-8 10-8-4-8-10V6z M8 12l3 3 5-6',
'M3 4h8v16H3z M13 4h8v16h-8z'
]


def shell(pages):
    st.set_page_config(page_title='FraudLens',layout='wide')
    css=(ROOT/'assets/ui.css').read_text(encoding='utf8')
    markup = '<svg width="34" height="34" viewBox="0 0 36 36"><path fill="#5597ff" d="M2 2h32L23 13H13v20H2Z"/><path fill="#a4cbff" d="M17 17h13L17 30Z"/></svg>'
    st.sidebar.html(f'<div class="brand">{markup}<span>Fraud<b>Lens</b></span></div>')
    area=st.sidebar.selectbox('Workspace',['India · UPI','Research · Card model'])
    india=area.startswith('India')
    opts=['UPI overview','Payment review','Data notes'] if india else pages
    for i,path in enumerate(ICONS[:len(opts)],1):
        svg=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="{path}"/></svg>'
        css+=f'''[data-testid="stSidebar"] label[data-baseweb="radio"]:nth-of-type({i}) p::before{{content:"";width:17px;height:17px;display:block;background:currentColor;mask:url("data:image/svg+xml,{quote(svg)}") center/contain no-repeat}}'''
    st.html('<style>'+css+'</style>')
    st.sidebar.html('<div class="eyebrow" style="margin:14px 0 0 6px">Navigation</div>')
    page=st.sidebar.radio('Navigation',opts,label_visibility='collapsed',key='upi_nav' if india else 'card_nav')
    if india:
        st.sidebar.html('<div class="side-note"><strong>India · UPI</strong>RBI figures as of 14 Dec 2026<br>Amounts in Indian rupees</div>')
        if page==opts[0]:
            overview()
        elif page==opts[1]:
            review()
        else:
            notes()
        st.stop()
    st.sidebar.html('<div class="side-note"><strong>Card research</strong>ULB historical benchmark<br>Original amount units</div>')
    st.html('<div class="eyebrow">Research &nbsp; / &nbsp; Card benchmark</div>')
    return page


def overview():
    data=annual()
    years=data[data.months==12].reset_index(drop=True)
    partial=data.iloc[-1]
    left,right=st.columns([2,1],vertical_alignment='center')
    with left:
        st.title('UPI fraud overview')
        st.html('<div class="hint">India · Reported cases by financial year</div>')
    with right:
        year=st.selectbox('Financial year',years.year[::-1].tolist(),format_func=lambda y:y,label_visibility='collapsed')
    i=years.index[years.year==year][0]
    row=years.iloc[i]
    fields=[('cases_lakh','Reported cases','lakh'),('amount_crore','Amount involved','crore'),('mean_inr','Average per case','')]
    html=''
    for key,title,unit in fields:
        value=f'{row[key]:.2f}' if key=='cases_lakh' else inr(row[key])
        change='First full year in series'
        if i:
            diff=row[key]/years.iloc[i-1][key]-1
            change=f'<b>{diff:+.1%}</b> vs FY {years.iloc[i-1].year}'
        html+=f'<div class="kpi"><div class="label">{title}</div><div class="amount">{value} <small>{unit}</small></div><div class="change">{change}</div></div>'
    st.html('<div class="kpis">'+html+'</div>')
    with st.container(border=True):
        l,r=st.columns([1,2],vertical_alignment='center')
        l.subheader('Annual trend')
        metric=r.radio('Show',['Cases','Amount','Average'],horizontal=True,label_visibility='collapsed')
        key,title,unit=fields[['Cases','Amount','Average'].index(metric)]
        values=years[key]
        labels=[(f'{v:.2f}' if key=='cases_lakh' else inr(v)) + (' '+unit if unit else '') for v in values]
        fig=go.Figure(go.Bar(x=['FY '+y for y in years.year],y=values,
            marker=dict(color=['#589bff' if y==year else '#324e77' for y in years.year],cornerradius=5),
            width=.45,text=labels,textposition='outside',cliponaxis=False,textfont=dict(size=13,color='#dce8fa'),
            hovertemplate='%{x}<br>'+title+' · %{text}<extra></extra>'))
        fig.update_layout(height=238,margin=dict(t=18,r=14,l=48,b=35),paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',font=dict(family='Segoe UI, Arial',color='#a3b7d2'),
            yaxis=dict(range=[0,max(values)*1.25],gridcolor='#25354a',zeroline=False,nticks=5,
                       tickprefix='₹' if key!='cases_lakh' else '',tickformat=',.0f'),
            xaxis=dict(showgrid=False,fixedrange=True))
        st.plotly_chart(fig,width='stretch',theme=None,config={'displayModeBar':False,'scrollZoom':False})
    st.html(f'<div class="callout"><strong>April–November 2026</strong> &nbsp; {partial.cases_lakh:.2f} lakh cases involving {inr(partial.amount_crore)} crore. This covers eight months of FY {partial.year} and is excluded from full-year comparisons.</div>')
    a,b=st.columns([2,1],vertical_alignment='center')
    a.subheader('Financial year breakdown')
    b.download_button('Export CSV',data.to_csv(index=False),'upi_india.csv','text/csv',icon=':material/download:',width='stretch')
    rows=''
    for r in years.iloc[::-1].itertuples():
        selected='picked' if r.year==year else ''
        rows+=f'<tr class="{selected}"><td>FY {r.year}</td><td>{r.cases_lakh:.2f} lakh</td><td>{inr(r.amount_crore)} crore</td><td>{inr(r.mean_inr)}</td></tr>'
    st.html('<div class="register"><table><thead><tr><th>Period</th><th>Cases</th><th>Amount involved</th><th>Approx. per case</th></tr></thead><tbody>'+rows+'</tbody></table></div>')
    st.caption(f'[Ministry of Finance · Lok Sabha question 85, Annexure I]({SOURCE})  ·  Reported figures may be revised.')


def review():
    st.title('Payment review')
    st.caption('Check UPI payments against your own review limit. This tool uses two rules and makes no fraud prediction.')
    with st.container(border=True):
        a,b=st.columns([1,1.6],vertical_alignment='center')
        limit=a.number_input('Review limit (₹)',min_value=.01,value=None,placeholder='Limit',format='%.2f')
        b.markdown('Flag payments that reach your limit or combine a **new payee** with an **unfamiliar device**.')
    one,batch=st.tabs(['Single payment','CSV review'])
    with one:
        amount=st.number_input('Payment amount (₹)',min_value=.01,value=None,format='%.2f',placeholder='Enter an amount')
        new=st.checkbox('First payment to this payee')
        device=st.checkbox('Unfamiliar device')
        if amount and limit:
            result=screen(pd.DataFrame(dict(amount_inr=[amount],new_payee=[int(new)],unusual_device=[int(device)])),limit).iloc[0]
            st.html(f'<div class="callout"><strong>{"Review requested" if result.review else "No review triggered"}</strong> &nbsp; {inr(amount)} · {result.reason}</div>')
        else:
            st.caption('Set the limit and payment amount to see the result.')
    with batch:
        st.caption('Use amounts in rupees and 1 for yes or 0 for no. Leave out names, account numbers and UPI IDs.')
        st.download_button('Download blank template','amount_inr,new_payee,unusual_device\n','upi_template.csv','text/csv')
        upload=st.file_uploader('UPI payments',type='csv')
        if upload and limit:
            try:
                import io,warnings
                with warnings.catch_warnings():
                    warnings.simplefilter('error',pd.errors.ParserWarning)
                    result=screen(pd.read_csv(io.BytesIO(upload.getvalue()),index_col=False),limit)
                st.write(f'{result.review.sum():,} of {len(result):,} payments require review.')
                st.dataframe(result,hide_index=True,width='stretch')
                st.download_button('Export review',result.to_csv(index=False),'upi_review.csv','text/csv')
            except (ValueError,pd.errors.ParserWarning,OverflowError):
                st.error('Check the template headers, positive amounts and 0/1 indicators. Remove empty or extra fields.')
        elif upload:
            st.info('Enter your review limit above.')
    st.caption('A payment can still be fraudulent if neither rule applies. Uploaded rows stay separate from training and the national totals.')


def notes():
    st.title('Data notes')
    st.subheader('India · UPI')
    st.markdown(f'The [Ministry of Finance response to Lok Sabha question 85]({SOURCE}) on 21 December 2026 provides the RBI figures used here. These cover reports by regulated entities as of 14 December 2026 and may change after investigation.')
    st.subheader('Reading the figures')
    st.write('Each complete year runs from April to March. The most recent period ends in November 2026. The amount involved can differ from the final loss. One crore equals 100 lakh. Dividing the reported amount in rupees by the estimated number of cases gives an approximate average because both totals are rounded.')
    st.subheader('What the test covers')
    st.write('The payment review accepts INR amounts and two user-provided signals. It flags payments for inspection using your rules. National totals contain no individual transactions or labels for model training. The card classifier and its results are available separately under Research.')

