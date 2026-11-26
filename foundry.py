#!/usr/bin/env python3
"""Native KDE trial; keeps Steam and emulator inputs independent."""
import json, os, sys, subprocess, shutil, time, traceback
from pathlib import Path
from PySide6.QtCore import QObject, Slot, QUrl, QTimer, Qt
from PySide6.QtWidgets import QApplication, QMainWindow, QFileDialog, QMessageBox, QInputDialog
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtGui import QShortcut, QKeySequence, QDesktopServices
from core import *
from pads import Pads
ROOT=Path(__file__).resolve().parent
CFG=CONFIG/'config.json'

class LocalPage(QWebEnginePage):
    def acceptNavigationRequest(self,url,kind,isMainFrame):
        return url.toString()==QUrl.fromLocalFile(str(ROOT/'ui.html')).toString() or url.scheme()=='qrc'
    def createWindow(self,kind): return None

class Bridge(QObject):
    def __init__(self,win): super().__init__(win); self.win=win
    @Slot(str,str,result=str)
    def request(self,action,payload):
        try: return json.dumps(self.win.dispatch(action,json.loads(payload)))
        except Exception as exc:
            self.win.events.add('ui_error',False)
            return json.dumps({'error':str(exc)[:300]})

class Window(QMainWindow):
    def __init__(self):
        super().__init__(); self.started=time.monotonic(); self.setWindowTitle('OTB FOUNDRY'); self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint,True)
        self.cfg=read_json(CFG,read_json(ROOT/'config.example.json',{})); self.store=Store(); self.events=Events(enabled=self.cfg.get('engineering_history',False)); self.library={n:[] for n in SYSTEMS}; self.proc=None; self.steam_session=False; self.launch_time=0; self.diag_proc=None; self.pads=Pads(); self.pad_count=-1
        self.view=QWebEngineView(self); self.page=LocalPage(self.view); self.view.setPage(self.page); self.setCentralWidget(self.view)
        self.bridge=Bridge(self); self.channel=QWebChannel(self.page); self.channel.registerObject('foundryNative',self.bridge); self.page.setWebChannel(self.channel)
        self.ready=False; self.view.loadFinished.connect(self.loaded); self.view.load(QUrl.fromLocalFile(str(ROOT/'ui.html')))
        self.timer=QTimer(self); self.timer.setTimerType(Qt.TimerType.PreciseTimer); self.timer.timeout.connect(self.poll); self.timer.start(8)
        self.scan_timer=QTimer(self); self.scan_timer.timeout.connect(self.refresh); self.scan_timer.start(1000); self.refresh()
        self.resource_timer=QTimer(self); self.resource_timer.timeout.connect(self.resources); self.resource_timer.start(60000)
        self.setMinimumSize(640,360)
        self.escape=QShortcut(QKeySequence('Ctrl+Shift+F12'),self); self.escape.activated.connect(self.hide)
        self.quit_short=QShortcut(QKeySequence('Ctrl+Shift+Q'),self); self.quit_short.activated.connect(self.safe_quit)
        self.start_steam()
    def loaded(self,ok): self.ready=ok; self.events.add('startup',ok,(time.monotonic()-self.started)*1000)
    def js(self,code):
        if self.ready: self.page.runJavaScript(code)
    def hide_later(self): QTimer.singleShot(100,self.hide)
    def busy(self): return self.proc is not None or self.steam_session
    def start_steam(self):
        args=self.cfg.get('steam_background_command',[])
        if isinstance(args,list) and args and all(isinstance(x,str) for x in args) and shutil.which(args[0]):
            try: subprocess.Popen(args,start_new_session=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            except OSError: self.events.add('launch',False)
    def refresh(self):
        self.pads.refresh(); n=len(self.pads.names())
        if n!=self.pad_count: self.pad_count=n; self.events.add('controllers',True,value=n)
        if self.proc is not None and self.proc.poll() is not None:
            rc=self.proc.returncode; self.proc=None; self.events.add('exit',rc==0,(time.monotonic()-self.launch_time)*1000); self.showFullScreen(); self.raise_(); self.activateWindow(); self.js('window.nativeEnded && window.nativeEnded('+str(rc)+')')
        if self.diag_proc and self.diag_proc.poll() is not None:
            rc=self.diag_proc.returncode; self.diag_proc=None; self.events.add('diagnostics',rc==0); self.js('window.nativeDiagnosticDone && window.nativeDiagnosticDone('+str(rc)+')')
    def resources(self):
        try:
            with open('/proc/self/status') as f:
                for line in f:
                    if line.startswith('VmRSS:'): self.events.add('resource',True,value=int(line.split()[1])/1024); break
        except OSError: pass
    def dispatch(self,action,p):
        if action=='initial': return {'profiles':self.store.data['profiles'],'active':self.store.data['active'],'history':self.store.data['recent'],'logging':self.events.enabled,'archive_configured':bool(self.cfg.get('archive_root'))}
        if action=='select':
            if self.busy(): raise ValueError('Close the session before switching operators.')
            self.store.select(str(p)); self.events.add('profile'); return {'ok':True}
        if action=='scan':
            t=time.monotonic(); r=self.cfg.get('archive_root')
            try:
                if not r: raise ValueError('Choose Archive storage in System → Setup.')
                self.library=scan(Path(r)); self.events.add('scan',True,(time.monotonic()-t)*1000,sum(map(len,self.library.values())))
            except (ValueError,OSError): self.events.add('scan',False,(time.monotonic()-t)*1000); raise
            return {'library':{k:[{a:b for a,b in g.items() if a!='path'} for g in v] for k,v in self.library.items()},'history':self.store.data['recent']}
        if action=='setup':
            if self.busy(): raise ValueError('Close the session before setup.')
            folder=QFileDialog.getExistingDirectory(self,'Select mounted Archive folder',self.cfg.get('archive_root') or str(Path.home()))
            if not folder: return {'cancel':True}
            if QMessageBox.question(self,'Archive setup','Create missing console and A–Z folders here? Existing files are not modified.')!=QMessageBox.StandardButton.Yes: return {'cancel':True}
            initialize(Path(folder)); self.cfg['archive_root']=folder; write_json(CFG,self.cfg); return {'ok':True}
        if action=='configure':
            if self.busy(): raise ValueError('Close the session before configuration.')
            name,ok=QInputDialog.getItem(self,'Emulator setup','System',list(SYSTEMS),0,False)
            if not ok: return {'cancel':True}
            initial=json.dumps(self.cfg.get('emulators',{}).get(name,[])); val,ok=QInputDialog.getMultiLineText(self,'Emulator command','JSON argument list; use {game} for path and optionally {operator_dir}. See README.',initial)
            if not ok: return {'cancel':True}
            template=json.loads(val); build_command(template,'test','test'); self.cfg.setdefault('emulators',{})[name]=template; write_json(CFG,self.cfg); return {'ok':True}
        if action=='launch':
            if self.busy(): raise ValueError('An active session must close first.')
            system=p.get('system'); gid=p.get('id'); game=next((g for g in self.library.get(system,[]) if g['id']==gid),None)
            if not game: raise ValueError('Game no longer indexed. Refresh Archive.')
            if not Path(game['path']).is_file(): raise ValueError('Game file unavailable. Refresh Archive.')
            # Only Dolphin adapter uses a verified concept for per-operator storage; other adapters may share saves.
            operator_dir=STATE/'operators'/hashlib.sha256(self.store.data['active'].encode()).hexdigest()[:16]/SYSTEMS[system][0]
            operator_dir.mkdir(parents=True,exist_ok=True)
            try:
                args=build_command(self.cfg.get('emulators',{}).get(system),game['path'],operator_dir)
                log=STATE/'diagnostics/local-logs/last-emulator.log'; log.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
                # Keep raw logs local only, limit output by redirecting to /dev/null for now.
                self.proc=subprocess.Popen(args,start_new_session=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); self.launch_time=time.monotonic(); self.events.add('launch'); self.store.record(system,gid)
            except (OSError,ValueError): self.events.add('launch',False); raise
            self.hide_later(); return {'ok':True}
        if action=='steam':
            if self.busy(): raise ValueError('Close the previous session first.')
            subprocess.Popen(self.cfg['steam_command'],start_new_session=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); self.steam_session=True; self.events.add('launch'); self.hide_later(); return {'ok':True}
        if action=='resume' or action=='desktop':
            if action=='desktop' and self.busy(): raise ValueError('Close the current session before opening Workstation.')
            self.hide_later(); return {'ok':True}
        if action=='confirm_exit':
            if self.proc is not None and self.proc.poll() is None: raise ValueError('Emulator still running. Resume, save and exit using its normal menu.')
            if self.proc is not None: self.proc=None
            if self.steam_session: self.steam_session=False; self.events.add('exit')
            return {'ok':True}
        if action=='controllers': return {'names':self.pads.names(),'error':self.pads.error}
        if action=='logging':
            self.events.enabled=bool(p); self.cfg['engineering_history']=self.events.enabled; write_json(CFG,self.cfg); return {'ok':True}
        if action=='event':
            if p in ('standby','wake','ui_error'): self.events.add(p,p!='ui_error')
            return {'ok':True}
        if action=='diagnostics':
            if self.diag_proc: raise ValueError('Scan already running.')
            args=[sys.executable,str(ROOT/'diagnostics.py'),'--foundry-dir',str(ROOT)]
            if self.cfg.get('archive_root'): args+=['--archive',self.cfg['archive_root']]
            self.diag_proc=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL); return {'ok':True}
        if action=='open_reports':
            path=STATE/'diagnostics'; path.mkdir(parents=True,exist_ok=True); QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))); return {'ok':True}
        if action=='quit': self.safe_quit(); return {'ok':True}
        raise ValueError('Unknown action.')
    def safe_quit(self):
        if self.busy(): QMessageBox.warning(self,'Foundry','Close the active game before exiting Foundry.'); return
        QApplication.quit()
    def raise_foundry(self):
        self.showFullScreen(); self.raise_(); self.activateWindow(); self.view.setFocus(); self.events.add('override_request'); self.js('window.foundryNativeOpen && window.foundryNativeOpen()')
    def poll(self):
        for key in self.pads.poll():
            if key=='g' and (not self.isVisible() or not self.isActiveWindow()): self.raise_foundry()
            elif self.isVisible() and self.isActiveWindow(): self.js('window.foundryKey && window.foundryKey('+json.dumps(key)+')')
    def closeEvent(self,event): event.ignore(); self.hide()

def main():
    app=QApplication(sys.argv); app.setApplicationName('OTB FOUNDRY'); app.setDesktopFileName('otb-foundry'); app.setQuitOnLastWindowClosed(False)
    name='otb-foundry-'+str(os.getuid()); socket=QLocalSocket(); socket.connectToServer(name)
    if socket.waitForConnected(300): socket.write(b'show'); socket.flush(); socket.waitForBytesWritten(300); return 0
    server=QLocalServer(); server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption); QLocalServer.removeServer(name)
    if not server.listen(name): raise RuntimeError(server.errorString())
    win=Window()
    def show():
        while server.hasPendingConnections():
            peer=server.nextPendingConnection(); peer.disconnectFromServer(); peer.deleteLater()
        win.raise_foundry()
    server.newConnection.connect(show); app.aboutToQuit.connect(win.pads.close); win.showFullScreen(); return app.exec()

if __name__=='__main__': sys.exit(main())
