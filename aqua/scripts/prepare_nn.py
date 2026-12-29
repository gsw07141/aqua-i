"""CPU comparator jobs. Refuse stale recurrent predictions after any input change."""
from learn import *
def prepare(w):
    for i in range(6): verify(i)
    d=CACHE/'dev_nn'
    d.mkdir(exist_ok=True)
    signature={p.name:sha(p) for p in [ROOT/'scripts'/f for f in ['neural.py','features.py','learn.py','prepare_nn.py','panel.py']]+[DIRS[5]/'gate.json',DIRS[2]/'gate.json']}
    plans=[(task,y,'both') for task in LABELS for y in CFG['dev_years']]
    stamp=d/'snapshot.json'
    if stamp.exists():
        r=load(stamp)
        if signature==r['code'] and len(r['cache'])==len(plans)*2 and all((d/p).is_file() and sha(d/p)==v for p,v in r['cache'].items()):
            print('Verified recurrent checkpoint',len(r['cache']))
            return d
    rnn_batch(w,plans,d)
    dump(stamp,{'code':signature,'cache':{p.name:sha(p) for p in d.glob('*.npy')}})
    return d
if __name__=='__main__':prepare(ready())
