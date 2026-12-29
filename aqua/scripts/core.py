"""Shared paths and verifiable stage outputs. Source artifacts are read only."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import hashlib,json,os
ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/'.local'
DEFAULT=ROOT.parent.parent/'지속가능_프로젝트'/'02_data_analysis'
SRC=Path(os.environ.get("AQUA_SOURCE", DEFAULT if DEFAULT.is_dir() else ROOT.parent/'02_data_analysis')).resolve()
DATA=SRC/'data'
PRO=DATA/'processed'
META=DATA/'metadata'
AN=DATA/'external'/'annual'
KEY=['site_id','issue_at']
DIRS=[next(ROOT.glob(f'{i:02d}_*')) for i in range(10)]
RULES=DIRS[0]/'protocol.json'
CFG=json.loads(RULES.read_text())
SITES=CFG['sites']
SEED=CFG['seed']
def now():
    return datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds')
def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
def write(path,txt):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(txt.rstrip()+'\n',encoding='utf-8')
def dump(path,obj):
    write(path,json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False,default=str))
def load(path):
    return json.loads(path.read_text())
def check(cond,msg):
    if not cond: raise ValueError(msg)
def table(df,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    df.to_csv(path,encoding='utf-8-sig',index=False,float_format='%.10g')
def md(df):
    def row(vals):
        return '| '+' | '.join(str(x).replace('|','/').replace('\n',' ') for x in vals)+' |'
    return '\n'.join([row(df.columns),row(['---']*len(df.columns)),*[row(x) for x in df.itertuples(index=False,name=None)]])
def private(i):
    d=DIRS[i]/'private'
    d.mkdir(exist_ok=True)
    return d
def readpanel(path):
    import pandas as pd
    return pd.read_csv(path,parse_dates=['issue_at'])
def style():
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt,font_manager
    fonts={x.name for x in font_manager.fontManager.ttflist}
    family=next((s for s in ['Noto Sans CJK KR','NanumGothic','Malgun Gothic','AppleGothic','Noto Sans CJK JP'] if s in fonts),'sans-serif')
    plt.rcParams.update({'font.family':family,'axes.unicode_minus':False,'axes.spines.top':False,
       'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,'axes.axisbelow':True,
       'axes.grid':True,'axes.grid.axis':'y','grid.color':'#e7edf6','axes.labelcolor':'#41546e','text.color':'#172b46',
       'xtick.color':'#475975','ytick.color':'#475975','font.size':11,'axes.titleweight':'bold','axes.titlepad':15,
       'legend.frameon':False,'figure.dpi':120,'savefig.dpi':165})
    return plt
def figure(plt,fig,path,note):
    fig.text(.02,.02,note,fontsize=9,color='#506481')
    fig.tight_layout(rect=(0,.07,1,1))
    fig.savefig(path,facecolor='white')
    plt.close(fig)
def verify(i):
    g=load(DIRS[i]/'gate.json')
    check(g['status']=='PASS' and g['protocol']==sha(RULES),'단계 또는 계획 불일치 '+str(i))
    for key,val in g['artifacts'].items():
        check(sha(DIRS[i]/key)==val,'기록 이후 파일 변경 '+key)
    return g

