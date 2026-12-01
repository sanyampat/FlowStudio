"""Macro Studio page. No modifications to the validated interception backend."""
import threading
import time
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel,
    QPushButton, QComboBox, QLineEdit, QListWidget, QListWidgetItem,
    QPlainTextEdit, QMessageBox, QDialog, QDialogButtonBox,
    QSpinBox, QAbstractItemView,
)
from core.engine import parse_macro, TRIGGERS
from core.macro_library import Library, split_script, validate_script, MAX_STEPS
from core.macro_recording import ShortcutRecorder

ROLE = Qt.ItemDataRole.UserRole


def label(text, name='muted'):
    w=QLabel(text); w.setObjectName(name); w.setWordWrap(True); return w


def btn(text, callback, name=None):
    w=QPushButton(text)
    if name: w.setObjectName(name)
    w.setCursor(Qt.CursorShape.PointingHandCursor); w.clicked.connect(callback); return w


def card():
    w=QFrame(); w.setObjectName('card'); l=QVBoxLayout(w); l.setContentsMargins(15,14,15,14); l.setSpacing(9); return w,l


class ActionDialog(QDialog):
    def __init__(self, parent, kind, value=''):
        super().__init__(parent); self.setWindowTitle('Edit '+kind+' action'); self.setMinimumWidth(365)
        self.kind=kind; self.result_line=None
        layout=QVBoxLayout(self)
        layout.addWidget(label({'key':'Enter a single shortcut, e.g. ctrl+shift+s or f11.', 'wait':'Delay between actions, in milliseconds.', 'text':'Type one line of literal text.'}[kind]))
        if kind=='wait':
            self.field=QSpinBox(); self.field.setRange(0,10000); self.field.setSuffix(' ms'); self.field.setValue(int(value or 150))
        else:
            self.field=QLineEdit(value); self.field.setPlaceholderText('ctrl+c' if kind=='key' else 'Hello world'); self.field.setMaxLength(4096)
        layout.addWidget(self.field)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); buttons.accepted.connect(self.check); buttons.rejected.connect(self.reject); layout.addWidget(buttons)
        self.field.setFocus()
    def check(self):
        value=str(self.field.value()) if self.kind=='wait' else self.field.text()
        if self.kind=='key': value=value.lower().replace(' ','')
        try:
            if not value or not value.strip(): raise ValueError('Enter an action value.')
            line=validate_script(self.kind+' '+value,parse_macro)
            if len(split_script(line))!=1: raise ValueError('Enter one action only.')
            self.result_line=line; self.accept()
        except Exception as exc: QMessageBox.warning(self,'Invalid action',str(exc))


