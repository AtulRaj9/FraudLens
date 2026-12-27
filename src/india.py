"""RBI aggregates published in Lok Sabha question 85, 21 December 2026."""
import pandas as pd
import numpy as np
from src.core import ROOT

SOURCE = 'https://sansad.in/getFile/lsapps/loksabhaquestions/annex/189/AU85_UNXANq.pdf?source=lsapps#page=2'


def annual():
    data = pd.read_csv(ROOT/'assets/upi_india.csv')
    data['mean_inr'] = data.amount_crore * 100 / data.cases_lakh
    return data


def inr(value, digits=2):
    whole, _, decimals = f'{value:.{digits}f}'.partition('.')
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return '₹' + ','.join(groups+[tail]) + ('.'+decimals if decimals else '')


def screen(data, limit):
    if list(data.columns) != ['amount_inr','new_payee','unusual_device'] or data.empty:
        raise ValueError('Use the three columns in the template and include at least one payment.')
    data = data.apply(pd.to_numeric, errors='raise')
    if not np.isfinite(data.values).all() or (data.amount_inr<=0).any() or not np.isfinite(limit) or limit<=0:
        raise ValueError('Enter a positive amount and review limit for every payment.')
    if not data[['new_payee','unusual_device']].isin([0,1]).all().all():
        raise ValueError('Use 0 for no or 1 for yes in the last two columns.')
    over = data.amount_inr.ge(limit)
    pair = data.new_payee.eq(1) & data.unusual_device.eq(1)
    reason = np.select([over & pair,over,pair],
                       ['Amount limit and both signals','Amount at or above limit',
                        'New payee and unfamiliar device'],default='No rule matched')
    return data.assign(review=over | pair,reason=reason)
