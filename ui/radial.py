"""Radial editor and non-activating overlay. All QWidget access stays on the GUI thread."""
import math
from PySide6.QtCore import Qt, QRectF, QPoint, QPointF, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QFont, QFontMetrics, QCursor
from PySide6.QtWidgets import (QApplication, QWidget, QFrame, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QComboBox, QCheckBox, QSpinBox, QPushButton, QPlainTextEdit, QLineEdit, QMessageBox, QSizePolicy)
from core.radial import SECTORS, NAMES, DEFAULT, RadialStore, check_conflicts
from core.gestures import CONTROLS
from core.engine import parse_macro
from .premium import AdaptiveRow


def label(text,style=None):
    w=QLabel(text); w.setTextFormat(Qt.TextFormat.PlainText); w.setWordWrap(True)
    if style: w.setObjectName(style)
    return w


def button(text,fn,style=None):
    w=QPushButton(text); w.clicked.connect(fn)
    if style: w.setObjectName(style)
    return w


class RadialCanvas(QWidget):
    def __init__(self,parent=None):
        super().__init__(parent); self.labels={}; self.selected=None; self.setMinimumSize(250,250)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Expanding)
    def display(self,labels,selected=None):
        self.labels=dict(labels); self.selected=selected; self.update()
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        scale=min(self.width(),self.height())/360
        p.translate(self.width()/2,self.height()/2); p.scale(scale,scale)
        outer=QRectF(-168,-168,336,336); inner=QRectF(-59,-59,118,118)
        p.setPen(Qt.PenStyle.NoPen); p.setBrush(QColor(7,10,13,185)); p.drawEllipse(QRectF(-175,-175,350,350))
        for i,s in enumerate(SECTORS):
            a=112.5-i*45; shape=QPainterPath(); shape.arcMoveTo(outer,a); shape.arcTo(outer,a,-45)
            end=math.radians(a-45); shape.lineTo(QPointF(59*math.cos(end),-59*math.sin(end)))
            shape.arcTo(inner,a-45,45); shape.closeSubpath()
            active=s==self.selected and s in self.labels; filled=s in self.labels
            p.setBrush(QColor('#b6f36b' if active else '#26323b' if filled else '#171e25'))
            p.setPen(QPen(QColor('#101419'),3)); p.drawPath(shape)
            angle=i*math.pi/4; x=112*math.sin(angle); y=-112*math.cos(angle)
            p.setFont(QFont('Segoe UI',8,QFont.Weight.DemiBold)); p.setPen(QColor('#223316' if active else '#98a6b2'))
            p.drawText(QRectF(x-50,y-23,100,18),Qt.AlignmentFlag.AlignCenter,s)
            p.setFont(QFont('Segoe UI',10,QFont.Weight.DemiBold)); p.setPen(QColor('#15200e' if active else '#e9eef1' if filled else '#71808c'))
            text=QFontMetrics(p.font()).elidedText(self.labels.get(s,'Unassigned'),Qt.TextElideMode.ElideRight,91)
            p.drawText(QRectF(x-49,y-4,98,21),Qt.AlignmentFlag.AlignCenter,text)
        p.setBrush(QColor('#101419')); p.setPen(QPen(QColor('#40505c'),1.5)); p.drawEllipse(QRectF(-55,-55,110,110))
        p.setFont(QFont('Segoe UI',15,QFont.Weight.Bold)); p.setPen(QColor('#b6f36b')); p.drawText(QRectF(-50,-27,100,28),Qt.AlignmentFlag.AlignCenter,'FLOW.')
        p.setFont(QFont('Segoe UI',8)); p.setPen(QColor('#b9c4cc'))
        hint='Release to run' if self.selected in self.labels else 'Release to cancel'
        p.drawText(QRectF(-52,4,104,18),Qt.AlignmentFlag.AlignCenter,hint)
        p.end()


