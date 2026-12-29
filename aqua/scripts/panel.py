from core import *
import pandas as pd
import numpy as np
def weekly(set_name='development',context=False):
    base=private(2)
    x=readpanel(base/(set_name+'_inputs.csv'))
    y=readpanel(base/(set_name+'_labels.csv'))
    for k in ['target_date','target_sample_date','target_available_at','change_date']:
        y[k]=pd.to_datetime(y[k])
    z=x.merge(y,on=KEY,validate='1:1')
    check(len(z)==len(x)==len(y),'주간 표 결합')
    if context: z=z.merge(readpanel(base/(set_name+'_context.csv')),on=KEY,validate='1:1')
    z['eligible']=z.cells_last.notna() & z.target_band.notna()
    z['entry']=z.target_band.eq(2)&z.last_actual.lt(2)
    z['above']=z.target_band.eq(2)
    z['warn']=z.up.eq(1)
    z['correct7']=z.lead_days.eq(7)
    z['freshpair']=z.eligible & z.fresh
    return z.sort_values(KEY).reset_index(drop=True)

