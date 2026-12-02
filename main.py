import sys
import json
import os
import ctypes
from ctypes import wintypes
import app_settings as settings
from release_info import VERSION, APP_ID, installer_guard, set_app_id, first_frozen_launch
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QTimer, QByteArray, QRectF, QPointF, QVariantAnimation, QEasingCurve, QLockFile
from PySide6.QtGui import QPainter, QIcon, QPixmap, QColor, QPalette, QPainterPath, QPen, QFont
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame, QVBoxLayout, QHBoxLayout,
    QGridLayout, QLabel, QPushButton, QComboBox, QPlainTextEdit, QListWidget,
    QMessageBox, QInputDialog, QCheckBox, QSystemTrayIcon, QMenu, QStackedWidget,
    QSizePolicy, QScrollArea, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QFileDialog,
)
from core.engine import TRIGGERS, parse_macro
from core.driver_setup import setup_verified, probe_receiver
from ui.driver_setup import DriverSetup
from core.diagnostic_engine import DiagnosticEngine, Watchdog
from core.diagnostics import DiagnosticLog, CrashMarker, ReconnectPolicy, working_set, latest_valid_backup
from ui.diagnostics import Diagnostics
from ui.radial import RadialPage, Overlay
from ui.gestures import Gestures
from ui.hardware import Hardware
from core.foreground import Foreground
from core.app_profiles import exe_key
from ui.app_profiles import AppProfiles
from core.device import scan
from ui.macro_studio import MacroStudio
from ui.settings import Settings
from ui.premium import AdaptiveRow, TitleBar, Chrome, PageTransition, Toast, toast_for_log, ANIMATE, NATIVE

STORE = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'FlowStudio' / 'profiles.json'
DEFAULT = {'Default': {}, 'Productivity': {'Side X1': 'key ctrl+c', 'Side X2': 'key ctrl+v', 'F11 mode': 'key win+shift+s', 'Win+D mode': 'key win+v'}}
NAMES = {'Side X1':'Side button 1','Side X2':'Side button 2','Middle click':'Middle click','Wheel up':'Scroll up','Wheel down':'Scroll down','Thumb left':'Thumb wheel left','Thumb right':'Thumb wheel right','F11 mode':'Extra button · F11','Win+D mode':'Extra button · Win+D'}
HINTS = {'Side X1':'First Windows XButton event. Front-side location is provisional; verify by testing.', 'Side X2':'Second Windows XButton event. Rear-side location is provisional; verify by testing.', 'Middle click':'Press the vertical scroll wheel.', 'Wheel up':'Rotate the vertical wheel upward.', 'Wheel down':'Rotate the vertical wheel downward.', 'Thumb left':'Horizontal wheel event in the left direction.', 'Thumb right':'Horizontal wheel event in the right direction.', 'F11 mode':'Extra button in full-screen mode. Only receiver F11 is targeted.', 'Win+D mode':'Extra button in desktop mode. Only receiver Win+D is targeted.'}
ACCENT = '#b6f36b'

def label(text='', style=None):
    w = QLabel(text)
    if style: w.setObjectName(style)
    return w

def button(text, fn, style=None):
    b = QPushButton(text)
    if style: b.setObjectName(style)
    b.clicked.connect(fn)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b

class EngineStatus(QLabel):
    """Non-interactive engine badge with font-independent vector icons."""
    def __init__(self):
        super().__init__('PAUSED')
        self.setObjectName('status')
        self.setProperty('state', 'off')
        self.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignHCenter)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(104)
        self.setAccessibleName('Engine status: paused')

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        state = self.property('state')
        p.setBrush(QColor({'active':'#b6f36b', 'testing':'#f0ad7b'}.get(state, '#a8b2bd')))
        x, y = 17.0, self.height() / 2.0
        if state == 'active':
            p.drawEllipse(QRectF(x-3.5, y-3.5, 7.0, 7.0))
        elif state == 'testing':
            for offset in (-4.0, 0.0, 4.0):
                p.drawEllipse(QRectF(x+offset-1.3, y-1.3, 2.6, 2.6))
        else:
            p.drawRoundedRect(QRectF(x-4.0, y-5.5, 3.0, 11.0), 1.0, 1.0)
            p.drawRoundedRect(QRectF(x+1.0, y-5.5, 3.0, 11.0), 1.0, 1.0)
        p.end()

def card():
    f = QFrame(); f.setObjectName('card')
    l = QVBoxLayout(f); l.setContentsMargins(16,14,16,14); l.setSpacing(8)
    return f,l

def heading(kicker, title, description=''):
    w = QWidget(); l=QVBoxLayout(w); l.setContentsMargins(0,0,0,0); l.setSpacing(3)
    l.addWidget(label(kicker,'eyebrow')); l.addWidget(label(title,'pageTitle'))
    if description:
        d=label(description,'muted'); d.setWordWrap(True); l.addWidget(d)
    return w

# Direct highlights on the original public-build control-map schematic.
# Coordinates refer to the 1240 x 1240 logical reference view, not to widget pixels.
# The X1/X2 ordering and extra-button physical location remain provisional.
REGIONS = [
    ("Main scroll wheel", ("Middle click", "Wheel up", "Wheel down"),
     [(325,682),(340,635),(378,603),(424,600),(430,618),(403,658),(369,688),(345,693)]),
    ("Horizontal thumb wheel", ("Thumb left", "Thumb right"),
     [(701,553),(775,487),(791,488),(809,505),(817,530),(803,552),(738,598),(726,591),(718,568)]),
    ("Front side button (X1 / X2 unverified)", ("Side X1",),
     [(716,674),(716,663),(766,617),(774,618),(782,626),(781,637),(730,682),(721,686)]),
    ("Rear side button (X1 / X2 unverified)", ("Side X2",),
     [(788,606),(789,595),(837,554),(844,553),(849,560),(846,570),(800,613),(792,618)]),
    ("Thumb-rest button (location unverified)", ("F11 mode", "Win+D mode"),
     [(817,820),(851,795),(898,800),(918,808),(892,828),(852,837)]),
]
# The public schematic retains the legacy logical coordinate transform.
SOURCE_SCALE = 2048 / 1240
CROP_X, CROP_Y = 256, 660

# Logical canvas matches the numbered-callout reference. Image and markers
# share one aspect-preserving transform so they stay aligned on resize.
CONTROL_CARDS = [
    ('Main wheel', 'Click / up / down'),
    ('Thumb wheel', 'Left / right'),
    ('Front side button', 'X1 / X2*'),
    ('Rear side button', 'X2 / X1*'),
    ('Thumb-rest button*', 'F11 / Win+D*'),
]
ANCHORS = [(381,646),(758,542),(747,650),(816,585),(853,818)]
MARKERS = [(23,146),(518,18),(458,321),(659,97),(653,278)]
CANVAS_W, CANVAS_H = 710, 344

