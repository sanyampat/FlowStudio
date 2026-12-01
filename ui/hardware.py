"""Qt hardware panel. Native HID I/O runs in a single background worker."""
import json
import queue
import threading
import time
from datetime import datetime, timezone
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLabel,
    QCheckBox, QComboBox, QSpinBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QPlainTextEdit, QApplication, QMessageBox)
from core.telemetry import (TelemetryState, query_status, load_settings, save_settings,
                            DEFAULT_SETTINGS, INTERVALS, MODES, STATUS_REQUEST)


def label(text, name='muted'):
    w = QLabel(text); w.setObjectName(name); w.setWordWrap(True)
    w.setTextFormat(Qt.TextFormat.PlainText)
    return w


def card(parent_layout, title):
    frame = QFrame(); frame.setObjectName('card'); parent_layout.addWidget(frame)
    layout = QVBoxLayout(frame); layout.setContentsMargins(18,16,18,16); layout.setSpacing(9)
    layout.addWidget(label(title,'cardTitle')); return layout


def button(text, callback):
    b = QPushButton(text); b.clicked.connect(callback); return b


class Hardware(QWidget):
    def __init__(self, window, path):
        super().__init__(window)
        self.window = window; self.path = path; self.state = TelemetryState()
        self.result = queue.Queue(); self.worker = None; self.closed = False
        self.history_snapshot = None; self.next_due = 0; self.device_count = 0; self.scan_error = None
        self.settings_error = None
        try: settings = load_settings(path)
        except Exception as e:
            settings = DEFAULT_SETTINGS.copy(); self.settings_error = str(e)
        layout = QVBoxLayout(self); layout.setContentsMargins(0,0,0,0); layout.setSpacing(12)
        c = card(layout,'Receiver / live status')
        self.connection = label('Scanning receiver…','device'); c.addWidget(self.connection)
        c.addWidget(label('USB 2.4 GHz  ·  VID 32C2 / PID 0066  ·  Vendor collection FFB5:0001'))
        self.table = QTableWidget(0,3); self.table.setHorizontalHeaderLabels(['Collection','Usage page : usage','Interface'])
        self.table.verticalHeader().hide(); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers); self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setMinimumHeight(205); c.addWidget(self.table)
        c.addWidget(button('Refresh receiver',window.refresh))
        c = card(layout,'Battery / experimental telemetry')
        self.value = label('—','pageTitle'); c.addWidget(self.value)
        self.detail = label('No sample yet.'); c.addWidget(self.detail)
        c.addWidget(label('The firmware byte may remain at 56% even when battery charge changes. This is not a validated battery meter. No low-battery alerts are generated.','tiny'))
        self.auto = QCheckBox('Enable periodic status queries (this session only)'); c.addWidget(self.auto)
        self.auto.toggled.connect(self.toggle)
        row = QHBoxLayout(); row.addWidget(label('Refresh interval')); self.interval = QComboBox()
        for seconds in INTERVALS: self.interval.addItem(f'{seconds} seconds',seconds)
        self.interval.setCurrentIndex(self.interval.findData(settings['interval_seconds'])); row.addWidget(self.interval,1)
        self.read_btn = button('Read status now',self.request); row.addWidget(self.read_btn); c.addLayout(row)
        c.addWidget(label('Each request sends only B5 01 00 00 00 00 00 00 to the verified vendor interface. Receiver replies do not prove the mouse radio is awake.','tiny'))
        self.raw = QPlainTextEdit(); self.raw.setReadOnly(True); self.raw.setObjectName('editor'); self.raw.setFixedHeight(100); c.addWidget(self.raw)
        self.history = QTableWidget(0,3); self.history.setHorizontalHeaderLabels(['Sample time (local)','Candidate %','Status byte']); self.history.verticalHeader().hide()
        self.history.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch); self.history.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.history.setMinimumHeight(150); c.addWidget(self.history)
        c.addWidget(button('Copy session diagnostics',self.copy_diagnostics))
        c = card(layout,'Device settings / physical controls')
        c.addWidget(label('DPI and extra-button mode are controlled on the mouse. Record your known settings here; these notes do not read or change the hardware.'))
        row = QHBoxLayout(); row.addWidget(label('DPI note')); self.dpi = QComboBox(); self.dpi.addItem('Unknown',0); [self.dpi.addItem(f'{n} DPI',n) for n in (400,800,1600,2400,3200)]; old=settings['dpi_note']; self.dpi.addItem(f'{old} DPI (legacy note)',old) if self.dpi.findData(old)<0 else None; self.dpi.setCurrentIndex(self.dpi.findData(old)); row.addWidget(self.dpi,1); c.addLayout(row)
        row = QHBoxLayout(); row.addWidget(label('Extra-button mode note')); self.mode = QComboBox(); self.mode.addItems(list(MODES)); self.mode.setCurrentText(settings['mode_note']); row.addWidget(self.mode,1); c.addLayout(row)
        c.addWidget(label('Hardware DPI, report rate, sleep timeout and onboard button programming have no verified write commands.','tiny'))
        row = QHBoxLayout(); row.addWidget(button('Save hardware preferences',self.save)); row.addWidget(button('Open Windows mouse settings',self.windows_settings)); c.addLayout(row)
        c.addWidget(label('Windows mouse settings affect other pointing devices as well. FLOW Studio does not change them automatically.','tiny'))
        self.prefs_status = label('Preferences loaded.' if not self.settings_error else 'Preferences could not be loaded; original file preserved until Save.','tiny'); c.addWidget(self.prefs_status)
        layout.addStretch(1)
        self.timer = QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(250)
        self.interval.currentIndexChanged.connect(self.interval_changed)
        self.render()

    def recording(self):
        return bool(getattr(getattr(self.window,'studio',None),'recording',False))

    def observe(self, devices, error=None):
        self.device_count = len(devices); self.scan_error = error
        if self.state.observe(devices): self.next_due = time.monotonic()
        usage = {(1,2):'Mouse',(1,6):'Keyboard',(1,128):'System control',(12,1):'Consumer control',(0xFFB5,1):'Vendor-specific'}
        self.table.setRowCount(len(devices))
        for i,d in enumerate(devices):
            page,code = d.get('usage_page',0),d.get('usage',0)
            for j,v in enumerate((usage.get((page,code),'Other'),f'{page:04X} : {code:04X}',str(d.get('interface_number','—')))):
                self.table.setItem(i,j,QTableWidgetItem(v))
        self.render()

    def interval_changed(self, *_):
        self.next_due = time.monotonic() + self.interval.currentData()

    def toggle(self, checked):
        if checked: self.next_due = time.monotonic()
        self.render()

    def request(self, *_):
        if self.closed or self.worker is not None or self.state.path is None or self.recording(): return
        generation, path = self.state.generation, self.state.path
        def work():
            try: item = (generation, query_status(path), None)
            except Exception as e: item = (generation,None,str(e) or type(e).__name__)
            self.result.put(item)
        self.worker = threading.Thread(target=work, name='FlowStatusQuery', daemon=True)
        self.worker.start(); self.render()

    def tick(self):
        if self.closed: return
        if self.worker is not None and not self.worker.is_alive():
            self.worker = None
            try: generation,sample,error = self.result.get_nowait()
            except queue.Empty: pass
            else:
                if self.state.complete(generation,sample,error):
                    if error: self.window.logged.emit('Telemetry: '+error)
                    self.next_due = time.monotonic() + self.interval.currentData()
        if self.auto.isChecked() and time.monotonic() >= self.next_due: self.request()
        self.render()

    def render(self):
        s = self.state; latest = s.latest; busy = self.worker is not None
        self.connection.setText('Receiver detection error: '+self.scan_error if self.scan_error else
            f'Receiver detected · {self.device_count} HID collections' if self.device_count else 'Receiver disconnected')
        self.read_btn.setEnabled(not self.closed and not busy and s.path is not None and not self.recording())
        if latest is not None:
            candidate = latest.candidate_percent
            self.value.setText(f'{candidate}% reported · unverified' if candidate is not None else 'Candidate unavailable')
            age = max(0,int((datetime.now(timezone.utc)-latest.received).total_seconds()))
            detail = f'Last reply {age}s ago · {len(s.history)} samples retained.'
            if s.repeats > 1: detail += f' Same candidate in {s.repeats} consecutive replies.'
            if age > max(120,2*self.interval.currentData()): detail += ' Stale sample.'
            if s.error: detail += ' Last request failed; value is historical.'
        else:
            self.value.setText('—'); detail = 'No status sample yet.'
        if s.path is None: detail = 'No unique vendor collection available. Queries blocked.'
        elif busy: detail += ' Reading status…'
        elif self.recording(): detail += ' Polling paused while recording.'
        if s.error: detail += ' Error: '+s.error
        self.detail.setText(detail)
        raw = 'TX: '+STATUS_REQUEST.hex(' ').upper()+'\nRX: '+(latest.raw_hex if latest else '—')
        if self.raw.toPlainText()!=raw: self.raw.setPlainText(raw)
        if self.history_snapshot != tuple((x.received.isoformat(),x.raw_hex) for x in s.history):
            self.history.setRowCount(len(s.history))
            for i,x in enumerate(reversed(s.history)):
                for j,v in enumerate((x.received.astimezone().strftime('%H:%M:%S'),str(x.candidate_percent) if x.candidate_percent is not None else '—',f'0x{x.raw[2]:02X}')):
                    self.history.setItem(i,j,QTableWidgetItem(v))
            self.history_snapshot = tuple((x.received.isoformat(),x.raw_hex) for x in s.history)

    def copy_diagnostics(self):
        QApplication.clipboard().setText(json.dumps({'receiver':'32C2:0066','collections':self.device_count,'status_query':STATUS_REQUEST.hex(' ').upper(),'interpretation':'Unverified battery candidate; receiver response only','error':self.state.error,'samples':[x.to_dict() for x in self.state.history]},indent=2))
        self.window.logged.emit('Copied hardware session diagnostics to clipboard.')

    def save(self):
        try:
            save_settings(self.path,{'interval_seconds':self.interval.currentData(),'dpi_note':self.dpi.currentData(),'mode_note':self.mode.currentText()})
            self.prefs_status.setText('Preferences saved locally. No hardware settings changed.')
        except Exception as e: QMessageBox.warning(self,'Could not save preferences',str(e))

    def windows_settings(self):
        if not QDesktopServices.openUrl(QUrl('ms-settings:mousetouchpad')):
            QMessageBox.information(self,'Windows settings','Open Settings → Bluetooth & devices → Mouse manually.')

    def shutdown(self):
        self.auto.setChecked(False)
        if self.worker is not None and self.worker.is_alive():
            return False
        self.closed = True; self.timer.stop()
        return True
