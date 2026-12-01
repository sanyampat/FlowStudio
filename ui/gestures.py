"""Gesture editor using existing FLOW Studio styles and macro language."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWidget,QFrame,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,QComboBox,QCheckBox,QSpinBox,QPushButton,QTableWidget,QTableWidgetItem,QHeaderView,QPlainTextEdit,QMessageBox,QAbstractItemView)
from core.gestures import GestureStore, CONTROLS, MODES, PAIRS, DEFAULTS, LIMITS, rule_key
from core.engine import parse_macro

def label(text,style=None):
    w=QLabel(text)
    if style: w.setObjectName(style)
    w.setWordWrap(True); return w

def btn(text,fn,style=None):
    b=QPushButton(text); b.clicked.connect(fn)
    if style: b.setObjectName(style)
    return b

class Gestures(QWidget):
    def __init__(self,window,path):
        super().__init__(); self.window=window; self.store=None; error=None
        try: self.store=GestureStore(path,parse_macro)
        except Exception as e: error=str(e)
        root=QVBoxLayout(self); root.setContentsMargins(0,0,0,0); root.setSpacing(8)
        root.addWidget(label('07  /  ADVANCED CONTROLS','eyebrow')); root.addWidget(label('Gestures','pageTitle'))
        root.addWidget(label('Add extra actions to side buttons and the middle wheel without changing other devices.','muted'))
        self.enabled=QCheckBox('Enable advanced gestures for this session'); root.addWidget(self.enabled)
        self.enabled.toggled.connect(lambda _:self.window.stop())
        root.addWidget(label('Only buttons with a gesture rule are delayed. Long press and direction trigger on release. Directional movement stays visible; movement capture is experimental.','tiny'))
        row=QHBoxLayout(); row.addWidget(label('PROFILE','eyebrow')); self.profile=QComboBox(); row.addWidget(self.profile,1); root.addLayout(row)
        self.table=QTableWidget(0,3); self.table.setHorizontalHeaderLabels(['Control','Gesture','Macro']); self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.ResizeToContents); self.table.horizontalHeader().setSectionResizeMode(1,QHeaderView.ResizeMode.ResizeToContents); self.table.horizontalHeader().setSectionResizeMode(2,QHeaderView.ResizeMode.Stretch); self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows); self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers); self.table.setMinimumHeight(112); self.table.setAlternatingRowColors(True); self.table.verticalHeader().hide(); root.addWidget(self.table)
        self.table.itemSelectionChanged.connect(self.select_row)
        edit_card=QFrame(); edit_card.setObjectName('card'); root.addWidget(edit_card); edit_layout=QVBoxLayout(edit_card); edit_layout.setContentsMargins(14,12,14,12); edit_layout.setSpacing(7); edit_layout.addWidget(label('Gesture assignment','cardTitle'))
        form=QGridLayout(); edit_layout.addLayout(form)
        self.mode=QComboBox(); self.mode.addItems([*MODES,'Combination']); self.control=QComboBox(); self.control.addItems(CONTROLS)
        form.addWidget(label('GESTURE','eyebrow'),0,0); form.addWidget(label('CONTROL','eyebrow'),0,1); form.addWidget(self.mode,1,0); form.addWidget(self.control,1,1); self.mode.currentTextChanged.connect(self.mode_changed)
        self.library=QComboBox(); form.addWidget(self.library,2,0); form.addWidget(btn('Use library macro',self.use_library),2,1)
        self.script=QPlainTextEdit(); self.script.setObjectName('editor'); self.script.setPlaceholderText('key ctrl+shift+t\nwait 100\ntext Hello'); self.script.setFixedHeight(75); edit_layout.addWidget(self.script)
        bar=QHBoxLayout(); self.save_rule_btn=btn('Save rule',self.save_rule,'primary'); bar.addWidget(self.save_rule_btn); self.remove_btn=btn('Remove selected',self.remove); bar.addWidget(self.remove_btn); bar.addWidget(btn('Clear editor',self.script.clear)); edit_layout.addLayout(bar)
        timing_card=QFrame(); timing_card.setObjectName('card'); root.addWidget(timing_card); timing_layout=QVBoxLayout(timing_card); timing_layout.setContentsMargins(14,12,14,12); timing_layout.addWidget(label('Gesture sensitivity','cardTitle')); timing=QGridLayout(); timing_layout.addLayout(timing); self.spins={}
        for i,(key,caption) in enumerate([('hold_ms','Hold threshold (ms)'),('double_ms','Double gap (ms)'),('chord_ms','Combination gap (ms)'),('distance','Direction threshold (counts)')]):
            spin=QSpinBox(); spin.setRange(*LIMITS[key]); spin.setValue((self.store.settings if self.store else DEFAULTS)[key]); self.spins[key]=spin
            timing.addWidget(label(caption,'tiny'),(i//2)*2,i%2); timing.addWidget(spin,(i//2)*2+1,i%2)
        self.save_timing_btn=btn('Save timing',self.save_timing); timing_layout.addWidget(self.save_timing_btn)
        root.addWidget(label('Save each rule and timing explicitly, then Start engine. Hold to repeat starts after the hold threshold, stops on release (30s max), and must be the only gesture on its button. Existing single-tap mappings remain the fallback. Unmapped taps replay as a click; native holds and drags on opted-in buttons are not preserved.','tiny')); root.addStretch()
        self.profile.currentTextChanged.connect(self.render); self.refresh_choices()
        if error:
            root.addWidget(label('Cannot read gesture settings: '+error,'muted'))
            for w in (self.enabled,self.save_rule_btn,self.remove_btn,self.save_timing_btn): w.setEnabled(False)
    def refresh_choices(self):
        old=self.profile.currentText() or self.window.current
        self.profile.blockSignals(True); self.profile.clear(); self.profile.addItems(list(self.window.profiles));
        if old in self.window.profiles: self.profile.setCurrentText(old)
        self.profile.blockSignals(False); self.render()
        self.library.clear(); self.library.addItem('Choose saved macro…',None)
        lib=getattr(self.window.studio,'library',None)
        if lib is not None:
            for name,script in sorted(lib.items.items()): self.library.addItem(name,script)
    def use_library(self):
        script=self.library.currentData()
        if script: self.script.setPlainText(script)
    def mode_changed(self,mode):
        old=self.control.currentText(); self.control.clear(); self.control.addItems(PAIRS if mode=='Combination' else CONTROLS)
        if self.control.findText(old)>=0: self.control.setCurrentText(old)
    def render(self,*_):
        entries=self.store.rules.get(self.profile.currentText(),{}) if self.store else {}; self.table.blockSignals(True); self.table.setRowCount(len(entries))
        for i,(key,script) in enumerate(sorted(entries.items())):
            control,mode=key.split(' | ',1)
            for j,v in enumerate((control,mode,script.replace('\n',' · '))): self.table.setItem(i,j,QTableWidgetItem(v))
        self.table.blockSignals(False)
    def selected_key(self):
        row=self.table.currentRow()
        if row<0 or not self.table.item(row,0): return None
        return rule_key(self.table.item(row,0).text(),self.table.item(row,1).text())
    def select_row(self):
        key=self.selected_key()
        if key and self.store:
            c,m=key.split(' | ',1); self.mode.setCurrentText(m); self.control.setCurrentText(c); self.script.setPlainText(self.store.rules[self.profile.currentText()][key])
    def commit(self,settings,rules):
        self.window.stop()
        if self.window.engine.running: raise RuntimeError('Engine still stopping. Retry.')
        if self.window.dirty and not self.window.save(): raise RuntimeError('Save the current profile first.')
        self.store.save(settings,rules); self.render(); self.window.logged.emit('Gesture configuration saved. Restart engine to apply.')
    def save_rule(self):
        try:
            p=self.profile.currentText(); key=rule_key(self.control.currentText(),self.mode.currentText()); script=self.script.toPlainText().strip()
            rules={n:dict(r) for n,r in self.store.rules.items()}; rules.setdefault(p,{})[key]=script
            self.commit(self.store.settings,rules)
        except Exception as e: QMessageBox.warning(self,'Gesture rule not saved',str(e))
    def remove(self):
        key=self.selected_key()
        if not key: return
        try:
            rules={n:dict(r) for n,r in self.store.rules.items()}; rules[self.profile.currentText()].pop(key); self.commit(self.store.settings,rules); self.script.clear()
        except Exception as e: QMessageBox.warning(self,'Cannot remove rule',str(e))
    def save_timing(self):
        try: self.commit({k:s.value() for k,s in self.spins.items()},self.store.rules)
        except Exception as e: QMessageBox.warning(self,'Timing not saved',str(e))
    def configure(self):
        if not self.enabled.isChecked(): return
        if not self.store: raise RuntimeError('Gesture settings unavailable.')
        self.window.engine.configure_gestures(self.window.current,self.store.settings,self.store.rules)