class MouseMap(QWidget):
    chosen = Signal(int)
    def __init__(self):
        super().__init__()
        self.selected = 0
        self.hovered = None
        self.photo = QPixmap(str(Path(__file__).resolve().parent / 'assets' / 'xs_flow.png'))
        self.setMinimumHeight(180)
        self.pulse=0.0; self.pulse_anim=QVariantAnimation(self); self.pulse_anim.setDuration(260); self.pulse_anim.setStartValue(1.0); self.pulse_anim.setEndValue(0.0); self.pulse_anim.setEasingCurve(QEasingCurve.Type.OutCubic); self.pulse_anim.valueChanged.connect(self.animate_marker)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName('Numbered mouse control map')
        self.setAccessibleDescription('Select a marker or a control below. or a physical control card below. Side button ordering and extra button location are provisional.')

    def transform(self):
        scale = min(max(1,self.width()-12)/CANVAS_W, max(1,self.height()-12)/CANVAS_H)
        return scale, (self.width()-CANVAS_W*scale)/2, (self.height()-CANVAS_H*scale)/2

    def photo_rect(self):
        h = 585*self.photo.height()/max(1,self.photo.width())
        return QRectF(63,(CANVAS_H-h)/2,585,h)

    def anchor(self,index):
        x,y=ANCHORS[index]; b=self.photo_rect()
        return QPointF(b.x()+(x*SOURCE_SCALE-CROP_X)*b.width()/max(1,self.photo.width()),
                       b.y()+(y*SOURCE_SCALE-CROP_Y)*b.height()/max(1,self.photo.height()))

    def selected_region(self):
        trigger = TRIGGERS[self.selected]
        return next((i for i,(_,names,_) in enumerate(REGIONS) if trigger in names), None)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.setPen(QPen(QColor('#28323c'),1)); p.setBrush(QColor('#13191f'))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(0.5,0.5,-0.5,-0.5),9,9)
        if self.photo.isNull():
            p.setPen(QColor('#a3adb7')); p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,'Mouse image missing\nUse the control cards below'); p.end(); return
        scale, ox, oy=self.transform(); p.translate(ox,oy); p.scale(scale,scale)
        p.drawPixmap(self.photo_rect(),self.photo,QRectF(self.photo.rect()))
        selected=self.selected_region()
        font=QFont('Segoe UI'); font.setPixelSize(20); font.setBold(True); p.setFont(font)
        # Draw all leader lines before markers, so marker labels are never obscured.
        for i,(x,y) in enumerate(MARKERS):
            active=i==selected or i==self.hovered; color=QColor(ACCENT if active else '#a0abb4')
            anchor=self.anchor(i); p.setPen(QPen(color,2 if active else 1.5)); p.drawLine(QPointF(x,y),anchor)
            p.setBrush(color); p.setPen(Qt.PenStyle.NoPen); p.drawEllipse(anchor,4,4)
        for i,(x,y) in enumerate(MARKERS):
            active=i==selected; hover=i==self.hovered
            color=QColor(ACCENT if active or hover else '#a0abb4')
            if hover or active:
                halo=QColor(ACCENT); halo.setAlpha(int(40+45*self.pulse) if active else 40); p.setPen(Qt.PenStyle.NoPen); p.setBrush(halo); radius=24+6*self.pulse if active else 24; p.drawEllipse(QPointF(x,y),radius,radius)
            p.setPen(QPen(color,2)); p.setBrush(QColor(ACCENT if active else '#30422a' if hover else '#242e37')); p.drawEllipse(QPointF(x,y),18,18)
            p.setPen(QColor('#172013' if active else ACCENT if hover else '#e8edf1'))
            p.drawText(QRectF(x-18,y-18,36,36),Qt.AlignmentFlag.AlignCenter,str(i+1))
        p.end()

    def region_at(self,position):
        scale,ox,oy=self.transform(); x=(position.x()-ox)/scale; y=(position.y()-oy)/scale
        # Generous targets for the numbered callouts, plus original control outlines.
        for i,(mx,my) in enumerate(MARKERS):
            if (x-mx)**2+(y-my)**2 <= 25**2: return i
        b=self.photo_rect()
        if self.photo.isNull(): return None
        for i,(_,_,points) in enumerate(REGIONS):
            path=QPainterPath()
            for j,(px,py) in enumerate(points):
                q=QPointF(b.x()+(px*SOURCE_SCALE-CROP_X)*b.width()/self.photo.width(),b.y()+(py*SOURCE_SCALE-CROP_Y)*b.height()/self.photo.height())
                if j==0: path.moveTo(q)
                else: path.lineTo(q)
            path.closeSubpath()
            if path.contains(QPointF(x,y)): return i
        return None

    def mouseMoveEvent(self,event):
        index=self.region_at(event.position())
        if index!=self.hovered:
            self.hovered=index
            self.setCursor(Qt.CursorShape.PointingHandCursor if index is not None else Qt.CursorShape.ArrowCursor)
            self.setToolTip('' if index is None else REGIONS[index][0]+'\n'+' / '.join(NAMES[n] for n in REGIONS[index][1]))
            self.update()

    def leaveEvent(self,event):
        self.hovered=None; self.unsetCursor(); self.setToolTip(''); self.update(); super().leaveEvent(event)

    def choose_region(self,index,position):
        title,names,_=REGIONS[index]
        if len(names)==1:
            self.chosen.emit(TRIGGERS.index(names[0])); return
        menu=QMenu(self); header=menu.addAction(title); header.setEnabled(False); menu.addSeparator()
        choices={}
        for name in names:
            action=menu.addAction(NAMES[name]); action.setCheckable(True); action.setChecked(TRIGGERS[self.selected]==name); choices[action]=name
        result=menu.exec(position)
        if result in choices: self.chosen.emit(TRIGGERS.index(choices[result]))
        self.hovered=None; self.update()

    def mousePressEvent(self,event):
        if event.button()!=Qt.MouseButton.LeftButton: return super().mousePressEvent(event)
        index=self.region_at(event.position())
        if index is not None: self.choose_region(index,event.globalPosition().toPoint())

    def animate_marker(self,value):
        self.pulse=float(value); self.update()

    def set_selected(self,index):
        changed=self.selected!=index; self.selected=index; self.update()
        if changed and ANIMATE:
            self.pulse_anim.stop(); self.pulse_anim.start()

