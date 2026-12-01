"""Diagnostics workspace; bounded samples, no background device queries."""
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter,QColor,QPen
from PySide6.QtWidgets import QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,QFrame,QPushButton,QFileDialog,QMessageBox

class Sparkline(QWidget):
    def __init__(self): super().__init__(); self.values=[]; self.setMinimumHeight(105)
    def set_values(self,values): self.values=values; self.update()
    def paintEvent(self,event):
        p=QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(),QColor('#11171d')); w=max(1,self.width()-24); h=max(1,self.height()-30)
        p.setPen(QColor('#34404a'))
        for i in range(4): p.drawLine(12,10+int(h*i/3),12+w,10+int(h*i/3))
        if not self.values:
            p.setPen(QColor('#a3adb7')); p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,'No processed reports yet'); p.end(); return
        cap=max(1,max(self.values)); p.setPen(QPen(QColor('#b6f36b'),2)); points=[(12+int(i*w/max(1,len(self.values)-1)),10+int(h*(1-v/cap))) for i,v in enumerate(self.values)]
        for a,b in zip(points,points[1:]): p.drawLine(*a,*b)
        if len(points)==1: p.drawPoint(*points[0])
        p.setPen(QColor('#a3adb7')); p.drawText(12,self.height()-4,f'Last {len(points)} reports · scale 0–{cap:.2f} ms'); p.end()

def label(text,style='muted'):
    w=QLabel(text); w.setObjectName(style); w.setTextFormat(Qt.TextFormat.PlainText); w.setWordWrap(True); return w

class Diagnostics(QWidget):
    def __init__(self,window):
        super().__init__(); self.window=window; root=QVBoxLayout(self); root.setContentsMargins(0,0,0,0); root.setSpacing(10)
        root.addWidget(label('10  /  SYSTEM HEALTH','eyebrow')); root.addWidget(label('Performance & diagnostics','pageTitle'))
        root.addWidget(label('Session metrics, worker health and privacy-filtered local event logs.'))
        g=QGridLayout(); self.values={}
        for i,(k,title) in enumerate([('cpu','CPU · one logical core'),('ram','Process working set'),('input','Receiver processing · median / p95'),('queue','Macro queue wait · median / p95'),('uptime','Engine uptime'),('macro','Macro job time · median / p95')]):
            f=QFrame(); f.setObjectName('card'); l=QVBoxLayout(f); l.addWidget(label(title)); self.values[k]=label('—','cardTitle'); l.addWidget(self.values[k]); g.addWidget(f,i//2,i%2)
        root.addLayout(g)
        f=QFrame(); f.setObjectName('card'); l=QVBoxLayout(f); l.addWidget(label('Recent receiver-processing samples','cardTitle')); self.chart=Sparkline(); l.addWidget(self.chart); l.addWidget(label('Time from validated received report to routing and forwarding. Excludes hardware transport, deliberate gesture delays and screen response.')); root.addWidget(f)
        f=QFrame(); f.setObjectName('card'); l=QVBoxLayout(f); l.addWidget(label('Macro statistics · since application launch','cardTitle')); self.stats=label('—'); l.addWidget(self.stats); self.health=label('—'); l.addWidget(self.health); self.recovery=label('—'); l.addWidget(self.recovery); root.addWidget(f)
        r=QHBoxLayout(); b=QPushButton('Export diagnostics'); b.clicked.connect(self.export); r.addWidget(b); b=QPushButton('Restore latest valid profile backup'); b.clicked.connect(window.restore_backup); r.addWidget(b); root.addLayout(r)
        root.addWidget(label('Export includes only aggregate timing, counts and fixed event categories. No macro contents, input keys, executable paths or profile names.')); root.addStretch(1)
    def update_metrics(self,s):
        def fmt(k):
            v=s['samples'][k]; return '—' if not v['n'] else f"{v['median']:.3f} / {v['p95']:.3f} ms  ·  n={v['n']}"
        cpu=s['cpu_one_core_percent']; ram=s['working_set_bytes']; c=s['counts']
        for k,v in {'cpu':'—' if cpu is None else f'{cpu:.1f}%','ram':'—' if ram is None else f'{ram/1048576:.1f} MiB','input':fmt('input_ms'),'queue':fmt('queue_ms'),'macro':fmt('macro_ms'),'uptime':f"{s['engine_uptime_s']:.1f} s"}.items(): self.values[k].setText(v)
        self.chart.set_values(s['samples']['input_ms']['recent'])
        self.stats.setText('Queued: {queued}   |   Completed jobs: {job_completed}   |   Failed: {job_failed}\nCancelled in playback: {job_cancelled}   |   Skipped: {job_skipped}   |   Cancelled before playback: {cancelled_before_playback}\nHold jobs ended: {job_hold_ended}   |   Successful sequence runs: {playback_success}   |   Queue full: {queue_full}'.format_map(__import__('collections').defaultdict(int,c)))
        w=self.window; e=w.engine
        ages=s['worker_age_s']; status=[]
        for name,thread in [('capture',e.thread),('playback',e.player)]:
            alive=bool(thread and thread.is_alive()); status.append(f'{name}: '+(f"alive · heartbeat {ages.get(name,0):.2f}s ago" if alive else 'stopped'))
        self.health.setText('Worker health: '+' / '.join(status)+'\nLast stop: '+str(s['stop_reason'] or '—')+' · watchdog stops: '+str(c.get('watchdog_stops',0)))
        self.recovery.setText(('Previous exit was unclean. Automatic startup blocked. ' if w.crash_marker.previous_unclean else '')+('Reconnect pending; waiting for stable receiver and stopped workers.' if w.reconnect.missing else 'Reconnect: '+('armed' if w.reconnect.armed else 'not armed'))+(' · Log unavailable' if w.diagnostic_log.error else ''))
    def export(self):
        path,_=QFileDialog.getSaveFileName(self,'Export diagnostics',str(Path.home()/'flow_diagnostics.json'),'JSON (*.json)')
        if not path: return
        try:
            if Path(path).resolve()==self.window.settings_path.parent.resolve() or self.window.settings_path.parent.resolve() in Path(path).resolve().parents: raise ValueError('Choose a location outside FLOW Studio configuration.')
            self.window.diagnostic_log.export(path,self.window.engine.metrics.snapshot()); self.window.toast.notify('Diagnostics exported','success')
        except Exception as e: QMessageBox.warning(self,'Export failed',str(e))
