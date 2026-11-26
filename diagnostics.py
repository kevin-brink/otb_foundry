#!/usr/bin/env python3
"""Read-only Foundry health checks. No root, network, repair, or raw log export."""
import argparse, ctypes.util, datetime as dt, hashlib, json, os, platform, shutil, subprocess, sys, zipfile
from pathlib import Path

VERSION = '1.0.0-trial.1'
HOME = Path.home()
STATE = Path(os.environ.get('XDG_STATE_HOME', HOME / '.local/state')) / 'otb-foundry' / 'diagnostics'
DATA = Path(os.environ.get('XDG_DATA_HOME', HOME / '.local/share')) / 'otb-foundry'
CONFIG = Path(os.environ.get('XDG_CONFIG_HOME', HOME / '.config')) / 'otb-foundry' / 'config.json'
EXPECTED = ('foundry.py','core.py','pads.py','ui.html')
APPS = {'Steam':('steam','com.valvesoftware.Steam'), 'Dolphin':('dolphin-emu','org.DolphinEmu.dolphin-emu'), 'PCSX2':('pcsx2-qt','net.pcsx2.PCSX2'), 'RPCS3':('rpcs3','net.rpcs3.RPCS3'), 'DuckStation':('duckstation-qt','org.duckstation.DuckStation'), 'Xemu':('xemu','app.xemu.xemu'), 'Xenia':('xenia',''), 'RetroArch':('retroarch','org.libretro.RetroArch'), 'ES-DE':('es-de','')}

def init(root):
    for name in ('reports','inbox','local-logs','updates'):
        p=root/name; p.mkdir(parents=True, exist_ok=True, mode=0o700)
    return root

def run(args, timeout=4):
    try:
        p=subprocess.run(args, capture_output=True, text=True, errors='replace', timeout=timeout, check=False)
        return p.returncode, p.stdout[:16000]
    except (OSError,subprocess.TimeoutExpired): return None,''

