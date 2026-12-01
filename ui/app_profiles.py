"""Application rule editor, independent of the button mapping editor."""
import os
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWidget,QFrame,QVBoxLayout,QHBoxLayout,QLabel,QPushButton,QCheckBox,QComboBox,QLineEdit,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QFileDialog,QMessageBox)
from core.app_profiles import Rules, exe_key


def label(text,style='muted'):
    w=QLabel(text); w.setObjectName(style); w.setWordWrap(True); w.setTextFormat(Qt.TextFormat.PlainText); return w


class AppProfiles(QWidget):
    def __init__(self, window, path):
        super().__init__(); self.window=window; self.error=None; self.last_exe=None; self.links={}
        try:
            self.rules=Rules(path,window.profiles); self.links=dict(self.rules.links)
        except Exception as e:
            self.rules=None; self.error=str(e)
        l=QVBoxLayout(self); l.setContentsMargins(0,0,0,0); l.setSpacing(9)
        l.addWidget(label('06  /  AUTOMATION','eyebrow')); l.addWidget(label('Smart profiles','pageTitle'))
        l.addWidget(label('Switch button mappings as you move between applications. Your editing profile stays independent of the live profile.'))
        status_card=QFrame(); status_card.setObjectName('card'); l.addWidget(status_card); status_layout=QVBoxLayout(status_card); status_layout.setContentsMargins(14,12,14,12); status_layout.setSpacing(7)
        self.auto=QCheckBox('Enable automatic application profiles'); status_layout.addWidget(self.auto); self.auto.toggled.connect(self.toggle)
        self.live=label('Manual mode','cardTitle'); status_layout.addWidget(self.live)
        self.last=label('Last external app: —'); status_layout.addWidget(self.last)
        row=QHBoxLayout(); row.addWidget(label('Fallback profile'),0); self.fallback=QComboBox(); row.addWidget(self.fallback,1); status_layout.addLayout(row)
        status_layout.addWidget(label('Unlinked applications use the fallback. Unknown executable or FLOW Studio itself: original input.'))
        self.table=QTableWidget(0,2); self.table.setHorizontalHeaderLabels(['Executable','Profile']); self.table.verticalHeader().hide(); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch); self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows); self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection); self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers); self.table.itemSelectionChanged.connect(self.select_rule); self.table.setMinimumHeight(110); self.table.setAlternatingRowColors(True); l.addWidget(self.table,1)
        editor=QFrame(); editor.setObjectName('card'); l.addWidget(editor); form=QVBoxLayout(editor); form.setContentsMargins(14,12,14,12); form.setSpacing(7); form.addWidget(label('Link an application','cardTitle'))
        row=QHBoxLayout(); self.exe=QLineEdit(); self.exe.setPlaceholderText('Code.exe'); row.addWidget(self.exe,2)
        browse=QPushButton('Browse…'); browse.clicked.connect(self.browse); row.addWidget(browse)
        use=QPushButton('Use last app'); use.clicked.connect(self.use_last); row.addWidget(use); form.addLayout(row)
        row=QHBoxLayout(); self.target=QComboBox(); row.addWidget(self.target,1); self.add_btn=QPushButton('Add / update rule'); self.add_btn.clicked.connect(self.add); row.addWidget(self.add_btn); self.remove_btn=QPushButton('Remove selected'); self.remove_btn.clicked.connect(self.remove); row.addWidget(self.remove_btn); form.addLayout(row)
        self.save_btn=QPushButton('Save rules'); self.save_btn.setObjectName('primary'); self.save_btn.clicked.connect(self.save); form.addWidget(self.save_btn)
        l.addWidget(label('Rules match executable filenames, case-insensitively. Save rules and start the engine once; switching apps does not restart it. Editing or saving rules stops the engine.','tiny'))
        self.refresh_choices(initial=True); self.render(); self.fallback.activated.connect(lambda _index: self.window.stop())
        if self.error:
            l.addWidget(label('App profile file could not be loaded; original file preserved. '+self.error)); self.auto.setEnabled(False); self.save_btn.setEnabled(False); self.add_btn.setEnabled(False); self.remove_btn.setEnabled(False)

    def toggle(self, checked):
        self.window.stop(); self.window.update_profile_mode(); self.window.refresh_focus()

    def refresh_choices(self, initial=False):
        old=self.fallback.currentData() if not initial else (self.rules.fallback if self.rules else None)
        target=self.target.currentText()
        self.fallback.clear(); self.fallback.addItem('Original input (no macros)',None)
        for name in self.window.profiles: self.fallback.addItem(name,name)
        index=self.fallback.findData(old); self.fallback.setCurrentIndex(max(0,index))
        self.target.clear(); self.target.addItems(self.window.profiles)
        if target in self.window.profiles: self.target.setCurrentText(target)

    def render(self):
        self.table.setRowCount(len(self.links))
        for row,(name,profile) in enumerate(sorted(self.links.items())):
            self.table.setItem(row,0,QTableWidgetItem(name)); self.table.setItem(row,1,QTableWidgetItem(profile))

    def select_rule(self):
        row=self.table.currentRow()
        if row>=0 and self.table.item(row,0) and self.table.item(row,1):
            self.exe.setText(self.table.item(row,0).text()); self.target.setCurrentText(self.table.item(row,1).text())

    def browse(self):
        path,_=QFileDialog.getOpenFileName(self,'Select application executable','','Executables (*.exe)')
        if path: self.exe.setText(exe_key(path))

    def use_last(self):
        if self.last_exe: self.exe.setText(self.last_exe)
        else: QMessageBox.information(self,'No application detected','Switch to an application for a moment, then return to FLOW Studio.')

    def add(self):
        try:
            name=exe_key(self.exe.text()); profile=self.target.currentText()
            if profile not in self.window.profiles: raise ValueError('Select a profile.')
            if name in self.links and self.links[name]!=profile and QMessageBox.question(self,'Replace rule?',f'Change {name} to {profile}?')!=QMessageBox.StandardButton.Yes: return
            self.window.stop(); self.links[name]=profile; self.render()
        except Exception as e: QMessageBox.warning(self,'Invalid rule',str(e))

    def remove(self):
        row=self.table.currentRow()
        if row>=0 and self.table.item(row,0):
            self.window.stop(); self.links.pop(self.table.item(row,0).text(),None); self.render()

    def dirty(self):
        return self.rules is not None and (self.links!=self.rules.links or self.fallback.currentData()!=self.rules.fallback)

    def save(self):
        if self.rules is None: return False
        self.window.stop()
        if self.window.engine.running:
            QMessageBox.warning(self,'Engine stopping','Retry after the engine stops.'); return False
        # Persist newly created profile names first, so the rule file never references unsaved profiles.
        if self.window.dirty and not self.window.save(): return False
        try:
            self.rules.save(self.fallback.currentData(),self.links,self.window.profiles)
            self.window.logged.emit('Application profile rules saved.'); return True
        except Exception as e: QMessageBox.warning(self,'Save rules failed',str(e)); return False

    def configure(self):
        if self.rules is None: raise RuntimeError('Application rules are unavailable.')
        if self.dirty(): raise RuntimeError('Save application profile rules before starting.')
        self.window.engine.configure_auto(self.window.profiles,self.rules.fallback,self.rules.links)

    def observe(self,focus):
        if focus is not None and focus.pid!=os.getpid():
            try: self.last_exe=exe_key(focus.exe); self.last.setText('Last external app: '+self.last_exe)
            except ValueError: pass
