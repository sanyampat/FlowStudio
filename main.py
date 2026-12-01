import sys
import json
import os
from pathlib import Path
from PySide6.QtCore import Qt, Signal, QTimer, QByteArray, QRectF, QPointF
from PySide6.QtGui import QPainter, QIcon, QPixmap, QColor, QPalette, QPainterPath, QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame, QVBoxLayout, QHBoxLayout,
    QGridLayout, QLabel, QPushButton, QComboBox, QPlainTextEdit, QListWidget,
    QMessageBox, QInputDialog, QCheckBox, QSystemTrayIcon, QMenu, QStackedWidget,
    QSizePolicy, QScrollArea, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView,
)
from core.engine import Engine, TRIGGERS, parse_macro
from core.device import scan

STORE = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'FlowStudio' / 'profiles.json'
DEFAULT = {'Default': {}, 'Productivity': {'Side X1': 'key ctrl+c', 'Side X2': 'key ctrl+v', 'F11 mode': 'key win+shift+s', 'Win+D mode': 'key win+v'}}
NAMES = {'Side X1':'Side button 1','Side X2':'Side button 2','Middle click':'Middle click','Wheel up':'Scroll up','Wheel down':'Scroll down','Thumb left':'Thumb wheel left','Thumb right':'Thumb wheel right','F11 mode':'Extra button · F11','Win+D mode':'Extra button · Win+D'}
HINTS = {'Side X1':'First Windows XButton event. Front-side location is provisional; verify by testing.', 'Side X2':'Second Windows XButton event. Rear-side location is provisional; verify by testing.', 'Middle click':'Press the vertical scroll wheel.', 'Wheel up':'Rotate the vertical wheel upward.', 'Wheel down':'Rotate the vertical wheel downward.', 'Thumb left':'Horizontal wheel event in the left direction.', 'Thumb right':'Horizontal wheel event in the right direction.', 'F11 mode':'Extra button in full-screen mode. Global F11 is affected.', 'Win+D mode':'Extra button in desktop mode. Global Win+D is affected.'}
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

def card():
    f = QFrame(); f.setObjectName('card')
    l = QVBoxLayout(f); l.setContentsMargins(18,16,18,16); l.setSpacing(10)
    return f,l

def heading(kicker, title, description=''):
    w = QWidget(); l=QVBoxLayout(w); l.setContentsMargins(0,0,0,0); l.setSpacing(3)
    l.addWidget(label(kicker,'eyebrow')); l.addWidget(label(title,'pageTitle'))
    if description:
        d=label(description,'muted'); d.setWordWrap(True); l.addWidget(d)
    return w

# Direct highlights on the user's actual Amkette product image.
# Coordinates refer to the 1240 x 1240 reference view, not to widget pixels.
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
# The original 2048-square transparent image was cropped to its alpha bounds.
SOURCE_SCALE = 2048 / 1240
CROP_X, CROP_Y = 256, 660

