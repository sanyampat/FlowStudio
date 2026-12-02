"""Consent-based automatic driver setup with manual fallback and isolated probe."""
import sys
from pathlib import Path
from PySide6.QtCore import Qt, QUrl, QProcess, QTimer, QThread
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPushButton, QFileDialog, QMessageBox
from core.driver_setup import OFFICIAL_URL, dll_ready, verified_bytes, import_verified_bytes, mark_verified
from core.driver_install import download_dll, install_missing_driver, service_state, ElevationCancelled, has_pending


class SetupTask(QThread):
    def __init__(self, parent, action, data_dir):
        super().__init__(parent); self.action=action; self.data_dir=data_dir
        self.result=None; self.error=None; self.cancelled=False
    def run(self):
        try: self.result=self.action(self.data_dir)
        except ElevationCancelled: self.cancelled=True
        except Exception as exc: self.error=str(exc)


class DriverSetup(QDialog):
    def __init__(self, parent, data_dir):
        super().__init__(parent); self.data_dir=Path(data_dir); self.setWindowTitle('FLOW Studio — Driver setup'); self.resize(640,580)
        self.process=QProcess(self); self.process.finished.connect(self.finished_probe); self.process.errorOccurred.connect(self.process_error)
        self.timeout=QTimer(self); self.timeout.setSingleShot(True); self.timeout.timeout.connect(self.timed_out)
        self.expired=False; self.task=None; self.can_install=False
        root=QVBoxLayout(self); root.setSpacing(10)
        def label(text, name='muted'):
            w=QLabel(text); w.setObjectName(name); w.setWordWrap(True); w.setTextFormat(Qt.TextFormat.PlainText); root.addWidget(w); return w
        def button(text, fn):
            b=QPushButton(text); b.clicked.connect(fn); root.addWidget(b); return b
        label('FIRST RUN / INPUT BACKEND','eyebrow'); label('Connect your mouse','pageTitle')
        label('Connect one XS Flow USB receiver. Automatic setup obtains the pinned official Interception v1.0.1 library if needed and checks your existing driver first. No macros or input filters are activated.')
        self.auto=button('Set up required components',self.automatic); self.auto.setObjectName('primary'); self.auto.setDefault(True)
        self.dll_status=label(''); self.update_status()
        self.result=label('Not checked. You can finish setup later.')
        self.install=button('Install missing driver (administrator approval)…',self.install_driver); self.install.setEnabled(False)
        label('Only use automatic installation if the driver is missing. This legacy kernel filter can affect all keyboard/mouse input and may conflict with games or security software. Windows 11 support is not guaranteed. Keep a spare input device and a recovery plan. Never disable Windows security protections.')
        label('MANUAL / OFFLINE FALLBACK','eyebrow')
        self.official=button('Open official driver download and instructions',lambda: QDesktopServices.openUrl(QUrl(OFFICIAL_URL)))
        self.select=button('Select official x64 DLL…',self.choose)
        self.check=button('Check driver and receiver',self.probe)
        root.addStretch(1)
        self.close_button=button('Close / finish later',self.accept)

    def update_status(self):
        status='Verified external library available.' if dll_ready(self.data_dir) else 'Official x64 library not yet configured.'
        if has_pending(self.data_dir): status+=' Previous installation requires restart and successful check.'
        self.dll_status.setText(status)

    def choose(self):
        name,_=QFileDialog.getOpenFileName(self,'Select official x64 Interception DLL','','Interception DLL (interception.dll);;DLL (*.dll)')
        if not name: return
        self.can_install=False; self.install.setEnabled(False)
        try:
            data=verified_bytes(name)
            (self.data_dir/'driver_setup.json').unlink(missing_ok=True)
            import_verified_bytes(data,self.data_dir)
            self.result.setText('Library accepted. Run the receiver check next.')
        except (ValueError,OSError) as exc: QMessageBox.warning(self,'DLL not imported',str(exc))
        self.update_status()

    def busy(self,value):
        for b in (self.auto,self.select,self.check,self.close_button,self.official): b.setEnabled(not value)
        self.install.setEnabled(not value and self.can_install)

    def automatic(self):
        if dll_ready(self.data_dir): self.probe(); return
        if QMessageBox.question(self,'Download official library','Download Interception v1.0.1 from github.com and verify its pinned SHA-256? Only the verified x64 DLL will be imported. This does not install a kernel driver.',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes: return
        self.start_task(download_dll,'Downloading and verifying official library…')

    def start_task(self, action, message):
        self.can_install=False; self.busy(True); self.result.setText(message)
        self.task=SetupTask(self,action,self.data_dir); self.task.finished.connect(self.task_finished); self.task.start()

    def install_driver(self):
        if not self.can_install: return
        answer=QMessageBox.question(self,'Install a kernel input driver?',
            'FLOW will download the pinned official Interception installer, verify its hash and request Windows administrator approval to run /install. This changes system-wide keyboard and mouse filters and requires a Windows Restart. Keep a spare input device and recovery access; close games and save work. The legacy driver may be blocked or incompatible. Never bypass security warnings. Continue?',
            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
        if answer==QMessageBox.StandardButton.Yes: self.start_task(install_missing_driver,'Waiting for verified official installer and administrator approval. Do not close or interrupt the installer.')

    def task_finished(self):
        task=self.task; self.task=None; self.busy(False); self.update_status()
        if task.cancelled: self.result.setText('Administrator approval cancelled. No automatic retry. Run the check again if desired.')
        elif task.error: self.result.setText('Setup stopped: '+task.error+'\nUse manual setup if appropriate. Do not disable Windows security.');
        elif task.action is download_dll: self.probe()
        else:
            self.result.setText(f'Official installer exited with code {task.result}. This is not proof of installation. Save work, use Windows Start > Power > Restart (not Shut down), then reopen FLOW and check again. Do not reinstall automatically.')
        task.deleteLater()

    def probe(self):
        self.can_install=False; self.install.setEnabled(False)
        if not dll_ready(self.data_dir): self.result.setText('Use automatic setup or select the supported library first.'); return
        try: (self.data_dir/'driver_setup.json').unlink(missing_ok=True)
        except OSError: self.result.setText('Cannot clear old setup check. Check permissions.'); return
        self.expired=False; self.busy(True); self.result.setText('Checking driver and receiver without input filters…')
        args=['--driver-check'] if getattr(sys,'frozen',False) else [str(Path(__file__).resolve().parents[1]/'main.py'),'--driver-check']
        self.process.start(sys.executable,args); self.timeout.start(20000)

    def timed_out(self):
        self.expired=True; self.process.kill(); self.result.setText('Check timed out. Driver may be unavailable; do not enable macros.')

    def process_error(self,error):
        if error == QProcess.ProcessError.FailedToStart:
            self.timeout.stop(); self.busy(False); self.result.setText('Unable to start the check. Reopen FLOW Studio and retry.')

    def finished_probe(self, code, status):
        self.timeout.stop(); self.busy(False)
        if self.expired: return
        if status != QProcess.ExitStatus.NormalExit:
            self.result.setText('Driver check crashed. Do not enable macros.'); return
        if code == 0:
            try: mark_verified(self.data_dir)
            except (OSError,RuntimeError): self.result.setText('Driver detected, but setup confirmation could not be saved.'); return
            self.update_status(); self.result.setText('PASS — existing driver and one matching keyboard/mouse pair detected. No reinstall needed. Close and manually test in Notepad.'); self.close_button.setText('Finish setup'); return
        if code == 4:
            state=service_state()
            if state=='missing' and not has_pending(self.data_dir):
                self.can_install=True; self.install.setEnabled(True); self.result.setText('No working driver found and no existing registration detected. You may install the official driver with administrator approval.'); return
            self.result.setText('Driver unavailable (registered, partial, unknown, or previous install pending). Automatic repair/reinstall is blocked. Restart if needed; consult the manual guide.'); return
        self.result.setText({2:'DLL missing or invalid.',3:'Receiver unavailable or ambiguous. Connect one supported USB receiver.',5:'Native Windows x64 is required.',6:'Restart required. Save work, choose Windows Restart, then reopen FLOW.',7:'Cannot verify restart status. Setup remains blocked; consult the manual guide.'}.get(code,'Check failed. See the driver setup guide.'))

    def in_progress(self):
        return self.task is not None or self.process.state()!=QProcess.ProcessState.NotRunning
    def accept(self):
        if self.in_progress(): return
        super().accept()
    def reject(self):
        if self.in_progress(): return
        super().reject()
    def closeEvent(self,event):
        if self.in_progress(): event.ignore(); return
        super().closeEvent(event)
