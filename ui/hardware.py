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
    QHeaderView, QAbstractItemView, QPlainTextEdit, QApplication, QMessageBox, QTabWidget, QScrollArea)
from ui.premium import AdaptiveRow
from core.dpi_monitor import monitor, STAGES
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
        self.dpi_worker = None; self.dpi_stop = threading.Event(); self.dpi_request = threading.Event()
        self.dpi_results = queue.Queue(); self.dpi_session = 0; self.dpi_ready = False; self.dpi_busy = False
        self.dpi_event = None; self.dpi_error = None
        self.history_snapshot = None; self.next_due = 0; self.device_count = 0; self.scan_error = None
        self.settings_error = None
        try: settings = load_settings(path)
        except Exception as e:
            settings = DEFAULT_SETTINGS.copy(); self.settings_error = str(e)
        layout = QVBoxLayout(self); layout.setContentsMargins(0,0,0,0); layout.setSpacing(12)
        tabs=QTabWidget(); self.tabs=tabs; tabs.setDocumentMode(True); tabs.setMinimumHeight(270); layout.addWidget(tabs,1)
        def tab(name):
            scroll=QScrollArea(); scroll.setWidgetResizable(True); scroll.setObjectName('pageScroll'); panel=QWidget(); panel.setObjectName('page'); inner=QVBoxLayout(panel); inner.setContentsMargins(12,12,12,12); inner.setSpacing(10); scroll.setWidget(panel); tabs.addTab(scroll,name); return inner
        live_layout=tab('Live device'); self.live_row=AdaptiveRow(960); live_layout.addLayout(self.live_row); live_layout.addStretch(1)
        receiver=QWidget(); receiver_layout=QVBoxLayout(receiver); receiver_layout.setContentsMargins(0,0,0,0); self.live_row.addWidget(receiver,1)
        c = card(receiver_layout,'Receiver / live status')
        self.connection = label('Scanning receiver…','device'); c.addWidget(self.connection)
        c.addWidget(label('USB 2.4 GHz  ·  VID 32C2 / PID 0066  ·  Vendor collection FFB5:0001'))
        self.table = QTableWidget(0,3); self.table.setHorizontalHeaderLabels(['Collection','Usage page : usage','Interface'])
        self.table.verticalHeader().hide(); self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers); self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.setMinimumHeight(194); self.table.setAlternatingRowColors(True); c.addWidget(self.table)
        c.addWidget(button('Refresh receiver',window.refresh))
        sensitivity=QWidget(); sensitivity_layout=QVBoxLayout(sensitivity); sensitivity_layout.setContentsMargins(0,0,0,0); self.live_row.addWidget(sensitivity,1)
        c = card(sensitivity_layout,'Sensitivity / live DPI stage')
        self.live_value = label('—','pageTitle'); c.addWidget(self.live_value)
        self.live_detail = label('Enable monitoring, then press the physical DPI button.'); c.addWidget(self.live_detail)
        row = QHBoxLayout(); self.stage_labels = []
        for i,(color,dpi,hex_color) in enumerate(STAGES):
            w = label(f'{color}\n{dpi} DPI*','status'); w.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.stage_labels.append(w); row.addWidget(w,1)
        c.addLayout(row)
        self.live = QCheckBox('Enable live DPI monitoring (this session only)'); c.addWidget(self.live)
        self.live.toggled.connect(self.toggle_live)
        c.addWidget(label('* Nominal DPI values inferred from advertised stages; LED colour and index observed. Press the physical DPI button to change sensitivity.','tiny'))
        battery_layout=tab('Battery diagnostics'); c = card(battery_layout,'Battery / experimental telemetry')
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
        prefs_layout=tab('Preferences'); c = card(prefs_layout,'Device settings / physical controls')
        c.addWidget(label('DPI and extra-button mode are controlled on the mouse. Record your known settings here; these notes do not read or change the hardware.'))
        row = QHBoxLayout(); row.addWidget(label('DPI note')); self.dpi = QComboBox(); self.dpi.addItem('Unknown',0); [self.dpi.addItem(f'{n} DPI',n) for n in (400,800,1600,2400,3200)]; old=settings['dpi_note']; self.dpi.addItem(f'{old} DPI (legacy note)',old) if self.dpi.findData(old)<0 else None; self.dpi.setCurrentIndex(self.dpi.findData(old)); row.addWidget(self.dpi,1); c.addLayout(row)
        row = QHBoxLayout(); row.addWidget(label('Extra-button mode note')); self.mode = QComboBox(); self.mode.addItems(list(MODES)); self.mode.setCurrentText(settings['mode_note']); row.addWidget(self.mode,1); c.addLayout(row)
        c.addWidget(label('Hardware DPI, report rate, sleep timeout and onboard button programming have no verified write commands.','tiny'))
        row = QHBoxLayout(); row.addWidget(button('Save hardware preferences',self.save)); row.addWidget(button('Open Windows mouse settings',self.windows_settings)); c.addLayout(row)
        c.addWidget(label('Windows mouse settings affect other pointing devices as well. FLOW Studio does not change them automatically.','tiny'))
        self.prefs_status = label('Preferences loaded.' if not self.settings_error else 'Preferences could not be loaded; original file preserved until Save.','tiny'); c.addWidget(self.prefs_status)
        prefs_layout.addStretch(1)
        self.timer = QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(250)
        self.interval.currentIndexChanged.connect(self.interval_changed)
        self.render()

    def recording(self):
        return bool(getattr(getattr(self.window,'studio',None),'recording',False))

    def observe(self, devices, error=None):
        self.device_count = len(devices); self.scan_error = error
        if self.state.observe(devices):
            self.next_due = time.monotonic()
            self.reset_live()
            if self.dpi_worker is not None: self.dpi_stop.set()
        usage = {(1,2):'Mouse',(1,6):'Keyboard',(1,128):'System control',(12,1):'Consumer control',(0xFFB5,1):'Vendor-specific'}
        self.table.setRowCount(len(devices))
        for i,d in enumerate(devices):
            page,code = d.get('usage_page',0),d.get('usage',0)
            for j,v in enumerate((usage.get((page,code),'Other'),f'{page:04X} : {code:04X}',str(d.get('interface_number','—')))):
                self.table.setItem(i,j,QTableWidgetItem(v))
        self.render()

    def reset_live(self):
        self.dpi_event = None; self.dpi_ready = False; self.dpi_busy = False
        self.dpi_error = None; self.dpi_session += 1

    def toggle_live(self, checked):
        self.reset_live()
        if self.dpi_worker is not None: self.dpi_stop.set()
        self.render()

    def start_live(self):
        if self.closed or self.worker is not None or self.dpi_worker is not None or self.state.path is None or self.recording(): return
        self.dpi_stop = threading.Event(); self.dpi_request = threading.Event()
        stop, request = self.dpi_stop,self.dpi_request
        generation, session, path = self.state.generation,self.dpi_session,self.state.path
        def emit(kind,value): self.dpi_results.put((generation,session,kind,value))
        def work():
            try: monitor(path,stop,request,emit)
            except Exception as e: emit('error',str(e) or type(e).__name__)
        self.dpi_worker = threading.Thread(target=work,name='FlowDPI',daemon=True)
        self.dpi_worker.start()

    def interval_changed(self, *_):
        self.next_due = time.monotonic() + self.interval.currentData()

    def toggle(self, checked):
        if checked: self.next_due = time.monotonic()
        self.render()

    def request(self, *_):
        if self.closed or self.worker is not None or self.state.path is None or self.recording(): return
        if self.live.isChecked():
            if self.dpi_ready and not self.dpi_busy and self.dpi_worker is not None and self.dpi_worker.is_alive():
                self.dpi_busy = True; self.dpi_request.set(); self.render()
            return
        if self.dpi_worker is not None: return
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
        if self.recording() and self.dpi_worker is not None and not self.dpi_stop.is_set():
            self.reset_live(); self.dpi_stop.set()
        while True:
            try: generation,session,kind,value = self.dpi_results.get_nowait()
            except queue.Empty: break
            if generation != self.state.generation or session != self.dpi_session: continue
            if kind == 'ready': self.dpi_ready = True
            elif kind == 'dpi': self.dpi_event = value
            elif kind in ('status','status_error'):
                self.dpi_busy = False
                self.state.complete(generation,value if kind=='status' else None,value if kind=='status_error' else None)
                self.next_due = time.monotonic() + self.interval.currentData()
            elif kind == 'error':
                self.live.setChecked(False); self.dpi_error = value
                self.window.logged.emit('DPI monitor: '+value)
        if self.dpi_worker is not None and not self.dpi_worker.is_alive():
            self.dpi_worker = None; self.dpi_ready = False; self.dpi_busy = False
        elif self.live.isChecked() and self.dpi_worker is None: self.start_live()
        if self.auto.isChecked() and time.monotonic() >= self.next_due: self.request()
        self.render()

    def render(self):
        s = self.state; latest = s.latest; busy = self.worker is not None or self.dpi_busy
        event = self.dpi_event
        self.live_value.setText(f'{STAGES[event.stage][1]} DPI* · {STAGES[event.stage][0]}' if event is not None else '—')
        self.live_value.setStyleSheet('color:'+STAGES[event.stage][2]+';' if event is not None else '')
        detail = ('Last observed stage '+str(event.stage)+' · '+event.received.astimezone().strftime('%H:%M:%S') if event is not None else
                  'Waiting for a physical DPI change.' if self.dpi_ready else 'Opening vendor listener…' if self.live.isChecked() and s.path else 'Enable monitoring, then press the physical DPI button.')
        if self.recording(): detail = 'Monitoring paused while recording.'
        elif self.dpi_error: detail = 'Monitoring stopped: '+self.dpi_error
        elif self.live.isChecked() and s.path is None: detail = 'Waiting for a unique receiver.'
        self.live_detail.setText(detail)
        for i,w in enumerate(self.stage_labels):
            active = event is not None and event.stage == i
            style = f'color:{STAGES[i][2]};border-color:{STAGES[i][2]};background:#222b34;' if active else ''
            if w.styleSheet()!=style: w.setStyleSheet(style)
        self.connection.setText('Receiver detection error: '+self.scan_error if self.scan_error else
            f'Receiver detected · {self.device_count} HID collections' if self.device_count else 'Receiver disconnected')
        self.read_btn.setEnabled(not self.closed and not busy and s.path is not None and not self.recording() and (self.dpi_ready if self.live.isChecked() else self.dpi_worker is None))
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
        QApplication.clipboard().setText(json.dumps({'receiver':'32C2:0066','collections':self.device_count,'status_query':STATUS_REQUEST.hex(' ').upper(),'interpretation':'Unverified battery candidate; receiver response only','error':self.state.error,'dpi_last_observed':self.dpi_event.to_dict() if self.dpi_event else None,'samples':[x.to_dict() for x in self.state.history]},indent=2))
        self.window.logged.emit('Copied hardware session diagnostics to clipboard.')

    def save(self):
        try:
            save_settings(self.path,{'interval_seconds':self.interval.currentData(),'dpi_note':self.dpi.currentData(),'mode_note':self.mode.currentText()})
            self.prefs_status.setText('Preferences saved locally. No hardware settings changed.'); self.window.logged.emit('Hardware preferences saved locally.')
        except Exception as e: QMessageBox.warning(self,'Could not save preferences',str(e))

    def windows_settings(self):
        if not QDesktopServices.openUrl(QUrl('ms-settings:mousetouchpad')):
            QMessageBox.information(self,'Windows settings','Open Settings → Bluetooth & devices → Mouse manually.')

    def shutdown(self):
        self.auto.setChecked(False); self.live.setChecked(False); self.dpi_stop.set()
        if self.dpi_worker is not None and self.dpi_worker.is_alive(): return False
        if self.worker is not None and self.worker.is_alive():
            return False
        self.closed = True; self.timer.stop()
        return True
