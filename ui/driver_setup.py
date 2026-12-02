"""First-run driver guide. Probe runs in a bounded, non-filtering child."""
import sys
from pathlib import Path
from PySide6.QtCore import Qt, QUrl, QProcess, QTimer
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFileDialog, QMessageBox
from core.driver_setup import OFFICIAL_URL, external_dll, dll_ready, import_dll, mark_verified


class DriverSetup(QDialog):
    def __init__(self, parent, data_dir):
        super().__init__(parent); self.data_dir=Path(data_dir); self.setWindowTitle('FLOW Studio — Driver setup'); self.resize(620,490)
        self.process=QProcess(self); self.process.finished.connect(self.finished_probe); self.process.errorOccurred.connect(self.process_error)
        self.timeout=QTimer(self); self.timeout.setSingleShot(True); self.timeout.timeout.connect(self.timed_out)
        self.expired=False
        root=QVBoxLayout(self); root.setSpacing(12)
        def label(text, name='muted'):
            w=QLabel(text); w.setObjectName(name); w.setWordWrap(True); w.setTextFormat(Qt.TextFormat.PlainText); root.addWidget(w); return w
        def button(text, fn):
            b=QPushButton(text); b.clicked.connect(fn); root.addWidget(b); return b
        label('FIRST RUN / INPUT BACKEND','eyebrow'); label('Connect your mouse','pageTitle')
        label('1. Download Interception v1.0.1 from its official release. Extract the ZIP. FLOW Studio does not download, install or remove kernel drivers.')
        button('Open official driver download',lambda: QDesktopServices.openUrl(QUrl(OFFICIAL_URL)))
        label('2. If the driver is not already installed, keep a spare keyboard and mouse available. Read the upstream instructions, run the official installer separately as administrator and reboot if needed. Never disable Windows security protections. If blocked, stop.')
        label('3. Select library/x64/interception.dll from the extracted official ZIP (or your previously working copy). The exact tested SHA-256 is required.')
        self.select=button('Select official x64 DLL…',self.choose)
        self.dll_status=label(''); self.update_status()
        label('4. Connect the XS Flow 2.4 GHz receiver and run the read-only check. No input filters or macros will be activated.')
        self.check=button('Check driver and receiver',self.probe)
        self.result=label('Not checked. You can finish setup later.')
        root.addStretch(1)
        self.close_button=button('Close / finish later',self.accept)

    def update_status(self):
        self.dll_status.setText('Verified DLL available in FLOW user data.' if dll_ready(self.data_dir) else 'DLL missing or not supported.')

    def choose(self):
        name,_=QFileDialog.getOpenFileName(self,'Select official x64 Interception DLL','','Interception DLL (interception.dll);;DLL (*.dll)')
        if not name: return
        try:
            import_dll(name,self.data_dir)
            marker=self.data_dir/'driver_setup.json'; marker.unlink(missing_ok=True)
            self.result.setText('Library accepted. Run the receiver check next.')
        except (ValueError,OSError) as exc:
            QMessageBox.warning(self,'DLL not imported',str(exc))
        self.update_status()

    def busy(self, value):
        self.select.setEnabled(not value); self.check.setEnabled(not value); self.close_button.setEnabled(not value)

    def probe(self):
        if not dll_ready(self.data_dir): self.result.setText('Select the supported library first.'); return
        try: (self.data_dir/'driver_setup.json').unlink(missing_ok=True)
        except OSError: self.result.setText('Cannot clear old setup check. Check permissions.'); return
        self.expired=False; self.busy(True); self.result.setText('Checking driver and receiver…')
        args=['--driver-check'] if getattr(sys,'frozen',False) else [str(Path(__file__).resolve().parents[1]/'main.py'),'--driver-check']
        self.process.start(sys.executable,args); self.timeout.start(12000)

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
            self.result.setText('PASS — driver and one matching keyboard/mouse pair detected. Close and manually test in Notepad.'); self.close_button.setText('Finish setup'); return
        self.result.setText({2:'DLL missing or invalid.',3:'Receiver unavailable or ambiguous. Connect one supported USB receiver.',4:'Driver context or target slots unavailable. Check installation and reboot requirements.',5:'Windows x64 is required.'}.get(code,'Check failed. See the driver setup guide.'))

    def reject(self):
        if self.process.state() != QProcess.ProcessState.NotRunning: return
        super().reject()

    def closeEvent(self,event):
        if self.process.state() != QProcess.ProcessState.NotRunning: event.ignore(); return
        super().closeEvent(event)