class MouseMap(QWidget):
    chosen = Signal(int)
    def __init__(self):
        super().__init__()
        self.selected = 0
        self.hovered = None
        self.photo = QPixmap(str(Path(__file__).resolve().parent / 'assets' / 'xs_flow.png'))
        self.setMinimumHeight(225)
        self.setMouseTracking(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName('Mouse control map; use the macro trigger dropdown for keyboard navigation')
        self.setAccessibleDescription('Select a physical control. Wheels and the extra button offer multiple triggers. Side button order and extra button location are provisional.')

    def bounds(self):
        if self.photo.isNull():
            return QRectF()
        scale = min(max(0, self.width()-14)/self.photo.width(),
                    max(0, self.height()-20)/self.photo.height())
        w, h = self.photo.width()*scale, self.photo.height()*scale
        return QRectF((self.width()-w)/2, (self.height()-h)/2, w, h)

    def region_path(self, index):
        b = self.bounds()
        path = QPainterPath()
        if b.isEmpty():
            return path
        scale = b.width()/self.photo.width()
        for j,(x,y) in enumerate(REGIONS[index][2]):
            point = QPointF(b.x()+(x*SOURCE_SCALE-CROP_X)*scale,
                            b.y()+(y*SOURCE_SCALE-CROP_Y)*scale)
            if j == 0: path.moveTo(point)
            else: path.lineTo(point)
        path.closeSubpath()
        return path

    def selected_region(self):
        trigger = TRIGGERS[self.selected]
        return next((i for i,(_,names,_) in enumerate(REGIONS) if trigger in names), None)

    def paintEvent(self,event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self.photo.isNull():
            p.setPen(QColor('#a3adb7'))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, 'Mouse image missing\nUse the trigger dropdown')
            p.end()
            return
        p.drawPixmap(self.bounds(), self.photo, QRectF(self.photo.rect()))
        selected = self.selected_region()
        for i in range(len(REGIONS)):
            path = self.region_path(i)
            active, hover = i == selected, i == self.hovered
            if active or hover:
                # Soft halo with an exact polygon outline, not a rectangular hitbox.
                p.setBrush(Qt.BrushStyle.NoBrush)
                for width, alpha in [(9,18),(6,32),(4,50)]:
                    glow = QColor(ACCENT); glow.setAlpha(alpha)
                    p.setPen(QPen(glow,width,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
                    p.drawPath(path)
            outline = QColor(ACCENT if active or hover else '#d0dce4')
            outline.setAlpha(255 if active or hover else 130)
            fill = QColor(ACCENT if active or hover else '#d0dce4')
            fill.setAlpha(82 if active else 48 if hover else 12)
            p.setPen(QPen(outline,2 if active or hover else 1.15,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
            p.setBrush(fill)
            p.drawPath(path)
        p.end()

    def region_at(self, position):
        for i in range(len(REGIONS)):
            if self.region_path(i).contains(position):
                return i
        return None

    def mouseMoveEvent(self,event):
        index = self.region_at(event.position())
        if index != self.hovered:
            self.hovered = index
            self.setCursor(Qt.CursorShape.PointingHandCursor if index is not None else Qt.CursorShape.ArrowCursor)
            if index is None:
                self.setToolTip('')
            else:
                title, names, _ = REGIONS[index]
                self.setToolTip(title + '\n' + ' / '.join(NAMES[n] for n in names))
            self.update()

    def leaveEvent(self,event):
        self.hovered = None
        self.unsetCursor()
        self.setToolTip('')
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self,event):
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(event)
        index = self.region_at(event.position())
        if index is None:
            return
        title, names, _ = REGIONS[index]
        if len(names) == 1:
            self.chosen.emit(TRIGGERS.index(names[0]))
            return
        menu = QMenu(self)
        header = menu.addAction(title)
        header.setEnabled(False)
        menu.addSeparator()
        choices = {}
        for name in names:
            action = menu.addAction(NAMES[name])
            action.setCheckable(True)
            action.setChecked(TRIGGERS[self.selected] == name)
            choices[action] = name
        result = menu.exec(event.globalPosition().toPoint())
        if result in choices:
            self.chosen.emit(TRIGGERS.index(choices[result]))
        self.hovered = None
        self.update()

    def set_selected(self,index):
        self.selected = index
        self.update()

class Window(QMainWindow):
    logged=Signal(str)
    def __init__(self):
        super().__init__(); self.setWindowTitle('FLOW Studio — XS Series'); self.resize(1080,720); self.setMinimumSize(920,620)
        self.profiles=json.loads(json.dumps(DEFAULT)); self.load_error=None
        try:
            if STORE.exists():
                p=json.loads(STORE.read_text()); assert isinstance(p,dict) and p
                for name,m in p.items():
                    assert isinstance(name,str) and isinstance(m,dict)
                    for k,v in m.items(): assert k in TRIGGERS and isinstance(v,str); parse_macro(v)
                self.profiles=p
        except Exception as e: self.load_error=str(e) or 'Invalid profile file'
        self.engine=Engine(self.logged.emit); self.current=None; self.trigger=None; self.present=False; self.dirty=False; self.loading=False
        root=QWidget(); root.setObjectName('root'); self.setCentralWidget(root)
        shell=QHBoxLayout(root); shell.setContentsMargins(0,0,0,0); shell.setSpacing(0)
        rail=QFrame(); rail.setObjectName('rail'); rail.setFixedWidth(184); shell.addWidget(rail)
        nav=QVBoxLayout(rail); nav.setContentsMargins(14,23,14,18); nav.setSpacing(7)
        brand=label('FLOW<span style="color:#b6f36b">.</span>','brand'); brand.setTextFormat(Qt.TextFormat.RichText); nav.addWidget(brand)
        nav.addWidget(label('S T U D I O  /  X S','eyebrow')); nav.addSpacing(24); nav.addWidget(label('WORKSPACE','eyebrow'))
        self.navbuttons=[]
        for i,(glyph,name) in enumerate([('◈','Button mapping'),('▤','Profiles'),('◎','Device'),('≋','Activity')]):
            b=button(f'{glyph}   {name}',lambda _=False,j=i:self.navigate(j),'nav'); b.setCheckable(True); nav.addWidget(b); self.navbuttons.append(b)
        nav.addStretch(); nav.addWidget(label('ENGINE','eyebrow')); self.rail_status=label('●  Paused','muted'); nav.addWidget(self.rail_status)
        nav.addSpacing(8); nav.addWidget(label('FLOW Studio  /  0.3 UI','tiny'))
        workspace=QWidget(); shell.addWidget(workspace,1); content=QVBoxLayout(workspace); content.setContentsMargins(22,18,22,14); content.setSpacing(12)
        top=QHBoxLayout(); top.setSpacing(12); content.addLayout(top)
        dev=QVBoxLayout(); dev.setSpacing(3); dev.addWidget(label('AMKETTE  /  XS FLOW','eyebrow')); self.device=label('Scanning receiver…','device'); dev.addWidget(self.device); top.addLayout(dev,1)
        self.status=label('ENGINE OFF','status'); top.addWidget(self.status)
        self.start_btn=button('▶  Start engine',self.start,'primary'); top.addWidget(self.start_btn); self.stop_btn=button('Stop',self.stop); top.addWidget(self.stop_btn)
        self.stack=QStackedWidget(); content.addWidget(self.stack,1)
        self.build_mapping(); self.build_profiles(); self.build_device(); self.build_activity()
        safe=QFrame(); safe.setObjectName('safety'); sl=QVBoxLayout(safe); sl.setContentsMargins(12,8,12,8); sl.setSpacing(3)
        self.consent=QCheckBox('Enable global input remapping'); sl.addWidget(self.consent)
        disclaimer=label('Affects other keyboards and mice  ·  Emergency pause: Ctrl + Alt + F12','tiny'); disclaimer.setWordWrap(True); sl.addWidget(disclaimer); content.addWidget(safe)
        self.consent.toggled.connect(lambda checked: self.stop() if not checked else None)
        self.logged.connect(self.log.appendPlainText)
        self.combo.currentTextChanged.connect(self.switch_profile); self.selector.currentIndexChanged.connect(self.switch_trigger)
        self.editor.textChanged.connect(self.edited)
        self.switch_profile(self.combo.currentText()); self.switch_trigger(0); self.navigate(0)
        self.timer=QTimer(self); self.timer.timeout.connect(self.refresh); self.timer.start(2000); self.refresh()
        # Use a local vector-style brand icon; no external asset dependencies.
        pix=QPixmap(48,48); pix.fill(Qt.GlobalColor.transparent)
        r=QSvgRenderer(QByteArray(b'<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><rect x="1" y="1" width="46" height="46" rx="11" fill="#1a2026"/><path d="M14 12H36V18H21V23H32V29H21V36H14Z" fill="#b6f36b"/></svg>')); p=QPainter(pix); r.render(p); p.end(); icon=QIcon(pix); self.setWindowIcon(icon)
        self.tray=QSystemTrayIcon(icon,self); menu=QMenu(self); menu.addAction('Open FLOW Studio',self.showNormal); menu.addAction('Stop macros',self.stop); menu.addAction('Quit',self.close); self.tray.setContextMenu(menu); self.tray.show()
        if self.load_error: self.logged.emit('Could not load profiles: '+self.load_error+' (using defaults; original file preserved until Save).')
        self.logged.emit('Workspace ready. Engine disabled by default.')
    def page(self):
        # Scroll only when needed on smaller displays.
        scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.Shape.NoFrame); scroll.setObjectName('pageScroll')
        w=QWidget(); w.setObjectName('page'); scroll.setWidget(w); l=QVBoxLayout(w); l.setContentsMargins(0,0,1,0); l.setSpacing(12); self.stack.addWidget(scroll); return l
    def build_mapping(self):
        l=self.page(); l.addWidget(heading('01  /  CONFIGURATION','Make it yours.','Choose a control and assign a shortcut or a sequence of actions.'))
        bar=QHBoxLayout(); bar.addWidget(label('ACTIVE PROFILE','eyebrow')); self.combo=QComboBox(); self.combo.addItems(self.profiles); bar.addWidget(self.combo,1); bar.addWidget(button('+ New',self.new_profile)); self.save_btn=button('Save changes',self.save,'primary'); bar.addWidget(self.save_btn); l.addLayout(bar)
        body=QHBoxLayout(); body.setSpacing(12); l.addLayout(body,1)
        c,cl=card(); c.setMinimumWidth(245); cl.addWidget(label('Button map','cardTitle')); cl.addWidget(label('Hover or click a physical control','muted')); self.map=MouseMap(); self.map.chosen.connect(self.select_trigger); cl.addWidget(self.map,1); self.mapcaption=label('5 control regions · 9 triggers\n* Side-button order and extra-button location are provisional.','tiny'); self.mapcaption.setWordWrap(True); cl.addWidget(self.mapcaption); body.addWidget(c, 4)
        c,cl=card(); c.setMinimumWidth(355); body.addWidget(c,6)
        row=QHBoxLayout(); row.addWidget(label('Macro editor','cardTitle')); row.addStretch(); self.mapping_badge=label('DEFAULT','status'); row.addWidget(self.mapping_badge); cl.addLayout(row)
        self.selector=QComboBox(); self.selector.addItems([NAMES[t] for t in TRIGGERS]); cl.addWidget(self.selector)
        self.hint=label('','muted'); self.hint.setWordWrap(True); cl.addWidget(self.hint)
        self.editor=QPlainTextEdit(); self.editor.setObjectName('editor'); self.editor.setPlaceholderText('key ctrl+c\nwait 150\nkey ctrl+v'); self.editor.setMinimumHeight(112); cl.addWidget(self.editor,1)
        cl.addWidget(label('QUICK ACTIONS','eyebrow')); grid=QGridLayout(); grid.setSpacing(6); cl.addLayout(grid)
        for i,(title,code) in enumerate([('Copy','key ctrl+c'),('Paste','key ctrl+v'),('Screenshot','key win+shift+s'),('Mute','key mute'),('Play / pause','key play_pause'),('Clear','')]):
            grid.addWidget(button(title,lambda _=False,c=code:self.editor.setPlainText(c),'preset'),i//3,i%3)
        tip=label('One action per line · Blank = original behavior\nCommands: key, wait (ms), text','tiny'); tip.setWordWrap(True); cl.addWidget(tip)
    def build_profiles(self):
        l=self.page(); l.addWidget(heading('02  /  WORKSPACE','Profiles','Manage your saved button configurations. Switching profiles stops the engine.'))
        c,cl=card(); l.addWidget(c,1); cl.addWidget(label('Your profiles','cardTitle')); self.profile_list=QListWidget(); self.profile_list.itemDoubleClicked.connect(lambda item:self.activate_profile(item.text())); cl.addWidget(self.profile_list,1)
        r=QHBoxLayout(); r.addWidget(button('Activate selected',self.activate_selected,'primary')); r.addWidget(button('+ New profile',self.new_profile)); r.addWidget(button('Save all',self.save)); cl.addLayout(r); storage=label(str(STORE),'tiny'); storage.setWordWrap(True); cl.addWidget(storage)
    def build_device(self):
        l=self.page(); l.addWidget(heading('03  /  HARDWARE','Device','Inspect the receiver and its HID collections. No firmware commands are sent.'))
        c,cl=card(); l.addWidget(c,1); cl.addWidget(label('Amkette XS Flow  /  2.4 GHz','cardTitle')); self.device_summary=label('Scanning…','muted'); cl.addWidget(self.device_summary); self.table=QTableWidget(0,3); self.table.setHorizontalHeaderLabels(['Collection','Usage page : usage','Interface']); self.table.verticalHeader().hide(); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch); self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers); self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection); cl.addWidget(self.table,1); cl.addWidget(button('Refresh receiver',self.refresh)); cl.addWidget(label('Battery reading and onboard programming are not verified.','tiny'))
    def build_activity(self):
        l=self.page(); l.addWidget(heading('04  /  DIAGNOSTICS','Activity','View macro execution, profile saves and engine messages.'))
        c,cl=card(); l.addWidget(c,1); r=QHBoxLayout(); r.addWidget(label('Session log','cardTitle')); r.addStretch(); self.log=QPlainTextEdit(); self.log.setReadOnly(True); self.log.setObjectName('editor'); self.log.document().setMaximumBlockCount(150); r.addWidget(button('Clear log',self.log.clear)); cl.addLayout(r); cl.addWidget(self.log,1)
    def navigate(self,index):
        self.stack.setCurrentIndex(index)
        for i,b in enumerate(self.navbuttons): b.setChecked(i==index)
        if index==1: self.sync_profiles()
        if index==2: self.refresh()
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
    def select_trigger(self,index): self.selector.setCurrentIndex(index)
    def switch_trigger(self,index):
        if index<0: return
        self.stash(); self.trigger=TRIGGERS[index]; self.map.set_selected(index); self.hint.setText(HINTS[self.trigger]); self.display_macro()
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
        self.profiles[name]={}; self.combo.addItem(name); self.combo.setCurrentText(name); self.dirty=True; self.save_btn.setText('Save changes •'); self.navigate(0)
    def save(self):
        self.stash()
        try:
            for mapping in self.profiles.values():
                for v in mapping.values(): parse_macro(v)
            STORE.parent.mkdir(parents=True,exist_ok=True); tmp=STORE.with_suffix('.tmp'); tmp.write_text(json.dumps(self.profiles,indent=2)); tmp.replace(STORE)
            self.engine.configure(self.profiles[self.current]); self.dirty=False; self.save_btn.setText('Save changes'); self.logged.emit('Profile saved: '+self.current); return True
        except Exception as e: QMessageBox.warning(self,'Invalid macro or save error',str(e)); return False
    def set_engine_status(self):
        active=self.engine.enabled; self.status.setText('ENGINE ON' if active else 'ENGINE OFF'); self.rail_status.setText('●  Global input' if active else '●  Paused'); self.rail_status.setStyleSheet('color:#b6f36b;' if active else 'color:#98a3ae;'); self.start_btn.setEnabled(not active); self.stop_btn.setEnabled(active or bool(self.engine.k or self.engine.m))
    def start(self):
        if not self.present or not self.consent.isChecked(): QMessageBox.warning(self,'Start blocked','Connect receiver and explicitly enable global remapping.'); return
        self.stop()
        if self.save():
            try: self.engine.start(); self.logged.emit('Engine started (global input).')
            except Exception as e: self.stop(); QMessageBox.warning(self,'Hook error',str(e))
        self.set_engine_status()
    def stop(self):
        was_active=self.engine.enabled; self.engine.stop(); self.set_engine_status()
        if was_active: self.logged.emit('Engine stopped.')
    def refresh(self):
        try:
            devices=scan(); self.present=bool(devices); self.device.setText(f'●  Connected  ·  {len(devices)} HID collections' if devices else '○  Receiver disconnected'); self.device.setStyleSheet('color:#b6f36b;' if devices else 'color:#f0ad7b;'); self.device_summary.setText(f'VID 32C2  /  PID 0066  /  {len(devices)} HID collections')
            usage={(1,2):'Mouse',(1,6):'Keyboard',(1,128):'System control',(12,1):'Consumer control',(0xFFB5,1):'Vendor-specific'}
            self.table.setRowCount(len(devices))
            for i,d in enumerate(devices):
                page,code=d.get('usage_page',0),d.get('usage',0)
                for j,value in enumerate((usage.get((page,code),'Other'),f'{page:04X} : {code:04X}',str(d.get('interface_number','—')))): self.table.setItem(i,j,QTableWidgetItem(value))
        except Exception as e:
            self.present=False; self.device.setText('○  Detection error'); self.device_summary.setText(str(e)); self.table.setRowCount(0)
        if not self.present: self.stop()
        self.set_engine_status()
    def closeEvent(self,event):
        if self.dirty:
            reply=QMessageBox.question(self,'Unsaved changes','Save your changes before closing?',QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel,QMessageBox.StandardButton.Save)
            if reply==QMessageBox.StandardButton.Cancel or (reply==QMessageBox.StandardButton.Save and not self.save()): event.ignore(); return
        self.stop(); self.tray.hide(); event.accept()

STYLE='''
QWidget { color:#e6e9ed; font-family:"Segoe UI",sans-serif; font-size:13px; }
QWidget#root,QWidget#page,QScrollArea#pageScroll { background:#101419; }
QFrame#rail { background:#151a20; border-right:1px solid #292f36; }
QLabel#brand {font-size:34px;font-weight:800;color:#f4f7f9;}
QLabel#eyebrow {font-size:10px;font-weight:700;color:#8e9ba6;}
QLabel#pageTitle {font-size:29px;font-weight:700;color:#f5f7fa;}
QLabel#cardTitle {font-size:17px;font-weight:600;color:#f1f4f6;}
QLabel#muted {color:#a3adb7;font-size:12px;}
QLabel#tiny {color:#8996a2;font-size:11px;}
QLabel#device {font-size:13px;font-weight:600;}
QLabel#status {background:#262d32;border:1px solid #39424a;border-radius:6px;padding:5px 8px;color:#c3ced6;font-size:10px;font-weight:700;}
QFrame#card {background:#191f26;border:1px solid #303840;border-radius:13px;}
QFrame#safety {background:#1b211f;border:1px solid #3b4a38;border-radius:9px;}
QPushButton {background:#242c34;border:1px solid #3b4651;border-radius:7px;padding:9px 13px;font-weight:600;color:#e3e9ed;}
QPushButton:hover {background:#303c46;border-color:#65727f;}
QPushButton:pressed {background:#192027;}
QPushButton:disabled {background:#1a2025;color:#67717b;border-color:#2d353e;}
QPushButton#primary {background:#b6f36b;color:#15200d;border:1px solid #b6f36b;font-weight:700;}
QPushButton#primary:hover {background:#cdfa9a;}
QPushButton#primary:disabled {background:#34412b;border-color:#34412b;color:#85947a;}
QPushButton#nav {text-align:left;background:transparent;border:1px solid transparent;padding:11px 9px;color:#a8b2bd;}
QPushButton#nav:hover {background:#252d33;}
QPushButton#nav:checked {background:#263426;border:1px solid #40553a;color:#b6f36b;}
QPushButton#preset {padding:6px 7px;font-size:11px;font-weight:500;}
QComboBox,QPlainTextEdit,QListWidget,QTableWidget,QLineEdit {background:#11171d;border:1px solid #35414c;border-radius:7px;padding:7px;selection-background-color:#40573a;selection-color:#edfbe4;}
QComboBox {padding:8px 10px;min-height:18px;}
QComboBox::drop-down {border:0;width:25px;}
QComboBox QAbstractItemView {background:#202831;color:#e6e9ed;selection-background-color:#40573a;outline:0;}
QPlainTextEdit#editor {font-family:Consolas,"Courier New",monospace;font-size:13px;}
QListWidget::item {padding:10px;}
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
if __name__=='__main__':
    app=QApplication(sys.argv)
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
    app.setStyleSheet(STYLE)
    w=Window(); w.show(); sys.exit(app.exec())
