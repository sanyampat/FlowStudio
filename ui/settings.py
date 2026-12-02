"""Application settings UI; all persistent changes are explicitly saved."""
from pathlib import Path
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QFrame,QLabel,QCheckBox,QPushButton,QMessageBox,QFileDialog,QComboBox)
import app_settings as settings

def label(s,style='muted'):
    w=QLabel(s); w.setObjectName(style); w.setWordWrap(True); w.setTextFormat(Qt.TextFormat.PlainText); return w

class Settings(QWidget):
    def __init__(self,window):
        super().__init__(); self.window=window; self.checks={}; root=QVBoxLayout(self); root.setContentsMargins(0,0,0,0); root.setSpacing(10)
        root.addWidget(label('08  /  PREFERENCES','eyebrow')); root.addWidget(label('Settings','pageTitle')); root.addWidget(label('Control startup, background operation and configuration backups.'))
        def card(title):
            f=QFrame(); f.setObjectName('card'); root.addWidget(f); l=QVBoxLayout(f); l.setContentsMargins(14,12,14,12); l.setSpacing(7); l.addWidget(label(title,'cardTitle')); return l
        def check(l,key,title,description):
            w=QCheckBox(title); self.checks[key]=w; l.addWidget(w); l.addWidget(label(description,'tiny')); return w
        l=card('Driver setup')
        l.addWidget(label('Download the verified official library, check your receiver and install the driver only if missing, with administrator approval.'))
        setup=QPushButton('Open driver setup'); setup.clicked.connect(window.open_driver_setup); l.addWidget(setup)
        l=card('Startup & background')
        self.launch=QCheckBox('Launch FLOW Studio when I sign in to Windows'); l.addWidget(self.launch)
        self.registry_status=label('','tiny'); l.addWidget(self.registry_status)
        check(l,'start_in_tray','Start in the system tray','Applies to Windows sign-in launches. A manual launch opens the window.')
        check(l,'close_to_tray','Keep running when I close the window','Use Quit in the tray menu to fully exit; recording prevents hiding.')
        check(l,'auto_engine','Automatically activate macros at launch','Explicit permission to start the device-specific engine using saved mappings. No automatic retry after failure or emergency stop unless controlled receiver reconnection is separately enabled.')
        check(l,'auto_reconnect','Resume after USB receiver reconnection','Opt-in. Only after a previously active engine loses its receiver, two successful scans and full cleanup. Never after a pause, emergency stop or watchdog failure. Disabled for manual verification mode.')
        l=card('Session preferences')
        check(l,'smart_profiles','Restore automatic application profiles','Uses saved application rules.')
        check(l,'gestures','Restore advanced gestures','Enables saved gesture rules; directional capture may affect pointer latency.')
        check(l,'live_dpi','Restore passive DPI monitoring','No battery polling or HID writes are enabled by this option.')
        check(l,'manual_verification','Run manual passthrough verification on startup','For diagnostics after hardware or driver changes.')
        check(l,'pause_hotkey','Enable global pause shortcut (Ctrl + Alt + F10)','Stops macros; resume deliberately from the window or tray. Ctrl + Alt + F12 remains the emergency stop.')
        row=QHBoxLayout(); row.addWidget(label('Startup profile')); self.profile=QComboBox(); row.addWidget(self.profile,1); l.addLayout(row)
        use=QPushButton('Use current session preferences'); use.clicked.connect(self.use_current); l.addWidget(use)
        l=card('Profile backups')
        check(l,'auto_backup','Back up profiles before saving changes','Keeps the ten most recent previous profile files locally.')
        row=QHBoxLayout()
        for title,fn in [('Export profiles',window.export_profiles),('Import / merge',window.import_profiles),('Open backups',self.open_backups)]:
            b=QPushButton(title); b.clicked.connect(fn); row.addWidget(b)
        l.addLayout(row); l.addWidget(label('Profile JSON only. Macro library, app rules and gesture settings remain separate and are not overwritten by import.'))
        b=QPushButton('Save application settings'); b.setObjectName('primary'); b.clicked.connect(self.commit); root.addWidget(b)
        self.status=label('','tiny'); root.addWidget(self.status); root.addStretch(1)
        self.reload()
    def refresh_profiles(self):
        old=self.profile.currentText() or self.window.prefs['active_profile']; self.profile.clear(); self.profile.addItems(self.window.profiles)
        if old in self.window.profiles: self.profile.setCurrentText(old)
    def reload(self):
        for k,w in self.checks.items(): w.setChecked(self.window.prefs[k])
        self.refresh_profiles(); self.profile.setCurrentText(self.window.prefs['active_profile'])
        try:
            current=settings.read_startup(); self.launch.setChecked(current is not None); self.registry_status.setText('Startup entry installed.' if current else 'No startup entry installed.'); self.launch.setEnabled(True)
        except Exception as e:
            self.launch.setEnabled(False); self.registry_status.setText('Startup registry unavailable: '+str(e))
        self.status.setText(self.window.prefs_error or 'Changes take effect after Save. Session defaults apply next launch.')
    def use_current(self):
        w=self.window
        for key,widget in [('smart_profiles',w.apps.auto),('gestures',w.gestures.enabled),('live_dpi',w.hardware.live),('manual_verification',w.verify_startup)]: self.checks[key].setChecked(widget.isChecked())
        self.profile.setCurrentText(w.current)
    def commit(self):
        prefs={k:w.isChecked() for k,w in self.checks.items()}; prefs['active_profile']=self.profile.currentText()
        if prefs['auto_engine'] and not self.window.prefs['auto_engine']:
            if QMessageBox.question(self,'Allow automatic engine activation?','FLOW Studio will start the device-specific macro engine on future launches, using saved mappings and existing driver checks. Continue?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
        changed=False; old=None
        try:
            if self.launch.isEnabled():
                old=settings.read_startup(); new=settings.startup_command() if self.launch.isChecked() else None
                if old!=new: settings.write_startup(new); changed=True
            settings.save(self.window.settings_path,prefs)
        except Exception as e:
            if changed:
                try: settings.write_startup(old)
                except Exception as rollback: e=RuntimeError(f'{e}; startup rollback failed: {rollback}')
            QMessageBox.warning(self,'Settings not saved',str(e)); return
        self.window.prefs=prefs; self.window.prefs_error=None; self.window.configure_hotkey(); self.reload(); self.window.logged.emit('Application settings saved.'); self.window.toast.notify('Application settings saved','success')
    def open_backups(self):
        folder=self.window.settings_path.parent/'backups'; folder.mkdir(parents=True,exist_ok=True); QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