class Overlay(RadialCanvas):
    def __init__(self,window):
        super().__init__(); self.window=window; self.serial=None; self.last=None
        self.setWindowFlags(Qt.WindowType.Tool|Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnTopHint|Qt.WindowType.WindowDoesNotAcceptFocus|Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground); self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating); self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus); self.resize(360,360)
        self.timer=QTimer(window); self.timer.timeout.connect(self.sync); self.timer.start(25)
    def paintEvent(self,event):
        super().paintEvent(event)
        # A selection is permitted only after the GUI has actually painted this menu.
        if self.serial is not None and self.isVisible(): self.window.engine.radial_mailbox.presented(self.serial)
    def sync(self):
        engine=self.window.engine; view=engine.radial_mailbox.read()
        if not (engine.enabled and engine.ready) or engine.cancel.is_set() or view is None:
            if self.isVisible(): self.hide()
            self.serial=None; self.last=None; return
        try:
            if view.serial!=self.serial:
                # Show near the cursor, clamped to the monitor's usable area. Never activate the window.
                pos=QCursor.pos(); screen=QApplication.screenAt(pos) or QApplication.primaryScreen()
                area=screen.availableGeometry(); size=min(360,area.width(),area.height()); self.resize(size,size)
                x=max(area.left(),min(pos.x()-size//2,area.right()-size+1)); y=max(area.top(),min(pos.y()-size//2,area.bottom()-size+1)); self.move(x,y)
                self.serial=view.serial; self.last=view.selected; self.display(view.labels,view.selected); self.show()
            elif self.last!=view.selected:
                self.display(view.labels,view.selected); self.last=view.selected
        except Exception as exc:
            engine.radial_mailbox.close(view.serial); self.hide(); self.serial=None
            self.window.logged.emit('Radial overlay error: '+str(exc))


class RadialPage(QWidget):
    def __init__(self,window,path):
        super().__init__(); self.window=window; self.store=None; error=None
        try: self.store=RadialStore(path,parse_macro)
        except Exception as e: error=str(e)
        root=QVBoxLayout(self); root.setContentsMargins(0,0,0,0); root.setSpacing(9)
        root.addWidget(label('09  /  QUICK ACTIONS','eyebrow')); root.addWidget(label('Radial menu','pageTitle'))
        root.addWidget(label('Hold a chosen button, move in one of eight directions, then release to run a macro. Return to the center to cancel.','muted'))
        self.enabled=QCheckBox('Enable radial menus for this session'); root.addWidget(self.enabled); self.enabled.toggled.connect(lambda _:window.stop())
        bar=QHBoxLayout(); bar.addWidget(label('PROFILE','eyebrow')); self.profile=QComboBox(); bar.addWidget(self.profile,1); root.addLayout(bar)
        self.body=AdaptiveRow(780); root.addLayout(self.body,1)
        left=QFrame(); left.setObjectName('card'); l=QVBoxLayout(left); l.setContentsMargins(12,12,12,12); self.body.addWidget(left,1)
        l.addWidget(label('Menu preview','cardTitle')); self.preview=RadialCanvas(); self.preview.setMinimumSize(250,300); l.addWidget(self.preview,1)
        l.addWidget(label('Preview highlights the selected direction. The live overlay follows relative movement from the Amkette receiver only.','tiny'))
        right=QFrame(); right.setObjectName('card'); r=QVBoxLayout(right); r.setContentsMargins(14,12,14,12); self.body.addWidget(right,1)
        r.addWidget(label('Trigger & sensitivity','cardTitle')); form=QGridLayout(); r.addLayout(form)
        self.button=QComboBox(); self.button.addItems(CONTROLS); self.hold=QSpinBox(); self.hold.setRange(200,2000); self.hold.setSuffix(' ms'); self.hold.setSingleStep(50)
        self.distance=QSpinBox(); self.distance.setRange(40,2000); self.distance.setSingleStep(10); self.distance.setSuffix(' counts')
        for i,(title,w) in enumerate([('Hold button',self.button),('Hold threshold',self.hold),('Movement dead zone',self.distance)]): form.addWidget(label(title,'tiny'),i,0); form.addWidget(w,i,1)
        r.addWidget(button('Save trigger settings',self.save_trigger)); r.addWidget(label('Direction assignment','cardTitle'))
        self.direction=QComboBox();
        for s,n in zip(SECTORS,NAMES): self.direction.addItem(f'{s}  ·  {n}',s)
        r.addWidget(self.direction); self.slot_label=QLineEdit(); self.slot_label.setMaxLength(48); self.slot_label.setPlaceholderText('Action name (e.g. Copy)'); r.addWidget(self.slot_label)
        self.library=QComboBox(); lr=QHBoxLayout(); lr.addWidget(self.library,1); lr.addWidget(button('Use macro',self.use_library)); r.addLayout(lr)
        self.script=QPlainTextEdit(); self.script.setObjectName('editor'); self.script.setPlaceholderText('key ctrl+c'); self.script.setMinimumHeight(85); r.addWidget(self.script)
        actions=QHBoxLayout(); actions.addWidget(button('Save slot + trigger',self.save_slot,'primary')); actions.addWidget(button('Remove slot',self.remove_slot)); r.addLayout(actions)
        r.addWidget(label('Save each slot before switching directions. Launch/script actions still require session permission.','tiny')); r.addStretch()
        root.addWidget(label('One radial trigger per profile. Its ordinary short tap is preserved; other advanced gestures on that button conflict. Pointer movement remains visible. Menus time out after 15 seconds.','tiny'))
        self.profile.currentTextChanged.connect(self.load_profile); self.direction.currentIndexChanged.connect(self.load_slot)
        self.refresh_choices()
        if error: root.addWidget(label('Cannot load radial settings: '+error,'muted')); self.enabled.setEnabled(False); right.setEnabled(False)
    def refresh_choices(self):
        old=self.profile.currentText() or self.window.current
        self.profile.blockSignals(True); self.profile.clear(); self.profile.addItems(list(self.window.profiles)); self.profile.setCurrentText(old if old in self.window.profiles else self.window.current or self.profile.itemText(0)); self.profile.blockSignals(False)
        self.library.clear(); self.library.addItem('Choose saved macro…',None)
        lib=getattr(self.window.studio,'library',None)
        if lib:
            for name,script in sorted(lib.items.items()): self.library.addItem(name,script)
        self.load_profile()
    def current_rule(self):
        return self.store.profiles.get(self.profile.currentText(),DEFAULT) if self.store else DEFAULT
    def load_profile(self,*_):
        rule=self.current_rule(); self.button.setCurrentText(rule['button']); self.hold.setValue(rule['hold_ms']); self.distance.setValue(rule['distance']); self.load_slot()
    def load_slot(self,*_):
        slots=self.current_rule()['slots']; s=self.direction.currentData(); slot=slots.get(s,{})
        self.slot_label.setText(slot.get('label','')); self.script.setPlainText(slot.get('script','')); self.preview.display({k:v['label'] for k,v in slots.items()},s)
    def use_library(self):
        script=self.library.currentData()
        if script: self.script.setPlainText(script); self.slot_label.setText(self.library.currentText()[:48])
    def commit(self,slots):
        try:
            if not self.store: raise RuntimeError('Radial settings unavailable.')
            name=self.profile.currentText()
            if name not in self.window.profiles: raise ValueError('Choose a valid profile.')
            rule={'button':self.button.currentText(),'hold_ms':self.hold.value(),'distance':self.distance.value(),'slots':slots}
            profiles=dict(self.store.profiles); profiles[name]=rule
            gestures=self.window.gestures
            if slots and gestures.enabled.isChecked() and gestures.store: check_conflicts({name:rule},gestures.store.rules)
            self.window.stop()
            if self.window.engine.running: raise RuntimeError('Engine still stopping. Retry.')
            self.store.save(profiles); self.load_slot(); self.window.logged.emit('Radial configuration saved. Restart engine to apply.'); self.window.toast.notify('Radial menu saved','success')
        except Exception as e: QMessageBox.warning(self,'Radial menu not saved',str(e))
    def save_slot(self):
        slots=dict(self.current_rule()['slots']); slots[self.direction.currentData()]={'label':self.slot_label.text().strip(),'script':self.script.toPlainText().strip()}; self.commit(slots)
    def remove_slot(self):
        slots=dict(self.current_rule()['slots']); slots.pop(self.direction.currentData(),None); self.commit(slots)
    def save_trigger(self):
        slots=dict(self.current_rule()['slots'])
        if not slots: QMessageBox.information(self,'Radial menu','Save at least one direction slot first.'); return
        self.commit(slots)
    def configure(self):
        if not self.enabled.isChecked(): return
        if not self.store: raise RuntimeError('Radial settings unavailable.')
        self.window.engine.configure_radial(self.window.current,self.store.profiles)