class Window(QMainWindow):
    logged=Signal(str)
    def __init__(self):
        super().__init__(); self.setWindowTitle('FLOW Studio — XS Series'); self.resize(1360,870); self.setMinimumSize(820,580)
        if not NATIVE: self.setWindowFlag(Qt.WindowType.FramelessWindowHint,True)
        self.crash_marker=CrashMarker(STORE.parent/'session.active.json'); self.diagnostic_log=DiagnosticLog(STORE.parent/'logs'); self.reconnect=ReconnectPolicy()
        self.settings_path=STORE.parent / 'application_settings.json'; self.prefs_error=None; self.quitting=False; self.hotkey_hwnd=None
        try: self.prefs=settings.load(self.settings_path)
        except Exception as e: self.prefs=settings.DEFAULTS.copy(); self.prefs_error=str(e)
        self.profiles=json.loads(json.dumps(DEFAULT)); self.load_error=None
        try:
            if STORE.exists():
                p=json.loads(STORE.read_text()); assert isinstance(p,dict) and p
                for name,m in p.items():
                    assert isinstance(name,str) and isinstance(m,dict)
                    for k,v in m.items(): assert k in TRIGGERS and isinstance(v,str); parse_macro(v)
                self.profiles=p
        except Exception as e: self.load_error=str(e) or 'Invalid profile file'
        self.foreground=Foreground(); self.engine=DiagnosticEngine(self.engine_log,self.foreground); self.current=None; self.trigger=None; self.present=False; self.dirty=False; self.loading=False
        root=QWidget(); root.setObjectName('root'); self.setCentralWidget(root)
        outer=QVBoxLayout(root); outer.setContentsMargins(1,1,1,1); outer.setSpacing(0)
        self.titlebar=None if NATIVE else TitleBar(self)
        if self.titlebar is not None: outer.addWidget(self.titlebar)
        main_area=QWidget(); outer.addWidget(main_area,1)
        shell=QHBoxLayout(main_area); shell.setContentsMargins(0,0,0,0); shell.setSpacing(0)
        rail=QFrame(); self.rail=rail; rail.setObjectName('rail'); rail.setFixedWidth(194); shell.addWidget(rail)
        nav=QVBoxLayout(rail); nav.setContentsMargins(12,18,12,14); nav.setSpacing(5)
        brand=label('FLOW<span style="color:#b6f36b">.</span>','brand'); brand.setTextFormat(Qt.TextFormat.RichText); nav.addWidget(brand)
        nav.addWidget(label('S T U D I O  /  X S','eyebrow')); nav.addSpacing(16); nav.addWidget(label('WORKSPACE','eyebrow'))
        self.navbuttons=[]
        for i,(glyph,name) in enumerate([('◈','Button mapping'),('▤','Profiles'),('◎','Device'),('≋','Activity'),('⌘','Macro Studio'),('⇄','App profiles'),('✥','Gestures'),('⚙','Settings'),('◉','Radial menu'),('▥','Diagnostics')]):
            b=button(f'{glyph}   {name}',lambda _=False,j=i:self.navigate(j),'nav'); b.setCheckable(True); b.setAccessibleName(name); nav.addWidget(b); self.navbuttons.append(b)
        nav.addStretch(); nav.addWidget(label('ENGINE','eyebrow')); self.rail_status=label('●  Paused','muted'); nav.addWidget(self.rail_status)
        nav.addSpacing(8); nav.addWidget(label('FLOW STUDIO  /  '+VERSION,'tiny'))
        workspace=QWidget(); self.workspace=workspace; shell.addWidget(workspace,1); content=QVBoxLayout(workspace); self.content=content; content.setContentsMargins(20,14,20,12); content.setSpacing(10)
        header=QFrame(); header.setObjectName("header"); top=QHBoxLayout(header); top.setContentsMargins(14,9,14,9); top.setSpacing(9); content.addWidget(header)
        dev=QVBoxLayout(); dev.setSpacing(3); dev.addWidget(label('AMKETTE  /  XS FLOW','eyebrow')); self.device=label('Scanning receiver…','device'); dev.addWidget(self.device); top.addLayout(dev,1)
        self.live_profile=label('Manual profile','tiny'); self.live_profile.setTextFormat(Qt.TextFormat.PlainText); self.live_profile.setWordWrap(True); self.live_profile.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred); dev.addWidget(self.live_profile)
        self.status=EngineStatus(); top.addWidget(self.status,0,Qt.AlignmentFlag.AlignVCenter)
        self.start_btn=button('▶  Start engine',self.start,'primary'); top.addWidget(self.start_btn); self.stop_btn=button('Stop',self.stop); top.addWidget(self.stop_btn)
        self.status.setFixedHeight(self.start_btn.sizeHint().height())
        self.stack=QStackedWidget(); self.transition=PageTransition(self.stack); content.addWidget(self.stack,1)
        self.build_mapping(); self.build_profiles(); self.build_device(); self.build_activity(); self.build_macro_studio(); self.build_app_profiles(); self.build_gestures(); self.build_settings(); self.build_radial(); self.build_diagnostics(); self.radial_overlay=Overlay(self)
        self.toast=Toast(workspace); content.addWidget(self.toast)
        safe=QFrame(); safe.setObjectName('safety'); sl=QVBoxLayout(safe); sl.setContentsMargins(12,8,12,8); sl.setSpacing(3)
        options=AdaptiveRow(720); self.safety_row=options; options.setSpacing(8)
        self.consent=QCheckBox('Enable device-specific interception'); options.addWidget(self.consent)
        self.verify_startup=QCheckBox('Run manual passthrough test'); self.verify_startup.setToolTip('Optional diagnostic. Fast start skips the manual event test after receiver identity and filter checks. Use this after driver or hardware changes.'); options.addWidget(self.verify_startup); sl.addLayout(options)
        disclaimer=label('Fast start by default · Amkette only · Emergency stop: Ctrl + Alt + F12','tiny'); disclaimer.setWordWrap(True); sl.addWidget(disclaimer); content.addWidget(safe)
        self.consent.toggled.connect(lambda checked: self.stop() if not checked else None)
        self.allow_launch=QCheckBox('Allow application / script launching this session'); self.allow_launch.setToolTip('Only enable for trusted macros, then restart the engine. Opens files, URLs or scripts with your Windows permissions. Not saved.'); sl.addWidget(self.allow_launch)
        self.allow_launch.toggled.connect(self.launch_permission_changed)
        self.logged.connect(self.log.appendPlainText); self.logged.connect(self.show_log_toast); self.logged.connect(self.diagnostic_log.event)
        self.combo.currentTextChanged.connect(self.switch_profile); self.selector.currentIndexChanged.connect(self.switch_trigger)
        self.editor.textChanged.connect(self.edited)
        if self.prefs['active_profile'] in self.profiles: self.combo.setCurrentText(self.prefs['active_profile'])
        self.switch_profile(self.combo.currentText()); self.switch_trigger(0); self.navigate(0)
        self.timer=QTimer(self); self.timer.timeout.connect(self.refresh); self.timer.start(2000); self.refresh()
        self.focus_timer=QTimer(self); self.focus_timer.timeout.connect(self.refresh_focus); self.focus_timer.start(400); self.refresh_focus()
        # Use a local vector-style brand icon; no external asset dependencies.
        pix=QPixmap(48,48); pix.fill(Qt.GlobalColor.transparent)
        r=QSvgRenderer(QByteArray(b'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><rect x="1" y="1" width="46" height="46" rx="11" fill="#1a2026"/><path d="M14 12H36V18H21V23H32V29H21V36H14Z" fill="#b6f36b"/></svg>')); p=QPainter(pix); r.render(p); p.end(); icon=QIcon(pix); self.setWindowIcon(icon)
        self.tray=QSystemTrayIcon(icon,self); menu=QMenu(self); menu.addAction('Open FLOW Studio',self.open_window); self.tray_start=menu.addAction('Start macros',self.tray_resume); self.tray_stop=menu.addAction('Pause macros',self.stop); menu.addAction('Cancel running macros',self.engine.cancel_macros); menu.addSeparator(); menu.addAction('Quit FLOW Studio',self.quit_app); self.tray.setContextMenu(menu); self.tray.activated.connect(self.tray_activated); self.tray.show()
        if self.load_error: self.logged.emit('Could not load profiles: '+self.load_error+' (using defaults; original file preserved until Save).')
        self.logged.emit('Workspace ready. Engine disabled by default.')
        self.chrome=Chrome(self,root); self.adapt_workspace(); self.chrome.update()
        if self.prefs_error: self.logged.emit('Application settings not loaded: '+self.prefs_error)
        self.restore_preferences()
        self.watchdog=Watchdog(self.engine)
        self.metrics_timer=QTimer(self); self.metrics_timer.timeout.connect(self.refresh_metrics); self.metrics_timer.start(1000)
        if self.crash_marker.previous_unclean or self.crash_marker.error: self.logged.emit('Recovery: previous session unclean or marker unavailable. Automatic startup disabled.')
        self.set_engine_status()
    def build_settings(self):
        l=self.page(); self.settings_page=Settings(self); l.addWidget(self.settings_page,1)
    def restore_preferences(self):
        for key,widget in [('smart_profiles',self.apps.auto),('gestures',self.gestures.enabled),('live_dpi',self.hardware.live),('manual_verification',self.verify_startup)]:
            if widget.isEnabled(): widget.setChecked(self.prefs[key])
    def finish_launch(self,autostart=False):
        self.configure_hotkey()
        if os.name=='nt' and (getattr(self,'first_installed_launch',False) or not setup_verified(STORE.parent)):
            self.logged.emit('Driver setup required: automatic engine start skipped.')
            self.open_window()
            if not autostart: self.open_driver_setup()
            return
        if getattr(self,'first_installed_launch',False):
            self.logged.emit('First launch of packaged release: automatic engine start skipped. Verify the receiver and start manually.')
            self.open_window(); return
        if self.prefs['auto_engine']:
            if self.crash_marker.previous_unclean or self.crash_marker.error:
                self.logged.emit('Recovery: automatic engine startup blocked; start manually.'); self.open_window(); return
            unavailable=(self.load_error or self.prefs_error or not STORE.exists() or not self.present or self.prefs['active_profile'] not in self.profiles or (self.prefs['smart_profiles'] and not self.apps.auto.isChecked()) or (self.prefs['gestures'] and not self.gestures.enabled.isChecked()))
            if unavailable:
                self.logged.emit('Automatic start skipped: receiver, saved profile or saved configuration unavailable. Start manually when ready.')
                self.open_window(); return
            self.consent.setChecked(True); self.start()
            if not self.engine.enabled: self.open_window(); return
        if autostart and self.prefs['start_in_tray'] and QSystemTrayIcon.isSystemTrayAvailable() and not (self.engine.enabled and self.verify_startup.isChecked()):
            self.hide()
    def open_driver_setup(self):
        if getattr(self,'driver_setup_open',False): return
        if self.studio.recording or self.engine.running:
            QMessageBox.information(self,'Driver setup','Stop the engine and recording before driver setup.'); return
        self.reconnect.disarm(); self.driver_setup_open=True
        try: DriverSetup(self, STORE.parent).exec()
        finally: self.driver_setup_open=False
    def open_window(self):
        if self.isMinimized(): self.showNormal()
        else: self.show()
        self.raise_(); self.activateWindow()
    def tray_activated(self,reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,QSystemTrayIcon.ActivationReason.DoubleClick): self.open_window()
    def tray_resume(self):
        if self.engine.running or self.studio.recording: return
        if not self.consent.isChecked(): self.open_window()
        self.start()
        if not self.engine.enabled: self.open_window()
    def quit_app(self):
        self.quitting=True; self.open_window()
        if not self.close(): self.quitting=False
    def configure_hotkey(self):
        self.release_hotkey()
        if not self.prefs['pause_hotkey'] or os.name!='nt': return
        user32=ctypes.windll.user32
        register=user32.RegisterHotKey; register.argtypes=[wintypes.HWND,ctypes.c_int,wintypes.UINT,wintypes.UINT]; register.restype=wintypes.BOOL
        hwnd=int(self.winId())
        if register(hwnd,0x464C,0x4003,0x79): self.hotkey_hwnd=hwnd
        else: self.logged.emit('Global pause shortcut unavailable (Ctrl+Alt+F10 may already be registered). Use tray Pause or Ctrl+Alt+F12.')
    def release_hotkey(self):
        if self.hotkey_hwnd is not None:
            fn=ctypes.windll.user32.UnregisterHotKey; fn.argtypes=[wintypes.HWND,ctypes.c_int]; fn.restype=wintypes.BOOL
            fn(self.hotkey_hwnd,0x464C); self.hotkey_hwnd=None
    def nativeEvent(self,eventType,message):
        if getattr(self,'hotkey_hwnd',None) is not None and bytes(eventType)==b'windows_generic_MSG':
            msg=wintypes.MSG.from_address(int(message))
            if msg.message==0x0312 and msg.wParam==0x464C:
                QTimer.singleShot(0,self.stop); return True,0
        return super().nativeEvent(eventType,message)
    def export_profiles(self):
        self.stash()
        path,_=QFileDialog.getSaveFileName(self,'Export profiles',str(Path.home()/'flow_profiles.json'),'JSON (*.json)')
        if not path: return
        try:
            target=Path(path)
            if target.resolve() in {(STORE.parent/name).resolve() for name in ('profiles.json','macro_library.json','app_profiles.json','gestures.json','hardware_settings.json','application_settings.json','radial_profiles.json')}: raise ValueError('Choose a location outside the live configuration files.')
            settings.validate_profiles(self.profiles,TRIGGERS,parse_macro); settings.atomic_json(target,self.profiles)
            self.toast.notify('Profiles exported','success')
        except Exception as e: QMessageBox.warning(self,'Export failed',str(e))
    def import_profiles(self):
        path,_=QFileDialog.getOpenFileName(self,'Import profiles','','JSON (*.json)')
        if not path: return
        try:
            incoming=settings.read_profiles(Path(path),TRIGGERS,parse_macro); self.stash()
            collisions=[name for name in incoming if name in self.profiles]
            message='Merge '+str(len(incoming))+' profile(s) into your current profiles? Imported macros can execute actions when triggered.'
            if collisions: message+='\n\nSame-name profiles will be replaced: '+', '.join(collisions)
            if self.dirty: message+='\n\nCurrent unsaved edits will also be saved, except replaced profiles.'
            if QMessageBox.question(self,'Confirm profile import',message,QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
            self.stop()
            if self.engine.running: raise RuntimeError('Engine still stopping; retry import.')
            merged={**self.profiles,**incoming}; settings.validate_profiles(merged,TRIGGERS,parse_macro)
            settings.backup_profiles(STORE); settings.atomic_json(STORE,merged)
            self.profiles=merged; self.load_error=None; self.dirty=False; self.save_btn.setText('Save changes')
            self.combo.blockSignals(True)
            try: self.combo.clear(); self.combo.addItems(self.profiles); self.combo.setCurrentText(self.current)
            finally: self.combo.blockSignals(False)
            self.display_macro(); self.sync_profiles(); self.apps.refresh_choices(); self.gestures.refresh_choices(); self.settings_page.refresh_profiles(); self.studio.enter()
            self.logged.emit('Profiles imported: '+str(len(incoming))); self.toast.notify('Profiles imported','success')
        except Exception as e: QMessageBox.warning(self,'Import failed',str(e))
    def show_log_toast(self,message):
        result=toast_for_log(message)
        if result: self.toast.notify(*result)
    def adapt_workspace(self):
        if not hasattr(self,'workspace') or not hasattr(self,'mapping_row'): return
        width=self.workspace.width()-self.content.contentsMargins().left()-self.content.contentsMargins().right()
        if width<=0: return
        # During initialization, or when upgrading from older UI modules,
        # responsive rows may not exist yet. Adapt only available layouts.
        for row, available_width in (
            (getattr(self, 'mapping_row', None), width),
            (getattr(getattr(self, 'studio', None), 'body', None), width),
            (getattr(self, 'safety_row', None), width),
            (getattr(getattr(self, 'hardware', None), 'live_row', None), width-36),
            (getattr(getattr(self, 'radial', None), 'body', None), width),
        ):
            adapt = getattr(row, 'adapt', None)
            if callable(adapt) and available_width > 0:
                adapt(available_width)
    def resizeEvent(self,event):
        super().resizeEvent(event)
        if hasattr(self,'chrome'): self.chrome.update(); self.adapt_workspace(); QTimer.singleShot(0,self.adapt_workspace)
    def changeEvent(self,event):
        super().changeEvent(event)
        if hasattr(self,'chrome'):
            self.chrome.update()
            if self.titlebar is not None: self.titlebar.sync()
    def page(self):
        # Scroll only when needed on smaller displays.
        scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.Shape.NoFrame); scroll.setObjectName('pageScroll'); scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        w=QWidget(); w.setObjectName('page'); scroll.setWidget(w); l=QVBoxLayout(w); l.setContentsMargins(0,0,4,0); l.setSpacing(10); self.stack.addWidget(scroll); return l
    def build_mapping(self):
        l=self.page(); l.addWidget(heading('01  /  CONFIGURATION','Make it yours.','Configure your mouse, one control at a time.'))
        bar=QHBoxLayout(); self.profile_label=label('ACTIVE PROFILE','eyebrow'); bar.addWidget(self.profile_label); self.combo=QComboBox(); self.combo.addItems(self.profiles); bar.addWidget(self.combo,1); bar.addWidget(button('+ New',self.new_profile)); self.save_btn=button('Save changes',self.save,'primary'); bar.addWidget(self.save_btn); l.addLayout(bar)
        body=AdaptiveRow(810); self.mapping_row=body; l.addLayout(body,1)
        c,cl=card(); c.setMinimumWidth(345)
        cl.addWidget(label('01  /  NUMBERED HOTSPOTS','mapKicker'))
        cl.addWidget(label('Button map','cardTitle'))
        cl.addWidget(label('Select a marker or a control below.','muted'))
        self.map=MouseMap(); self.map.chosen.connect(self.select_trigger); cl.addWidget(self.map,1)
        cl.addWidget(label('PHYSICAL CONTROLS','eyebrow'))
        control_grid=QGridLayout(); control_grid.setSpacing(6); self.control_cards=[]
        for i,(name,subtitle) in enumerate(CONTROL_CARDS):
            control=QPushButton(f'{i+1}   {name}\n     {subtitle}'); control.setObjectName('controlCard')
            control.setCheckable(True); control.setCursor(Qt.CursorShape.PointingHandCursor); control.setMinimumHeight(43)
            control.setToolTip(REGIONS[i][0]+' — '+' / '.join(NAMES[n] for n in REGIONS[i][1]))
            control.clicked.connect(lambda _=False,j=i,w=control:self.choose_control(j,w))
            control_grid.addWidget(control,i//2,i%2); self.control_cards.append(control)
        cl.addLayout(control_grid)
        self.mapcaption=label('* Side-button order and F11 / Win+D physical location need verification.','tiny'); self.mapcaption.setWordWrap(True); cl.addWidget(self.mapcaption)
        body.addWidget(c,5)
        c,cl=card(); c.setMinimumWidth(325); body.addWidget(c,5)
        row=QHBoxLayout(); row.addWidget(label('Macro editor','cardTitle')); row.addStretch(); self.mapping_badge=label('DEFAULT','status'); row.addWidget(self.mapping_badge); cl.addLayout(row)
        self.selector=QComboBox(); self.selector.addItems([NAMES[t] for t in TRIGGERS]); cl.addWidget(self.selector)
        self.hint=label('','muted'); self.hint.setWordWrap(True); cl.addWidget(self.hint)
        self.editor=QPlainTextEdit(); self.editor.setObjectName('editor'); self.editor.setPlaceholderText('key ctrl+c\nwait 150\nkey ctrl+v'); self.editor.setMinimumHeight(112); cl.addWidget(self.editor,1)
        cl.addWidget(label('QUICK ACTIONS','eyebrow')); grid=QGridLayout(); grid.setSpacing(6); cl.addLayout(grid)
        for i,(title,code) in enumerate([('Copy','key ctrl+c'),('Paste','key ctrl+v'),('Screenshot','key win+shift+s'),('Mute','key mute'),('Play / pause','key play_pause'),('Clear','')]):
            grid.addWidget(button(title,lambda _=False,c=code:self.editor.setPlainText(c),'preset'),i//3,i%3)
        tip=label('One action per line · Blank = original behavior\nCommands: key, wait, text · More actions in Macro Studio','tiny'); tip.setWordWrap(True); cl.addWidget(tip)
    def build_profiles(self):
        l=self.page(); l.addWidget(heading('02  /  WORKSPACE','Profiles','Manage your saved button configurations. Switching profiles stops the engine.'))
        c,cl=card(); l.addWidget(c,1); cl.addWidget(label('Your profiles','cardTitle')); self.profile_list=QListWidget(); self.profile_list.setAlternatingRowColors(True); self.profile_list.itemDoubleClicked.connect(lambda item:self.activate_profile(item.text())); cl.addWidget(self.profile_list,1)
        r=QHBoxLayout(); r.addWidget(button('Activate selected',self.activate_selected,'primary')); r.addWidget(button('+ New profile',self.new_profile)); r.addWidget(button('Save all',self.save)); cl.addLayout(r); storage=label(str(STORE),'tiny'); storage.setWordWrap(True); cl.addWidget(storage)
    def build_device(self):
        l=self.page(); l.addWidget(heading('03  /  HARDWARE','Device','Live receiver telemetry, experimental battery reporting and local hardware preferences.'))
        self.hardware=Hardware(self,STORE.parent / 'hardware_settings.json'); l.addWidget(self.hardware,1)
    def build_activity(self):
        l=self.page(); l.addWidget(heading('04  /  DIAGNOSTICS','Activity','View macro execution, profile saves and engine messages.'))
        c,cl=card(); l.addWidget(c,1); r=QHBoxLayout(); r.addWidget(label('Session log','cardTitle')); r.addStretch(); self.log=QPlainTextEdit(); self.log.setReadOnly(True); self.log.setObjectName('editor'); self.log.document().setMaximumBlockCount(150); r.addWidget(button('Copy log',lambda: QApplication.clipboard().setText(self.log.toPlainText()))); r.addWidget(button('Cancel macros',self.engine.cancel_macros)); r.addWidget(button('Clear log',self.log.clear)); cl.addLayout(r); cl.addWidget(self.log,1)
    def build_macro_studio(self):
        l=self.page(); self.studio=MacroStudio(self,STORE.parent / 'macro_library.json'); l.addWidget(self.studio,1)
    def build_app_profiles(self):
        l=self.page(); self.apps=AppProfiles(self,STORE.parent / 'app_profiles.json'); l.addWidget(self.apps,1)
    def build_gestures(self):
        l=self.page(); self.gestures=Gestures(self,STORE.parent / 'gestures.json'); l.addWidget(self.gestures,1)
    def engine_log(self,message):
        # Worker callbacks are delivered to the UI via a Qt signal.
        self.logged.emit(message)
    def build_diagnostics(self):
        l=self.page(); self.diagnostics=Diagnostics(self); l.addWidget(self.diagnostics,1)
    def refresh_metrics(self):
        self.engine.metrics.resources(ram=working_set())
        if self.stack.currentIndex()==9 and self.isVisible(): self.diagnostics.update_metrics(self.engine.metrics.snapshot())
    def restore_backup(self):
        path,value=latest_valid_backup(STORE,TRIGGERS,parse_macro)
        if path is None:
            QMessageBox.information(self,'Recovery','No valid profile backup found. You can import a trusted profile file instead.'); return
        if QMessageBox.question(self,'Restore profile backup','Replace all current profiles with the latest valid backup? Unsaved mappings will be discarded; the previous file will be backed up. Other configuration files are unchanged.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
        self.stop()
        if self.engine.running: QMessageBox.warning(self,'Recovery','Wait for engine cleanup before restoring.'); return
        try:
            settings.backup_profiles(STORE); settings.atomic_json(STORE,value)
            self.profiles=value; self.load_error=None; self.dirty=False; self.current=self.current if self.current in value else next(iter(value))
            self.combo.blockSignals(True)
            try: self.combo.clear(); self.combo.addItems(value); self.combo.setCurrentText(self.current)
            finally: self.combo.blockSignals(False)
            self.display_macro(); self.sync_profiles(); self.apps.refresh_choices(); self.gestures.refresh_choices(); self.radial.refresh_choices(); self.settings_page.refresh_profiles(); self.studio.enter(); self.save_btn.setText('Save changes')
            self.logged.emit('Recovery: profile backup restored.'); self.toast.notify('Profile backup restored','success')
        except Exception as e: QMessageBox.warning(self,'Recovery failed',str(e))
    def build_radial(self):
        l=self.page(); self.radial=RadialPage(self,STORE.parent / 'radial_profiles.json'); l.addWidget(self.radial,1)
    def update_profile_mode(self):
        self.profile_label.setText('EDIT PROFILE' if self.apps.auto.isChecked() else 'ACTIVE PROFILE')
    def refresh_focus(self):
        if not hasattr(self,'apps'): return
        try: focus=self.foreground.snapshot()
        except Exception: focus=None
        self.apps.observe(focus)
        if not self.apps.auto.isChecked():
            message='Manual profile: '+str(self.current or '—')
        elif self.engine.enabled and self.engine.policy is not None:
            name=self.engine.policy.choose(focus)
            exe=exe_key(focus.exe) if name is not None else ''
            prefix='Live: ' if self.engine.ready else 'Testing: '
            message=(prefix+name+' · '+exe) if name is not None else prefix+'original input (no macro)'
        else:
            message='Automatic profiles · engine off'
        self.live_profile.setText(message); self.apps.live.setText(message)
    def navigate(self,index):
        if index!=4 and hasattr(self,'studio') and self.studio.recording: self.studio.finish_recording()
        self.transition.show(index)
        for i,b in enumerate(self.navbuttons): b.setChecked(i==index)
        if index==1: self.sync_profiles()
        if index==2: self.refresh()
        if index==4: self.studio.enter()
        if index==5: self.apps.refresh_choices(); self.refresh_focus()
        if index==6: self.gestures.refresh_choices()
        if index==7: self.settings_page.refresh_profiles()
        if index==8: self.radial.refresh_choices()
        if index==9: self.refresh_metrics()
    def stash(self):
        if self.current and self.trigger: self.profiles[self.current][self.trigger]=self.editor.toPlainText()
    def edited(self):
        if not self.loading: self.dirty=True; self.save_btn.setText('Save changes •')
        self.mapping_badge.setText('MAPPED' if self.editor.toPlainText().strip() else 'DEFAULT')
    def display_macro(self):
        self.loading=True
        try: self.editor.setPlainText(self.profiles[self.current].get(self.trigger,''))
        finally: self.loading=False
    def switch_profile(self,name):
        if not name or name not in self.profiles: return
        self.stash(); self.stop(); self.current=name
        if self.trigger: self.display_macro()
        self.sync_profiles()
    def choose_control(self,index,widget):
        self.sync_control_cards() # Keep previous selection if popup is dismissed.
        self.map.choose_region(index,widget.mapToGlobal(widget.rect().bottomLeft()))
        self.sync_control_cards()
    def sync_control_cards(self):
        active=self.map.selected_region()
        for i,control in enumerate(self.control_cards): control.setChecked(i==active)
    def select_trigger(self,index): self.selector.setCurrentIndex(index)
    def switch_trigger(self,index):
        if index<0: return
        self.stash(); self.trigger=TRIGGERS[index]; self.map.set_selected(index); self.sync_control_cards(); self.hint.setText(HINTS[self.trigger]); self.display_macro()
    def sync_profiles(self):
        self.profile_list.clear(); self.profile_list.addItems(self.profiles)
        if self.current in self.profiles: self.profile_list.setCurrentRow(list(self.profiles).index(self.current))
    def activate_selected(self):
        item=self.profile_list.currentItem()
        if item: self.activate_profile(item.text())
    def activate_profile(self,name): self.combo.setCurrentText(name); self.navigate(0)
    def new_profile(self):
        name,ok=QInputDialog.getText(self,'New profile','Profile name')
        if not ok: return
        name=name.strip()
        if not name or name in self.profiles: QMessageBox.information(self,'Profile name','Enter a unique, nonempty name.'); return
        self.profiles[name]={}; self.combo.addItem(name); self.combo.setCurrentText(name); self.apps.refresh_choices(); self.dirty=True; self.save_btn.setText('Save changes •'); self.navigate(0)
    def save(self):
        if self.engine.running: self.stop()
        self.stash()
        if self.load_error:
            if QMessageBox.question(self,'Unreadable profile file','The original profile file could not be loaded. Save these mappings instead? A copy of the original will be kept. To restore a valid backup instead, choose No and open Diagnostics.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return False
            try: settings.backup_profiles(STORE)
            except Exception as e: QMessageBox.warning(self,'Backup failed',str(e)); return False
        try:
            for mapping in self.profiles.values():
                for v in mapping.values(): parse_macro(v)
            if self.engine.running: raise RuntimeError('Engine still stopping; retry save.')
            changed=True
            if STORE.exists():
                try: changed=json.loads(STORE.read_text(encoding='utf-8'))!=self.profiles
                except Exception: pass
            if changed:
                if self.prefs['auto_backup']: settings.backup_profiles(STORE)
                settings.atomic_json(STORE,self.profiles)
            self.load_error=None
            self.engine.configure(self.profiles[self.current]); self.dirty=False; self.save_btn.setText('Save changes'); self.logged.emit('Profile saved: '+self.current); return True
        except Exception as e: QMessageBox.warning(self,'Invalid macro or save error',str(e)); return False
    def set_engine_status(self):
        active=self.engine.enabled; ready=self.engine.ready
        previous=self.status.property('state')
        self.status.setText('ACTIVE' if active and ready else 'STARTING' if active else 'PAUSED')
        self.status.setAccessibleName('Engine status: '+self.status.text().lower())
        state='active' if active and ready else 'testing' if active else 'off'
        if self.status.property('state')!=state:
            self.status.setProperty('state',state); self.status.style().unpolish(self.status); self.status.style().polish(self.status); self.status.update()
        if state=='active' and previous!='active' and hasattr(self,'toast'): self.toast.notify('Engine active · Amkette receiver only','success')
        self.rail_status.setText('●  Amkette only' if active and ready else '●  Input test' if active else '●  Paused')
        self.rail_status.setStyleSheet('color:#b6f36b;' if active and ready else 'color:#f0ad7b;' if active else 'color:#98a3ae;')
        recording=getattr(getattr(self,'studio',None),'recording',False)
        self.start_btn.setEnabled(not recording and not active and not self.engine.running); self.stop_btn.setEnabled(recording or active or self.engine.running); self.verify_startup.setEnabled(not active and not self.engine.running)
        if hasattr(self,'tray_start'):
            self.tray_start.setEnabled(self.start_btn.isEnabled()); self.tray_stop.setEnabled(self.stop_btn.isEnabled()); self.tray.setToolTip('FLOW Studio · '+self.status.text())
    def launch_permission_changed(self,checked):
        if not checked:
            self.engine.allow_launch=False
            self.engine.cancel_macros()
        # Enabling takes effect only on the next explicit engine start.
    def start(self):
        if getattr(self,'driver_setup_open',False): return
        if getattr(getattr(self,'studio',None),'recording',False): return
        if os.name=='nt' and not setup_verified(STORE.parent):
            self.open_window(); self.open_driver_setup(); return
        if not self.present or not self.consent.isChecked(): QMessageBox.warning(self,'Start blocked','Connect receiver and explicitly enable device-specific interception.'); return
        self.stop()
        if self.save():
            try:
                if self.apps.auto.isChecked(): self.apps.configure()
                self.gestures.configure()
                self.radial.configure()
                self.engine.verify_startup=self.verify_startup.isChecked()
                self.engine.allow_launch=self.allow_launch.isChecked()
                self.logged.emit('Starting '+('automatic profile' if self.apps.auto.isChecked() else 'device-specific')+' engine.')
                self.engine.start(); self.reconnect.arm()
            except Exception as e: self.stop(); QMessageBox.warning(self,'Driver error',str(e))
        self.set_engine_status()
    def stop(self):
        self.reconnect.disarm()
        if getattr(getattr(self,'studio',None),'recording',False): self.studio.finish_recording()
        was_active=self.engine.enabled; self.engine.stop(); self.set_engine_status()
        if hasattr(self,'radial_overlay'): self.radial_overlay.hide()
        if was_active: self.logged.emit('Engine stopped.')
    def refresh(self):
        observed=None
        try:
            devices=scan(); observed=(True if all(sum(d.get('usage_page')==1 and d.get('usage')==u for d in devices)==1 for u in (2,6)) else None if devices else False); self.present=bool(devices); self.device.setText(f'●  Connected  ·  {len(devices)} HID collections' if devices else '○  Receiver disconnected'); self.device.setStyleSheet('color:#b6f36b;' if devices else 'color:#f0ad7b;')
            self.hardware.observe(devices)
        except Exception as e:
            self.present=False; self.device.setText('○  Detection error'); self.hardware.observe([],str(e))
        m=self.engine.metrics.snapshot()
        permitted=bool(self.prefs.get('auto_reconnect') and self.consent.isChecked() and not self.verify_startup.isChecked() and not self.studio.recording and not self.quitting and not self.dirty and not self.apps.dirty())
        if observed is False and self.engine.running and not self.engine.cancel.is_set():
            self.engine.request_stop('receiver_missing'); self.logged.emit('Receiver disconnected; stop requested.')
        elif observed is None and self.engine.running and not self.engine.cancel.is_set():
            self.engine.request_stop('capture_error')
        m=self.engine.metrics.snapshot()
        if self.reconnect.observe(observed,self.engine.running,m['was_ready'],m['stop_reason'],permitted):
            # Reuse the already validated running configuration, never save UI drafts or launch scripts.
            try:
                self.engine.allow_launch=False; self.allow_launch.setChecked(False)
                self.engine.metrics.inc('reconnect_attempts'); self.engine.restart_after_disconnect(); self.reconnect.arm(); self.logged.emit('Receiver reconnected; fresh identity and filter checks requested.')
            except Exception:
                self.reconnect.disarm(); self.logged.emit('Receiver reconnection failed; start manually.')
        self.set_engine_status()
    def shutdown_session(self,*_):
        self.reconnect.disarm(); self.engine.stop(); self.radial_overlay.hide(); ok=self.hardware.shutdown(); self.release_hotkey()
        if hasattr(self,'watchdog'): self.watchdog.close()
        if not self.engine.running and ok: self.crash_marker.clean()
        self.diagnostic_log.close()
    def closeEvent(self,event):
        if getattr(self,'driver_setup_open',False):
            event.ignore(); return
        if not self.quitting and self.prefs['close_to_tray'] and QSystemTrayIcon.isSystemTrayAvailable() and not self.studio.recording:
            self.hide(); event.ignore(); return
        if self.studio.recording: self.studio.finish_recording()
        if self.studio.has_draft() and not self.studio.discard_ok(): event.ignore(); return
        if self.dirty and self.apps.dirty():
            reply=QMessageBox.question(self,'Unsaved changes','Save both profile edits and application rules before closing?',QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Save)
            if reply==QMessageBox.StandardButton.Cancel or (reply==QMessageBox.StandardButton.Save and not self.apps.save()): event.ignore(); return
        elif self.dirty:
            reply=QMessageBox.question(self,'Unsaved changes','Save your changes before closing?',QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Save)
            if reply==QMessageBox.StandardButton.Cancel or (reply==QMessageBox.StandardButton.Save and not self.save()): event.ignore(); return
        elif self.apps.dirty():
            reply=QMessageBox.question(self,'Unsaved app rules','Save application rules before closing?',QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Save)
            if reply==QMessageBox.StandardButton.Cancel or (reply==QMessageBox.StandardButton.Save and not self.apps.save()): event.ignore(); return
        self.stop()
        if self.engine.running:
            QMessageBox.warning(self,'Engine stopping','The driver is still shutting down. Please retry closing.'); event.ignore(); return
        if not self.hardware.shutdown():
            QMessageBox.information(self,'Status query in progress','Periodic telemetry is off. A HID worker is still finishing. Retry closing once it has completed.'); event.ignore(); return
        self.release_hotkey(); self.tray.hide(); self.watchdog.close(); self.crash_marker.clean(); self.diagnostic_log.close(); event.accept()

STYLE='''
QWidget { color:#e6e9ed; font-family:"Segoe UI",sans-serif; font-size:13px; }
QWidget#root,QWidget#page,QScrollArea#pageScroll { background:#101419; }
QFrame#header {background:#171d23;border:1px solid #29343e;border-radius:12px;}
QLabel#status[state="active"] {background:#253523;border-color:#49633a;color:#b6f36b;}
QLabel#status[state="testing"] {background:#372c23;border-color:#6b503a;color:#f0ad7b;}
QLabel#status[state="off"] {background:#202830;border-color:#36414a;color:#a8b2bd;}
QFrame#rail { background:#151a20; border-right:1px solid #292f36; }
QLabel#brand {font-size:34px;font-weight:800;color:#f4f7f9;}
QLabel#mapKicker {font-size:10px;font-weight:700;color:#b6f36b;}
QLabel#eyebrow {font-size:10px;font-weight:700;color:#8e9ba6;}
QLabel#pageTitle {font-size:32px;font-weight:700;color:#f5f7fa;}
QLabel#cardTitle {font-size:17px;font-weight:600;color:#f1f4f6;}
QLabel#muted {color:#a3adb7;font-size:12px;}
QLabel#tiny {color:#8996a2;font-size:11px;}
QLabel#device {font-size:13px;font-weight:600;}
QLabel#status {background:#262d32;border:1px solid #39424a;border-radius:8px;padding:0 10px 0 26px;color:#c3ced6;font-size:11px;font-weight:700;}
QFrame#card {background:#191f26;border:1px solid #303840;border-radius:14px;}
QFrame#safety {background:#171e20;border:1px solid #33423b;border-radius:10px;}
QPushButton {background:#242c34;border:1px solid #3b4651;border-radius:7px;padding:9px 13px;font-weight:600;color:#e3e9ed;}
QPushButton:hover {background:#303c46;border-color:#65727f;}
QPushButton:pressed {background:#192027;}
QPushButton:focus,QComboBox:focus,QLineEdit:focus,QPlainTextEdit:focus,QSpinBox:focus {border:1px solid #779c54;}
QPushButton:disabled {background:#1a2025;color:#67717b;border-color:#2d353e;}
QPushButton#primary {background:#b6f36b;color:#15200d;border:1px solid #b6f36b;font-weight:700;}
QPushButton#primary:hover {background:#cdfa9a;}
QPushButton#primary:disabled {background:#34412b;border-color:#34412b;color:#85947a;}
QPushButton#nav {text-align:left;background:transparent;border:1px solid transparent;padding:11px 9px;color:#a8b2bd;}
QPushButton#nav:hover {background:#252d33;}
QPushButton#nav:checked {background:#263426;border:1px solid #40553a;color:#b6f36b;}
QPushButton#controlCard {text-align:left;background:#1c242c;border:1px solid #303b45;border-radius:6px;padding:4px 6px;font-size:11px;font-weight:500;}
QPushButton#controlCard:hover {background:#26332b;border-color:#69874f;}
QPushButton#controlCard:checked {background:#263426;border-color:#557641;color:#b6f36b;}
QPushButton#preset {padding:6px 7px;font-size:11px;font-weight:500;}
QComboBox,QPlainTextEdit,QListWidget,QTableWidget,QLineEdit,QSpinBox {background:#11171d;border:1px solid #35414c;border-radius:7px;padding:7px;selection-background-color:#40573a;selection-color:#edfbe4;}
QComboBox {padding:8px 10px;min-height:18px;}
QComboBox::drop-down {border:0;width:25px;}
QComboBox::down-arrow {image:url("__FLOW_CHEVRON__");width:14px;height:14px;}
QComboBox QAbstractItemView {background:#202831;color:#e6e9ed;selection-background-color:#40573a;outline:0;}
QPlainTextEdit#editor {font-family:Consolas,"Courier New",monospace;font-size:13px;}
QListWidget::item {padding:10px;border-radius:5px;}
QListWidget::item:hover {background:#29343e;}
QTableWidget::item {padding:5px;}
QTableWidget::item:selected {background:#40573a;color:#edfbe4;}
QMenu {padding:5px;border:1px solid #3c4852;border-radius:7px;}
QMenu::item {padding:8px 18px;border-radius:4px;}
QMenu::item:selected {background:#40573a;color:#edfbe4;}
QScrollArea {border:0;}
QScrollBar:horizontal {background:#151a20;height:9px;border:0;}
QScrollBar::handle:horizontal {background:#3c4852;min-width:22px;border-radius:4px;}
QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal {width:0;}
QListWidget::item:selected {background:#40573a;color:#edfbe4;}
QHeaderView::section {background:#242c34;color:#9eaab4;padding:7px;border:0;border-bottom:1px solid #3a444e;font-weight:600;}
QTableWidget {gridline-color:#29323a;}
QCheckBox {font-weight:600;color:#d8e3d3;spacing:8px;}
QCheckBox::indicator {width:15px;height:15px;background:#101419;border:1px solid #71806b;border-radius:4px;}
QCheckBox::indicator:checked {background:#b6f36b;border:3px solid #455c30;}
QScrollBar:vertical {background:#151a20;width:9px;margin:0;border:0;}
QScrollBar::handle:vertical {background:#3c4852;min-height:22px;border-radius:4px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:none;}
QToolTip,QMenu,QMessageBox,QInputDialog {background:#202830;color:#e6e9ed;}
'''

PREMIUM_STYLE="""
QWidget {font-size:13px;}
QWidget#root {background:#10151b;border:1px solid #34404a;}
QFrame#titleBar {background:#131a21;border-bottom:1px solid #29343d;}
QLabel#windowMark {background:#b6f36b;color:#122011;border-radius:7px;font-size:16px;font-weight:900;}
QLabel#windowCaption {color:#b6c3cc;font-size:12px;font-weight:600;}
QPushButton#windowButton,QPushButton#windowClose {border:0;border-radius:5px;background:transparent;padding:0;font-size:20px;font-weight:400;}
QPushButton#windowButton:hover {background:#2c3944;}
QPushButton#windowClose:hover {background:#a93644;color:white;}
QFrame#rail {background:#141b22;border-right:1px solid #26323b;}
QLabel#brand {font-size:38px;}
QLabel#pageTitle {font-size:29px;font-weight:700;}
QLabel#eyebrow {color:#9caeba;}
QFrame#header {background:#19232c;border:1px solid #2e3d48;border-radius:12px;}
QFrame#card {background:#192129;border:1px solid #303e49;border-radius:13px;}
QFrame#safety {background:#16201e;border:1px solid #36473b;border-radius:10px;}
QPushButton {background:#232e38;border:1px solid #394956;border-radius:8px;padding:7px 11px;min-height:16px;}
QPushButton:hover {background:#2c3b46;border-color:#68858d;}
QPushButton:pressed {background:#151d24;}
QPushButton#nav {padding:10px 10px;border-left:3px solid transparent;border-radius:7px;}
QPushButton#nav:checked {background:#24362b;border:1px solid #3d563b;border-left:3px solid #b6f36b;}
QPushButton#controlCard {padding:5px 8px;background:#202b34;}
QPushButton#preset {padding:5px 7px;}
QComboBox,QLineEdit,QSpinBox,QPlainTextEdit,QListWidget,QTableWidget {background:#111920;border-color:#33434f;border-radius:8px;padding:6px;}
QComboBox {padding:6px 12px 6px 9px;min-height:18px;}
QComboBox::drop-down {width:23px;}
QComboBox:hover,QLineEdit:hover,QSpinBox:hover {border-color:#58705d;}
QCheckBox {spacing:8px;padding:2px 0;}
QCheckBox::indicator {width:32px;height:18px;border:none;background:transparent;image:url("__FLOW_ASSETS__/toggle_off.svg");}
QCheckBox::indicator:checked {border:none;background:transparent;image:url("__FLOW_ASSETS__/toggle_on.svg");}
QCheckBox::indicator:disabled {image:url("__FLOW_ASSETS__/toggle_disabled.svg");}
QCheckBox::indicator:checked:disabled {image:url("__FLOW_ASSETS__/toggle_on_disabled.svg");}
QCheckBox:focus {outline:1px solid #78995b;}
QListWidget::item {padding:9px;}
QTableWidget {alternate-background-color:#18232b;gridline-color:#293943;}
QHeaderView::section {background:#23313b;padding:6px;color:#a9b9c4;border-bottom:1px solid #374754;}
QTabWidget::pane {border:1px solid #303e49;border-radius:10px;background:#141b22;top:-1px;}
QTabBar::tab {background:#19232c;color:#a8b6c0;border:1px solid #303e49;padding:9px 15px;margin-right:4px;border-top-left-radius:8px;border-top-right-radius:8px;}
QTabBar::tab:selected {color:#b6f36b;background:#26362b;border-bottom:2px solid #b6f36b;}
QTabBar::tab:hover {color:#e8f5dc;}
QFrame#toast {background:#213427;border:1px solid #537449;border-radius:9px;}
QFrame#toast[kind="info"] {background:#20303a;border-color:#435e72;}
QLabel#toastSymbol {color:#b6f36b;font-size:15px;font-weight:700;}
QScrollBar:vertical {width:8px;background:#141b22;}
QScrollBar::handle:vertical {background:#3d4e5a;}
"""

def configure_app(app):
    app.setStyle('Fusion')
    palette=QPalette()
    for role,color in {
        QPalette.ColorRole.Window:'#101419', QPalette.ColorRole.WindowText:'#e6e9ed',
        QPalette.ColorRole.Base:'#11171d', QPalette.ColorRole.AlternateBase:'#191f26',
        QPalette.ColorRole.Text:'#e6e9ed', QPalette.ColorRole.Button:'#242c34',
        QPalette.ColorRole.ButtonText:'#e6e9ed', QPalette.ColorRole.Highlight:'#40573a',
        QPalette.ColorRole.HighlightedText:'#edfbe4', QPalette.ColorRole.PlaceholderText:'#77848f',
        QPalette.ColorRole.ToolTipBase:'#202830', QPalette.ColorRole.ToolTipText:'#e6e9ed',
    }.items(): palette.setColor(role,QColor(color))
    app.setPalette(palette)
    app.setStyleSheet((STYLE + PREMIUM_STYLE).replace("__FLOW_CHEVRON__", (Path(__file__).resolve().parent / "assets" / "chevron.svg").as_posix()).replace("__FLOW_ASSETS__", (Path(__file__).resolve().parent / "assets").as_posix()))

def run_application():
    set_app_id()
    app=QApplication([arg for arg in sys.argv if arg!='--autostart'])
    app.setApplicationName('FLOW Studio'); app.setApplicationVersion(VERSION)
    app.setWindowIcon(QIcon(str(Path(__file__).resolve().parent/'assets'/'flow.ico')))
    configure_app(app)
    STORE.parent.mkdir(parents=True,exist_ok=True)
    lock=QLockFile(str(STORE.parent/'flowstudio.lock')); lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        if '--autostart' not in sys.argv: QMessageBox.information(None,'FLOW Studio','FLOW Studio is already running, or its lock could not be acquired. Check the system tray.')
        return 1
    try:
        with installer_guard():
            w=Window(); autostart='--autostart' in sys.argv
            w.first_installed_launch=first_frozen_launch(STORE.parent)
            if w.first_installed_launch or not (autostart and w.prefs['start_in_tray'] and QSystemTrayIcon.isSystemTrayAvailable() and not (w.prefs['auto_engine'] and w.prefs['manual_verification'])): w.show()
            app.aboutToQuit.connect(w.shutdown_session)
            app.commitDataRequest.connect(lambda *_: w.stop())
            QTimer.singleShot(0,lambda: w.finish_launch(autostart))
            return app.exec()
    finally:
        lock.unlock()

if __name__=='__main__':
    sys.exit(probe_receiver() if sys.argv[1:]==['--driver-check'] else run_application())
