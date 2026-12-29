"""Small CPU recurrent comparators. Run under a compatible cu130 torch environment."""
import os
os.environ['CUDA_VISIBLE_DEVICES']=''
import sys,json,hashlib
from pathlib import Path
import torch
from torch import nn
import numpy as np
torch.set_num_threads(1)
torch.set_num_interop_threads(1)
torch.use_deterministic_algorithms(True)
torch.backends.mkldnn.enabled=False
class Net(nn.Module):
    def __init__(self,kind,n_in,n_out):
        super().__init__()
        self.layer=getattr(nn,kind)(n_in,16,batch_first=True)
        self.fc=nn.Linear(16,n_out)
    def forward(self,x):
        return self.fc(self.layer(x)[0][:,-1,:])
def one(d,name):
    job=np.load(d/(name+'.npz'),allow_pickle=False)
    tr,va,y=job['x'],job['v'],job['y']
    task=str(job['task'])
    reg=task in ('count','chla')
    nout=1 if reg else (2 if task=='up' else 3)
    obs=tr.reshape(-1,tr.shape[-1])
    mu=np.nan_to_num(np.nanmean(obs,axis=0))
    scale=np.nanstd(obs,axis=0)
    scale[~np.isfinite(scale)|(scale<1e-6)]=1
    def norm(a):
        return torch.tensor(np.concatenate([np.nan_to_num((a-mu)/scale,nan=0.).clip(-5,5),np.isnan(a)],axis=-1),dtype=torch.float32)
    X=norm(tr); V=norm(va)
    if reg:
        target=torch.tensor((y-y.mean())/max(y.std(),1e-8),dtype=torch.float32)
        loss=nn.SmoothL1Loss(beta=.5)
    else:
        target=torch.tensor(y,dtype=torch.long)
        counts=torch.bincount(target,minlength=nout).float().clamp(min=1)
        exponent=1 if task=='up' else .5
        loss=nn.CrossEntropyLoss(weight=(counts.sum()/counts)**exponent)
    for kind in ('LSTM','GRU'):
        if str(job['kind']) not in (kind,'both'):continue
        preds=[]
        for seed in (1729,6599,3041):
            torch.manual_seed(seed)
            m=Net(kind,X.shape[-1],nout)
            optim=torch.optim.AdamW(m.parameters(),lr=.012,weight_decay=.02)
            for _ in range(48):
                m.train()
                optim.zero_grad(set_to_none=True)
                o=m(X)
                l=loss(o[:,0] if reg else o,target)
                l.backward()
                nn.utils.clip_grad_norm_(m.parameters(),2)
                optim.step()
            m.eval()
            with torch.no_grad():
                a=m(V)
                pred=(a[:,0]*y.std()+y.mean()).clamp_min(0) if reg else a.softmax(1)
                preds.append(pred.numpy())
            if int(job['save']):
                torch.save({'state_dict':m.state_dict(),'mu':torch.tensor(mu),'sigma':torch.tensor(scale),
                            'ymean':float(y.mean()),'ystd':float(y.std()),'nout':nout,'nin':X.shape[-1]},
                           d/f'{name}_{kind}_{seed}.pt')
        np.save(d/f'{name}_{kind}.npy',np.mean(preds,axis=0))
if __name__=='__main__':
    dr=Path(sys.argv[1])
    print('Torch',torch.__version__,'device',torch.zeros(1).device,'threads',torch.get_num_threads(),flush=True)
    for n in sys.argv[2:]:
        one(dr,n)
        print('  recurrent complete',n,flush=True)
