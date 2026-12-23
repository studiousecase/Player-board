#!/usr/bin/env python3
"""Pick ledger: log the board's picks before games, grade them after.
  python3 tools/ledger.py log YYYY-MM-DD [nba|nfl]     add that day's picks (uses only games before that date)
  python3 tools/ledger.py grade              fill in results for logged picks once box scores are in data/
  python3 tools/ledger.py summary            print the running record
Reads/writes data/ledger.csv. Same rules as the Today and Long shots tabs."""
import csv,math,sys,os,re,unicodedata,collections
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','data')
CFG={'nba':{'pts':dict(label='Points',a=.056,ls=5,st=1),'reb':dict(label='Rebounds',a=.035,ls=2,st=1),'ast':dict(label='Assists',a=.08,ls=2,st=1),'tpm':dict(label='3-pointers made',a=.08,ls=1,st=1),'stl':dict(label='Steals',a=.15,ls=1,st=1),'blk':dict(label='Blocks',a=.12,ls=1,st=1)},
'nfl':{'rec_yds':dict(label='Receiving yards',tot=1,cv=.72,st=5),'rec':dict(label='Receptions',tot=1,a=.06,st=1),'rec_tgt':dict(label='Targets',tot=1,a=.05,st=1),'rush_yds':dict(label='Rushing yards',tot=1,cv=.65,st=5),'rush_att':dict(label='Rushing attempts',tot=1,a=.03,st=1),'pass_yds':dict(label='Passing yards',tot=1,cv=.3,st=10)}}
MM={'nba':{'pts':10,'reb':4,'ast':2,'tpm':1,'stl':1,'blk':1},'nfl':{'rec_yds':30,'rec':3,'rec_tgt':4,'rush_yds':40,'rush_att':10,'pass_yds':150}}
RANK={'Out':0,'Doubtful':1,'Questionable':2,'Probable':3,'Available':4}
FIELDS=['date','sport','kind','player','team','stat','mark','chance','status','result','actual']
def key(s):
    s=unicodedata.normalize('NFD',str(s or ''));s=''.join(c for c in s if not unicodedata.combining(c)).lower()
    s=re.sub(r"[.'’]",'',s);s=re.sub(r'[^a-z ]',' ',s);s=re.sub(r'\b(jr|sr|ii|iii|iv)\b','',s);return re.sub(r'\s+',' ',s).strip()
def phi(z):return .5*(1+math.erf(z/math.sqrt(2)))
def nb_atleast(m,a,k):
    if k<=0:return 1.
    if not m>0:return 0.
    s=0.
    if a<1e-6:
        pmf=math.exp(-m)
        for j in range(k):s+=pmf;pmf*=m/(j+1)
    else:
        r=1/a;p=r/(r+m);pmf=p**r
        for j in range(k):s+=pmf;pmf*=(j+r)/(j+1)*(1-p)
    return max(0.,min(1.,1-s))
def ln_atleast(m,cv,x):
    if x<=0:return 1.
    if not m>0:return 0.
    s2=math.log(1+cv*cv);mu=math.log(m)-s2/2
    return 1-phi((math.log(max(x-.5,.5))-mu)/math.sqrt(s2))
def prob(c,m,L):return ln_atleast(m,c['cv'],L) if c.get('cv') else nb_atleast(m,c.get('a',0),math.ceil(L-1e-9))
def pbc(sp,p):
    T=[[.65,.65],[.675,.663],[.725,.683],[.775,.707],[.825,.77],[.875,.8],[.92,.84],[.97,.87],[1,.88]] if sp=='nfl' else [[.55,.55],[.625,.606],[.675,.652],[.725,.69],[.775,.746],[.825,.802],[.877,.858],[.924,.903],[.97,.91],[1,.93]]
    if p<T[0][0]:return p
    for i in range(1,len(T)):
        if p<=T[i][0]:
            a,b=T[i-1],T[i];return a[1]+(b[1]-a[1])*(p-a[0])/(b[0]-a[0])
    return T[-1][1]
def rd(f):
    with open(os.path.join(D,f),newline='',encoding='utf-8') as h:return list(csv.DictReader(h))
def load_ledger():
    p=os.path.join(D,'ledger.csv')
    return list(csv.DictReader(open(p,newline='',encoding='utf-8'))) if os.path.exists(p) else []
def save_ledger(rows):
    with open(os.path.join(D,'ledger.csv'),'w',newline='',encoding='utf-8') as h:
        w=csv.DictWriter(h,FIELDS);w.writeheader();[w.writerow({k:r.get(k,'') for k in FIELDS}) for r in rows]
