"""Read-only library scanner, persistent operator history and bounded engineering events."""
import json, os, re, time, uuid, hashlib, shutil, subprocess
from pathlib import Path
VERSION='1.0.0-trial.1'
SYSTEMS={
 'NES':('nes','nes fds'), 'SNES':('snes','sfc smc'), 'Nintendo 64':('n64','n64 z64 v64'),
 'GameCube':('gc','iso gcm rvz gcz ciso'), 'PlayStation 1':('psx','cue chd m3u pbp'), 'PlayStation 2':('ps2','iso chd cso m3u'),
 'PlayStation 3':('ps3','iso'), 'Xbox':('xbox','iso xiso'), 'Xbox 360':('xbox360','iso xex'),
 'Sega Genesis':('genesis','md gen bin smd'), 'Sega Saturn':('saturn','cue chd m3u'), 'Dreamcast':('dreamcast','gdi cdi chd m3u')}
LETTERS='ABCDEFGHIJKLMNOPQRSTUVWXYZ#'
CONFIG=Path(os.environ.get('XDG_CONFIG_HOME',Path.home()/'.config'))/'otb-foundry'
STATE=Path(os.environ.get('XDG_STATE_HOME',Path.home()/'.local/state'))/'otb-foundry'

def read_json(path, default):
    try: return json.loads(path.read_text())
    except FileNotFoundError: return default

def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    temp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    try:
        with temp.open('x') as f: os.chmod(temp,0o600); json.dump(value,f,indent=2)
        os.replace(temp,path)
    finally: temp.unlink(missing_ok=True)

def title(path): return re.sub(r'\s+',' ',path.stem.replace('_',' ')).strip() or path.stem

def bucket(name):
    s=re.sub(r'^(the|an|a)\s+','',name,flags=re.I).strip().upper()
    return s[0] if s and s[0] in LETTERS[:-1] else '#'

def initialize(root):
    if not root.is_dir(): raise ValueError('Select an existing mounted directory first.')
    for code,_ in SYSTEMS.values():
        for letter in LETTERS: (root/code/letter).mkdir(parents=True,exist_ok=True)

def scan(root):
    if not root.is_dir(): raise ValueError('Archive storage is offline or not configured.')
    result={n:[] for n in SYSTEMS}
    for name,(code,extensions) in SYSTEMS.items():
        folder=root/code
        if not folder.is_dir(): continue
        for group in [folder]+[folder/l for l in LETTERS if (folder/l).is_dir()]:
            entries=sorted(group.iterdir(),key=lambda p:p.name.casefold())
            candidates=[]; suppressed=set()
            for p in entries:
                if p.is_symlink(): continue
                if name=='PlayStation 3' and p.is_dir() and (p/'PS3_GAME/USRDIR/EBOOT.BIN').is_file(): candidates.append((p,p/'PS3_GAME/USRDIR/EBOOT.BIN')); continue
                if not p.is_file() or p.suffix.lower().lstrip('.') not in extensions.split(): continue
                candidates.append((p,p))
                if p.suffix.lower()=='.m3u':
                    try:
                        for line in p.read_text(errors='replace').splitlines():
                            line=line.strip()
                            if line and not line.startswith('#'): suppressed.add((p.parent/line).resolve())
                    except OSError: pass
            for p,launch in candidates:
                if p.resolve() in suppressed: continue
                n=title(p) if p.is_file() else p.name
                if not launch.resolve().is_relative_to(root.resolve()): continue
                ident=hashlib.sha256(str(p.relative_to(root)).encode()).hexdigest()[:24]
                result[name].append({'id':ident,'name':n,'letter':group.name if group!=folder else bucket(n),'path':str(launch.resolve())})
        result[name].sort(key=lambda x:(x['name'].casefold(),x['id']))
    return result

class Store:
    def __init__(self,root=STATE):
        self.root=root; self.file=root/'operators.json'; self.data=read_json(self.file,{'profiles':['BRINK','VICTORIA','GUEST'],'active':'BRINK','recent':{}})
    def select(self,name):
        name=name.strip()[:32]
        if not name: raise ValueError('Operator name is empty.')
        if name not in self.data['profiles']: self.data['profiles'].append(name)
        self.data['active']=name; self.save()
    def save(self): write_json(self.file,self.data)
    def record(self,system,game_id):
        if self.data['active']=='GUEST': return
        r=self.data['recent'].setdefault(self.data['active'],{}).setdefault(system,[])
        r[:]=[game_id]+[x for x in r if x!=game_id][:49]; self.save()

class Events:
    """Only fixed event labels and numerical timings; no titles, raw inputs or paths."""
    ALLOWED={'startup','scan','launch','exit','override_request','profile','standby','wake','controllers','ui_error','diagnostics','resource'}
    def __init__(self,root=STATE,enabled=False): self.path=root/'diagnostics/local-logs/events.jsonl'; self.enabled=enabled
    def add(self,event,ok=True,ms=None,value=None):
        if not self.enabled or event not in self.ALLOWED: return
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
            if self.path.exists() and self.path.stat().st_size>1_000_000: self.path.replace(self.path.with_suffix('.previous'))
            row={'time':int(time.time()),'version':VERSION,'event':event,'ok':bool(ok)}
            if isinstance(ms,(int,float)): row['ms']=round(ms,2)
            if isinstance(value,(int,float)): row['value']=round(value,2)
            with self.path.open('a') as f: os.chmod(self.path,0o600); f.write(json.dumps(row)+'\n')
        except OSError: pass
    def export(self):
        rows=[]
        for p in (self.path.with_suffix('.previous'),self.path):
            try:
                for l in p.read_text().splitlines():
                    try: r=json.loads(l)
                    except ValueError: continue
                    if not isinstance(r,dict) or r.get('event') not in self.ALLOWED: continue
                    clean={'event':r['event'],'ok':r.get('ok') is True}
                    for k in ('time','ms','value'):
                        if type(r.get(k)) in (int,float): clean[k]=r[k]
                    if r.get('version')==VERSION: clean['version']=VERSION
                    rows.append(clean)
            except OSError: pass
        return rows[-10000:]

def build_command(template,path,operator_dir):
    if not isinstance(template,list) or not template or not all(isinstance(x,str) for x in template): raise ValueError('Emulator command is not configured.')
    if not any('{game}' in x for x in template): raise ValueError('Emulator command must include {game}.')
    return [os.path.expanduser(x.replace('{game}',path).replace('{operator_dir}',str(operator_dir))) for x in template]