class MacroStudio(QWidget):
    def __init__(self, window, library_path):
        super().__init__(); self.window=window; self.library=None; self.library_error=''; self.saved_draft=('', '')
        self.recording=False; self.listener=None; self.recorder=None; self.lock=threading.Lock(); self.record_deadline=0; self.record_base=[]
        try: self.library=Library(library_path,parse_macro)
        except Exception as exc: self.library_error=str(exc)
        root=QVBoxLayout(self); root.setContentsMargins(0,0,0,0); root.setSpacing(12)
        root.addWidget(label('05  /  CREATION','eyebrow')); root.addWidget(label('Macro Studio','pageTitle'))
        root.addWidget(label('Build a sequence, record shortcuts, and reuse it across your profiles.'))
        body=QHBoxLayout(); body.setSpacing(12); root.addLayout(body,1)
        left,ll=card(); left.setMinimumWidth(205); body.addWidget(left,2)
        ll.addWidget(label('Macro library','cardTitle')); self.search=QLineEdit(); self.search.setPlaceholderText('Search macros…'); ll.addWidget(self.search)
        self.library_list=QListWidget(); self.library_list.setMinimumHeight(130); ll.addWidget(self.library_list,1)
        self.new_btn=btn('+ New macro',self.new,'primary'); ll.addWidget(self.new_btn)
        self.load_btn=btn('Load selected',self.load); self.del_btn=btn('Delete selected',self.delete); ll.addWidget(self.load_btn); ll.addWidget(self.del_btn)
        self.library_note=label('Saved locally. Assignments are independent copies.','tiny'); ll.addWidget(self.library_note)
        right,rl=card(); right.setMinimumWidth(435); body.addWidget(right,5)
        row=QHBoxLayout(); row.addWidget(label('Action sequence','cardTitle')); row.addStretch(); self.count=label('0 / 100','status'); row.addWidget(self.count); rl.addLayout(row)
        self.name=QLineEdit(); self.name.setMaxLength(80); self.name.setPlaceholderText('Macro name'); rl.addWidget(self.name)
        self.sequence=QListWidget(); self.sequence.setMinimumHeight(145); self.sequence.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove); self.sequence.setDefaultDropAction(Qt.DropAction.MoveAction); self.sequence.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection); rl.addWidget(self.sequence,1)
        self.sequence.itemDoubleClicked.connect(lambda _:self.edit()); self.sequence.model().rowsMoved.connect(lambda *_:self.sync()); self.sequence.currentRowChanged.connect(lambda *_:self.sync_buttons())
        row=QGridLayout(); row.setSpacing(6); self.action_buttons=[]
        for i,(title,kind) in enumerate([('+ Shortcut','key'),('+ Delay','wait'),('+ Text','text')]):
            b=btn(title,lambda _=False,k=kind:self.add(k)); row.addWidget(b,0,i); self.action_buttons.append(b)
        self.edit_btn=btn('Edit',self.edit); self.up_btn=btn('↑ Move',lambda:self.move(-1)); self.down_btn=btn('↓ Move',lambda:self.move(1)); self.remove_btn=btn('Remove',self.remove)
        for i,b in enumerate([self.edit_btn,self.up_btn,self.down_btn,self.remove_btn]): row.addWidget(b,1,i)
        rl.addLayout(row)
        rec=QHBoxLayout(); self.record_btn=btn('● Record shortcuts',self.start_recording); self.stop_record_btn=btn('Stop recording',self.finish_recording); rec.addWidget(self.record_btn); rec.addWidget(self.stop_record_btn); rl.addLayout(rec)
        self.record_status=label('Opt-in keyboard recording · F12 stops · 30 seconds max','tiny'); rl.addWidget(self.record_status)
        self.preview=QPlainTextEdit(); self.preview.setObjectName('editor'); self.preview.setReadOnly(True); self.preview.setFixedHeight(85); self.preview.setPlaceholderText('Generated macro script'); rl.addWidget(self.preview)
        row=QHBoxLayout(); self.save_btn=btn('Save to library',self.save,'primary'); row.addWidget(self.save_btn); self.from_btn=btn('Load current mapping',self.from_mapping); row.addWidget(self.from_btn); rl.addLayout(row)
        row=QHBoxLayout(); self.target=QComboBox(); self.target.addItems(TRIGGERS); row.addWidget(self.target,1); self.assign_btn=btn('Assign to profile',self.assign); row.addWidget(self.assign_btn); rl.addLayout(row)
        self.profile_note=label('Assignments go to the active profile. Save changes on Button mapping.','tiny'); rl.addWidget(self.profile_note)
        self.search.textChanged.connect(self.refresh_library); self.library_list.itemDoubleClicked.connect(lambda _:self.load()); self.library_list.currentItemChanged.connect(lambda *_:self.sync_buttons())
        self.record_timer=QTimer(self); self.record_timer.setInterval(100); self.record_timer.timeout.connect(self.poll_recording)
        if self.library_error: self.library_note.setText('Library unavailable; existing file preserved. '+self.library_error)
        self.refresh_library(); self.sync()

    def lines(self): return [self.sequence.item(i).data(ROLE) for i in range(self.sequence.count())]
    def script(self): return '\n'.join(self.lines())
    def draft(self): return (self.name.text(),self.script())
    def has_draft(self): return self.draft()!=self.saved_draft
    def discard_ok(self):
        return not self.has_draft() or QMessageBox.question(self,'Replace draft?','Discard unsaved Macro Studio changes?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes
    def set_lines(self, lines):
        self.sequence.clear()
        for line in lines: self.sequence.addItem(self.make_item(line))
        self.sync()
    def make_item(self,line):
        item=QListWidgetItem(); item.setData(ROLE,line); item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsDropEnabled); return item
    def sync(self):
        for i,line in enumerate(self.lines()):
            kind,_,arg=line.partition(' ')
            title={'key':'SHORTCUT','wait':'DELAY','text':'TEXT'}.get(kind,kind.upper())
            shown=arg.upper().replace('+',' + ') if kind=='key' else arg+' ms' if kind=='wait' else arg
            self.sequence.item(i).setText(f'{i+1:02}   {title}   ·   {shown}')
        self.count.setText(f'{self.sequence.count()} / {MAX_STEPS}'); self.preview.setPlainText(self.script()); self.sync_buttons()
    def sync_buttons(self):
        if not hasattr(self,'record_btn'): return
        r=self.sequence.currentRow(); n=self.sequence.count(); idle=not self.recording; selected=self.library_list.currentItem() is not None
        for b in self.action_buttons: b.setEnabled(idle and n<MAX_STEPS)
        for b,ok in [(self.edit_btn,r>=0),(self.remove_btn,r>=0),(self.up_btn,r>0),(self.down_btn,0<=r<n-1),(self.new_btn,True),(self.load_btn,selected),(self.del_btn,selected and self.library is not None),(self.save_btn,n>0 and self.library is not None),(self.from_btn,True),(self.assign_btn,n>0),(self.record_btn,n<MAX_STEPS)]: b.setEnabled(idle and ok)
        self.stop_record_btn.setEnabled(not idle); self.sequence.setEnabled(idle); self.name.setEnabled(idle); self.target.setEnabled(idle); self.library_list.setEnabled(idle)
    def refresh_library(self,*_):
        old=self.library_list.currentItem(); old=old.text() if old else ''
        self.library_list.clear(); needle=self.search.text().casefold()
        if self.library:
            for name in sorted(self.library.items,key=str.casefold):
                if needle in name.casefold(): self.library_list.addItem(name)
        matches=self.library_list.findItems(old,Qt.MatchFlag.MatchExactly)
        if matches: self.library_list.setCurrentItem(matches[0])
        self.sync_buttons()
    def new(self):
        if self.recording or not self.discard_ok(): return
        self.name.clear(); self.set_lines([]); self.saved_draft=self.draft(); self.name.setFocus()
    def load(self):
        item=self.library_list.currentItem()
        if self.recording or not item or not self.library or not self.discard_ok(): return
        name=item.text(); self.name.setText(name); self.set_lines(split_script(self.library.items[name])); self.saved_draft=self.draft()
    def save(self):
        if self.recording or not self.library: return
        name=self.name.text().strip(); overwrite=False
        if name in self.library.items:
            overwrite=QMessageBox.question(self,'Replace saved macro?',f'Overwrite “{name}” in the macro library?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes
            if not overwrite: return
        try:
            self.library.save(name,self.script(),overwrite); self.name.setText(name); self.saved_draft=self.draft(); self.refresh_library(); self.window.logged.emit('Macro library saved.'); self.record_status.setText('Saved to library.')
        except Exception as exc: QMessageBox.warning(self,'Save failed',str(exc))
    def delete(self):
        item=self.library_list.currentItem()
        if self.recording or not item or not self.library: return
        if QMessageBox.question(self,'Delete macro?',f'Delete “{item.text()}” from the library? Existing button assignments remain unchanged.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
        try: self.library.delete(item.text()); self.refresh_library()
        except Exception as exc: QMessageBox.warning(self,'Delete failed',str(exc))
    def add(self,kind):
        if self.recording or self.sequence.count()>=MAX_STEPS: return
        dlg=ActionDialog(self,kind)
        if dlg.exec()==QDialog.DialogCode.Accepted:
            self.sequence.addItem(self.make_item(dlg.result_line)); self.sequence.setCurrentRow(self.sequence.count()-1); self.sync()
    def edit(self):
        item=self.sequence.currentItem()
        if self.recording or item is None: return
        kind,_,arg=item.data(ROLE).partition(' '); dlg=ActionDialog(self,kind,arg)
        if dlg.exec()==QDialog.DialogCode.Accepted: item.setData(ROLE,dlg.result_line); self.sync()
    def move(self,direction):
        r=self.sequence.currentRow(); dest=r+direction
        if self.recording or not 0<=r<self.sequence.count() or not 0<=dest<self.sequence.count(): return
        item=self.sequence.takeItem(r); self.sequence.insertItem(dest,item); self.sequence.setCurrentRow(dest); self.sync()
    def remove(self):
        r=self.sequence.currentRow()
        if not self.recording and r>=0: self.sequence.takeItem(r); self.sync()
    def from_mapping(self):
        if self.recording or not self.discard_ok(): return
        try:
            script=self.window.editor.toPlainText(); parse_macro(script)
            self.name.setText(self.window.trigger or 'New macro'); self.set_lines(split_script(script)); self.saved_draft=('', '')
        except Exception as exc: QMessageBox.warning(self,'Invalid current mapping',str(exc))
    def assign(self):
        if self.recording: return
        try: script=validate_script(self.script(),parse_macro)
        except Exception as exc: QMessageBox.warning(self,'Invalid macro',str(exc)); return
        w=self.window; w.stash(); trigger=self.target.currentText(); profile=w.current
        old=w.profiles[profile].get(trigger,'')
        if old.strip() and old!=script and QMessageBox.question(self,'Replace mapping?',f'Replace {trigger} in profile “{profile}”?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
        w.stop()
        if w.engine.running: QMessageBox.warning(self,'Engine stopping','Retry once the engine has stopped.'); return
        w.select_trigger(TRIGGERS.index(trigger)); w.editor.setPlainText(script); w.navigate(0); w.logged.emit('Macro Studio: assignment copied; save profile to persist.')
    def enter(self):
        if self.window.trigger in TRIGGERS: self.target.setCurrentText(self.window.trigger)
        self.profile_note.setText(f'Editing profile: {self.window.current}. Save changes on Button mapping to persist assignments.')
    def start_recording(self):
        if self.recording: return
        if QMessageBox.question(self,'Record keyboard shortcuts?', 'For up to 30 seconds, FLOW Studio will capture supported keyboard shortcuts across Windows, including other apps. Keys are not blocked and may perform their normal actions. Do not enter passwords or other private information. Press F12 or Stop recording to finish. The macro engine stays off. No recording is saved unless you choose Save.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
        self.window.stop()
        if self.window.engine.running: QMessageBox.warning(self,'Engine stopping','Retry after the engine stops.'); return
        try:
            from pynput import keyboard
            self.record_base=self.lines(); self.recorder=ShortcutRecorder(MAX_STEPS-len(self.record_base)); self.record_deadline=time.monotonic()+30
            recorder=self.recorder; deadline=self.record_deadline
            # Raw VK events: return False to skip pynput callbacks, not to suppress Windows input.
            def observe(msg,data):
                if msg in (0x100,0x101,0x104,0x105):
                    with self.lock:
                        if time.monotonic()>=deadline: recorder.stop('Time limit reached')
                        recorder.event(int(data.vkCode),msg in (0x100,0x104),time.monotonic(),bool(data.flags & 0x12))
                return False
            self.listener=keyboard.Listener(suppress=False,win32_event_filter=observe); self.recording=True; self.listener.start(); self.record_timer.start(); self.window.set_engine_status(); self.sync_buttons(); self.record_status.setText('● RECORDING — press F12 to finish.'); self.window.setWindowTitle('FLOW Studio — RECORDING (F12 to stop)'); self.window.logged.emit('Shortcut recording started (30 second limit).')
        except Exception as exc:
            self.finish_recording(); QMessageBox.warning(self,'Recorder error',str(exc))
    def poll_recording(self):
        if not self.recording: return
        with self.lock:
            if time.monotonic()>=self.record_deadline: self.recorder.stop('Time limit reached')
            if self.listener and not self.listener.is_alive(): self.recorder.stop('Listener stopped')
            lines=list(self.recorder.lines); ended=self.recorder.stopped; skipped=self.recorder.skipped
        if self.lines()!=self.record_base+lines: self.set_lines(self.record_base+lines)
        self.record_status.setText(f'● RECORDING  ·  {max(0,int(self.record_deadline-time.monotonic())+1)}s left  ·  {skipped} unsupported keys skipped')
        if ended: self.finish_recording()
    def finish_recording(self):
        if not self.recording: return
        self.record_timer.stop()
        with self.lock:
            if not self.recorder.stopped: self.recorder.stop()
            lines=list(self.recorder.lines); reason=self.recorder.reason; skipped=self.recorder.skipped
        if self.listener:
            try: self.listener.stop()
            except Exception as exc: self.window.logged.emit('Recorder stop warning: '+str(exc))
            self.listener=None
        self.recording=False; self.set_lines(self.record_base+lines); self.record_status.setText(f'{reason} · {len(lines)} actions added · {skipped} unsupported keys skipped. Review before saving.')
        self.window.setWindowTitle('FLOW Studio — XS Series'); self.window.logged.emit('Shortcut recording stopped.'); self.window.set_engine_status()