def log(day,only=None):
    sch=[r for r in rd('schedule.csv') if r['date']==day]
    rows=load_ledger();have={(r['date'],r['sport'],r['kind']) for r in rows}
    for sp in ((only,) if only else ('nba','nfl')):
        teams={r['team'] for r in sch if r['sport']==sp}
        if not teams:continue
        pl={key(r['player']):r for r in rd(sp+'_players.csv')}
        inj={}
        for r in rd(sp+'_injuries.csv'):
            k=key(r['player']);o=inj.get(k)
            if not o or RANK.get(r['status'],9)<RANK.get(o['status'],9):inj[k]=r
        by=collections.defaultdict(list)
        for r in rd(sp+'_gamelogs.csv'):
            if r['date']<day:by[key(r['player'])].append(r)
        minN=8 if sp=='nba' else 5;top=[];lng=[]
        for k,g in by.items():
            pr=pl.get(k)
            if not pr or pr['team'] not in teams:continue
            st0=inj.get(k);status=st0['status'] if st0 else 'Not listed'
            if status=='Out':continue
            g.sort(key=lambda r:r['date']);mine=[]
            for st,c in CFG[sp].items():
                xs=[]
                for r in g:
                    try:xs.append(float(r[st]))
                    except:pass
                n=len(xs)
                if n<minN:continue
                try:
                    v=float(pr[st]);mean=v/float(pr['gp']) if c.get('tot') else v
                except:continue
                mx=max(xs);stp=c['ls'] if sp=='nba' and st in('pts','reb','ast') else c['st']
                bt=None;bl=None;L=stp
                while L<=mx+1e-9:
                    if L>=MM[sp][st]:
                        kk=sum(1 for x in xs if x>=L);cc=(kk+6*prob(c,mean,L))/(n+6)
                        if pbc(sp,cc)>=.8 and kk/n>=.7:bt=(L,pbc(sp,cc))
                        if L>=mean*1.2 and kk>=2 and cc>=.35:bl=(L,cc)
                    L+=stp
                base=dict(date=day,sport=sp,player=pr['player'],team=pr['team'],stat=st,status=status)
                if bt:top.append(dict(base,kind='top',mark=bt[0],chance=round(bt[1],4)))
                if bl:mine.append(dict(base,kind='long',mark=bl[0],chance=round(bl[1],4),_amb=bl[0]/max(mean,.5)))
            mine.sort(key=lambda r:-r['chance']);lng+=mine[:2]
        top.sort(key=lambda r:-r['chance']);lng.sort(key=lambda r:-r['chance'])
        for kind,lst in(('top',top[:40]),('long',lng[:40])):
            if (day,sp,kind) in have:continue
            for r in lst:r.pop('_amb',None)
            rows+=lst;print(day,sp,kind,len(lst))
    save_ledger(rows)
def grade():
    rows=load_ledger();logs={}
    for sp in('nba','nfl'):
        d=collections.defaultdict(dict);last={}
        for r in rd(sp+'_gamelogs.csv'):
            d[key(r['player'])][r['date']]=r;last[key(r['player'])]=max(last.get(key(r['player']),''),r['date'])
        logs[sp]=(d,last)
    n=0
    for r in rows:
        if r['result'] in('0','1','dnp'):continue
        d,last=logs[r['sport']];k=key(r['player']);g=d.get(k,{}).get(r['date'])
        if g:
            try:v=float(g[r['stat']])
            except:continue
            r['actual']=('%g'%v);r['result']='1' if v>=float(r['mark']) else '0';n+=1
        elif last.get(k,'')>r['date'] and any(x>r['date'] for x in d.get(k,{})):
            # a later game is logged but none on this date: he did not play (or log is missing)
            r['result']='dnp';n+=1
    save_ledger(rows);print('graded',n)
def summary():
    rows=load_ledger()
    for kind in('top','long'):
        for sp in('nba','nfl'):
            g=[r for r in rows if r['kind']==kind and r['sport']==sp and r['result'] in('0','1')]
            if g:print(kind,sp,'n=%d predicted %.1f%% actual %.1f%%'%(len(g),100*sum(float(r['chance']) for r in g)/len(g),100*sum(int(r['result']) for r in g)/len(g)))
if __name__=='__main__':
    c=sys.argv[1] if len(sys.argv)>1 else ''
    if c=='log':log(sys.argv[2],sys.argv[3] if len(sys.argv)>3 else None)
    elif c=='grade':grade()
    else:summary()
