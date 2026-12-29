"""Common estimators, calendar folds and score formatting for development and frozen replay."""
from features import *
import sys,subprocess,joblib,warnings
from sklearn.ensemble import RandomForestClassifier,RandomForestRegressor,ExtraTreesClassifier,ExtraTreesRegressor
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.utils.class_weight import compute_sample_weight
import xgboost as xgb
import lightgbm as lgb
REG=('count','chla')
NN=('LSTM','GRU')
def configurations(task):
    opts=[('hold','none',0)]
    for pack in ['season','recent','history','water','full']:
        opts.append(('linear',pack,0))
        if task not in REG: opts.append(('linear',pack,1))
    for pack in ['recent','water','full','history']:
        for alg in ['rf','extra','xgb','lgb']:
            if pack=='history' and alg not in ('xgb','lgb'):continue
            for power in ([0] if task in REG else [0,1]):
                opts.append((alg,pack,power))
    for alg in NN: opts.append((alg,'full',-1))
    return [{'name':a if a in (*NN,'hold') else f"{a}_{p}"+('_bal' if e else ''),'algorithm':a,'pack':p,'power':e} for a,p,e in opts]
def model_for(spec,task):
    alg=spec['algorithm']
    reg=task in REG
    if alg=='linear':
        base=Ridge(alpha=10) if reg else LogisticRegression(C=.35,max_iter=2000,class_weight='balanced' if spec['power'] else None)
        return make_pipeline(SimpleImputer(strategy='median',keep_empty_features=True),StandardScaler(),base)
    if alg in ('rf','extra'):
        types={'rf':(RandomForestClassifier,RandomForestRegressor),'extra':(ExtraTreesClassifier,ExtraTreesRegressor)}
        return types[alg][int(reg)](n_estimators=120,random_state=SEED,n_jobs=1,max_depth=6,min_samples_leaf=5,max_features=.75)
    params={'max_depth':3,'n_estimators':60,'learning_rate':.05,'random_state':SEED,'n_jobs':1}
    if alg=='xgb':
        return (xgb.XGBRegressor if reg else xgb.XGBClassifier)(**params,tree_method='hist',device='cpu',verbosity=0)
    if alg=='lgb':
        return (lgb.LGBMRegressor if reg else lgb.LGBMClassifier)(**params,num_leaves=8,min_child_samples=10,reg_lambda=1.,deterministic=True,force_col_wise=True,verbosity=-1)
    raise ValueError(alg)
def train(spec,task,x,y):
    model=model_for(spec,task)
    kwargs={}
    if spec['power']==1 and spec['algorithm']!='linear':
        kwargs['sample_weight']=compute_sample_weight('balanced',y)
    model.fit(x,y,**kwargs)
    if task not in REG:check(np.array_equal(model.classes_,np.arange(2 if task=='up' else 3)),'학습 범주가 부족함')
    return model
def forecast(model,task,x):
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore',message='X does not have valid feature names')
        if task in REG: return model.predict(x).clip(0)
        return model.predict_proba(x)
def persistence(w,task):
    if task=='count': return np.log1p(w.cells_last.to_numpy())
    if task=='chla': return w.chla_last.to_numpy()
    if task=='up':return np.tile([1.,0.],(len(w),1))
    col='state_asof' if task=='stage' else 'last_band'
    check(w[col].notna().all(),'기준선 누락')
    return np.eye(3)[w[col].astype(int)]
def outcomes(w,task,name,pred):
    obs=w[KEY+['year','state_asof','cells_age_days','quality','entry','lead_days','notice_days']].copy()
    obs['task']=task
    obs['model']=name
    obs['truth']=w[LABELS[task]]
    check(np.isfinite(pred).all(),'유한하지 않은 출력')
    if task in REG:
        obs['pred']=pred
    else:
        check(np.allclose(pred.sum(axis=1),1,atol=1e-5),'점수 합')
        if task=='up':
            pred=pred.copy()
            pred[w.state_asof.eq(2)]=[1,0]
        for c in range(pred.shape[1]):obs['p'+str(c)]=pred[:,c]
        obs['pred']=np.argmax(pred,axis=1)
    return obs
def rnn_batch(w,plans,d,final=False):
    d.mkdir(exist_ok=True,parents=True)
    jobs=[]
    for task,year,kind in plans:
        key=f'{task}_{year}'
        tr,te=masks(w,task,year)
        q=sequences(w,columns('full',task))
        if final:te=w.year.eq(year)
        np.savez(d/f'{key}.npz',x=q[tr],v=q[te],y=w.loc[tr,LABELS[task]].to_numpy(),task=task,kind=kind,save=int(final))
        jobs.append(key)
    if jobs:
        py=os.environ.get('AQUA_TORCH_PYTHON',sys.executable)
        subprocess.run([py,'-I','-B',str(ROOT/'scripts/neural.py'),str(d),*jobs],env={**os.environ,'CUDA_VISIBLE_DEVICES':''},check=True)
def fit_predict(w,task,year,spec,d,final=False):
    train_mask,te=masks(w,task,year)
    if final:te=w.year.eq(year)
    v=w.loc[te].copy()
    alg=spec['algorithm']
    if alg in NN:
        est=np.load(d/f'{task}_{year}_{alg}.npy')
    elif alg=='hold':est=persistence(v,task)
    else:
        cols=columns(spec['pack'],task)
        x=w[cols].to_numpy(dtype=float)
        y=w.loc[train_mask,LABELS[task]].to_numpy(dtype=float if task in REG else int)
        model=train(spec,task,x[train_mask],y)
        est=forecast(model,task,x[te])
        if final:
            joblib.dump({'task':task,'columns':cols,'model':model,'spec':spec,'cutoff':year},d/f'{task}_{spec["name"]}.joblib')
    return outcomes(v,task,spec['name'],est)