def collect(data=DATA, cfg=CONFIG, archive=None, state=STATE):
    checks=[]
    def add(name,status,detail): checks.append(dict(check=name,status=status,detail=detail))
    info={'collector':VERSION,'utc':dt.datetime.now(dt.timezone.utc).isoformat(),'platform':platform.system(),'kernel':platform.release(),'architecture':platform.machine(),'session':os.environ.get('XDG_SESSION_TYPE','unknown') if os.environ.get('XDG_SESSION_TYPE') in ('wayland','x11','tty') else 'unknown'}
    try:
        vals={k:v.strip('"') for k,v in (line.split('=',1) for line in Path('/etc/os-release').read_text().splitlines() if '=' in line)}
        info.update(os=vals.get('ID','unknown'),os_version=vals.get('VERSION_ID','unknown'))
    except OSError: pass
    add('Linux environment','PASS' if platform.system()=='Linux' else 'WARN','Native collector targets Linux/Bazzite.')
    add('Desktop session','PASS' if info['session'] in ('wayland','x11') else 'UNKNOWN',info['session'])
    missing=[]; hashes={}
    for name in EXPECTED:
        p=data/name
        try: hashes[name]=hashlib.sha256(p.read_bytes()).hexdigest()
        except OSError: missing.append(name)
    add('Foundry installed files','FAIL' if missing else 'PASS', 'Missing: '+', '.join(missing) if missing else 'Core files present; hashes are fingerprints, not verified signatures.')
    info['foundry_sha256']=hashes
    settings={}
    try:
        settings=json.loads(cfg.read_text()); assert isinstance(settings,dict)
        add('Configuration syntax','PASS','JSON object readable; contents excluded.')
    except (OSError,ValueError,AssertionError):
        add('Configuration syntax','FAIL' if cfg.exists() else 'WARN','Missing or invalid configuration.')
    def configured(cmd):
        if not isinstance(cmd,list) or not cmd or not all(isinstance(v,str) for v in cmd): return False
        return bool(shutil.which(os.path.expanduser(cmd[0])))
    for key in ('steam_command','esde_command'):
        if key in settings: add(key,'PASS' if configured(settings[key]) else 'WARN','Executable found' if configured(settings[key]) else 'Configured executable not found; arguments omitted.')
    add('SDL2 runtime','PASS' if ctypes.util.find_library('SDL2-2.0') or ctypes.util.find_library('SDL2') else 'WARN','Library lookup only; controller input not tested.')
    if (data/'venv/bin/python').is_file():
        rc,_=run([str(data/'venv/bin/python'),'-c','import PySide6.QtWebEngineWidgets'],timeout=10)
        add('Qt WebEngine import','PASS' if rc==0 else 'WARN','Import check only; no GUI was opened.')
    else: add('Qt WebEngine import','UNKNOWN','Foundry user-local Python environment not found.')
    rc,flat=run(['flatpak','list','--app','--columns=application'])
    installed=set(flat.splitlines()) if rc==0 else set()
    for name,(exe,app) in APPS.items():
        found=bool(shutil.which(exe) or (app and app in installed))
        if name=='ES-DE': found=found or configured(settings.get('esde_command'))
        if name=='Steam': found=found or configured(settings.get('steam_command'))
        add(name+' discovery','PASS' if found else 'UNKNOWN','Recognized executable or app ID found; launch not tested.' if found else 'Not detected by common IDs; custom installs may still work.')
    for label,path in [('Foundry storage',state),('Archive storage',archive)]:
        if path is None: add(label,'UNKNOWN','Archive folder not specified.'); continue
        try:
            usage=shutil.disk_usage(path); free=round(usage.free/2**30,1); pct=round(100*usage.free/usage.total,1)
            add(label,'WARN' if pct<10 else 'PASS',f'{free} GiB free ({pct}%); directory readable by filesystem.')
        except OSError: add(label,'FAIL','Directory unavailable.')
    temps=[]
    for p in Path('/sys/class/hwmon').glob('hwmon*'):
        try: name=(p/'name').read_text().strip()
        except OSError: continue
        if name not in ('k10temp','amdgpu','nvme','coretemp'): continue
        for f in sorted(p.glob('temp*_input')):
            try:
                val=int(f.read_text())/1000
                if -20<=val<=150: temps.append({'sensor':name,'channel':f.stem,'celsius':val})
            except (OSError,ValueError): pass
    info['temperature_snapshot']=temps
    add('Temperature sensors','PASS' if temps else 'UNKNOWN','Snapshot only; does not test load cooling or SSD health.')
    # Count device nodes, not identities, serials, names or Bluetooth addresses.
    nodes=list(Path('/dev/input').glob('js*'))
    info['joystick_nodes']=len(nodes)
    add('Controller nodes','PASS' if nodes else 'UNKNOWN','Legacy joystick node count only; not a mapping or latency test.')
    for name in ('Fullscreen Override','Game shutdown / save safety','Display HDR / VRR / latency','Controller mapping / hot swap','NVMe SMART health','Crash root cause','Emulator launch / firmware readiness'):
        add(name,'NOT_TESTED','Requires a targeted test or additional evidence on actual hardware.')
    return {'system':info,'checks':checks,'summary':{s:sum(c['status']==s for c in checks) for s in ('PASS','WARN','FAIL','UNKNOWN','NOT_TESTED')}}

def write_report(root, report):
    stamp=dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d-%H%M%S-%fZ')
    dest=root/'reports'/f'Foundry-Diagnostics-{stamp}.zip'
    summary='OTB FOUNDRY // DIAGNOSTICS\n' + '\n'.join(f"[{c['status']}] {c['check']}: {c['detail']}" for c in report['checks'])+'\n\nThis is a health snapshot, not a full bug sweep. No raw logs, config contents, game names, save files, passwords, or network addresses are intentionally collected. Review before sharing.\n'
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED) as z:
        from core import Events
        history=Events(root.parent).export()
        z.writestr('engineering_events.json',json.dumps(history,indent=2))
        z.writestr('report.json',json.dumps(report,indent=2)); z.writestr('summary.txt',summary); z.writestr('issue-template.txt','What were you doing?\nExpected behavior:\nActual behavior:\nReproduction steps:\nTime of failure:\nRecent changes:\n')
    dest.chmod(0o600)
    return dest

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--archive',type=Path); p.add_argument('--foundry-dir',type=Path,default=DATA); p.add_argument('--config',type=Path,default=CONFIG); p.add_argument('--output',type=Path,default=STATE); a=p.parse_args()
    root=init(a.output); archive=a.archive
    if archive is None:
        try:
            configured=json.loads(a.config.read_text()).get('archive_root'); archive=Path(configured) if configured else None
        except (OSError,ValueError,TypeError,AttributeError): pass
    r=collect(a.foundry_dir,a.config,archive,root); dest=write_report(root,r)
    print('OTB FOUNDRY // DIAGNOSTICS'); print(' | '.join(f'{k}: {v}' for k,v in r['summary'].items())); print(dest)
    return 0
if __name__=='__main__': sys.exit(main())
