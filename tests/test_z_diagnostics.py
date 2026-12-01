import ctypes, json, queue, sys, tempfile, threading, time, types, unittest
from pathlib import Path
from unittest.mock import patch
from core.diagnostics import Metrics, ReconnectPolicy, DiagnosticLog, CrashMarker, latest_valid_backup
from core.input_policy import Mouse

class StatsTests(unittest.TestCase):
    def test_samples_bound_percentile(self):
        m=Metrics()
        for i in range(600): m.sample('input_ms',i/1000)
        s=m.snapshot()['samples']['input_ms']; self.assertEqual(s['n'],512); self.assertEqual(s['median'],343.5); self.assertEqual(s['p95'],574); self.assertEqual(len(s['recent']),60)
    def test_empty_metrics(self): self.assertIsNone(Metrics().snapshot()['samples']['queue_ms']['median'])
    def test_cpu(self):
        m=Metrics(); m.resources(1,1,10); m.resources(3,2,20); s=m.snapshot(); self.assertEqual(s['cpu_one_core_percent'],50); self.assertEqual(s['working_set_bytes'],20)
    def test_heartbeat_and_stop(self):
        now=[0]; m=Metrics(lambda:now[0]); m.begin(); now[0]=6; m.beat('playback'); self.assertEqual(m.stalled(),['capture']); m.stop('watchdog'); self.assertEqual(m.stalled(),[])
    def test_ready_and_stop_priority(self):
        m=Metrics(); m.begin(); m.ready(); m.stop('emergency'); m.stop('receiver_check_failed'); s=m.snapshot(); self.assertTrue(s['was_ready']); self.assertEqual(s['stop_reason'],'emergency')
    def test_new_session_resets_reason_not_counts(self):
        m=Metrics(); m.begin(); m.inc('queued'); m.stop('manual'); m.begin(); s=m.snapshot(); self.assertEqual(s['session'],2); self.assertEqual(s['counts']['queued'],1); self.assertIsNone(s['stop_reason']); self.assertFalse(s['was_ready'])
    def test_thread_safe_counts(self):
        m=Metrics(); ts=[threading.Thread(target=lambda:[m.inc('queued') for _ in range(1000)]) for _ in range(4)]
        for t in ts:t.start()
        for t in ts:t.join()
        self.assertEqual(m.snapshot()['counts']['queued'],4000)

class RecoveryTests(unittest.TestCase):
    def setUp(self): self.r=ReconnectPolicy(); self.r.arm()
    def test_reconnect_waits_for_cleanup_and_two_scans(self):
        r=self.r; self.assertFalse(r.observe(False,True,True,'receiver_missing',True)); self.assertFalse(r.observe(True,True,True,'receiver_missing',True)); self.assertFalse(r.observe(True,False,True,'receiver_missing',True)); self.assertTrue(r.observe(True,False,True,'receiver_missing',True)); self.assertFalse(r.observe(True,False,True,'receiver_missing',True))
    def test_no_restart_after_stop(self):
        for reason in ('manual','emergency','watchdog','worker_error','capture_error','start_error'):
            self.r.arm(); self.r.observe(False,False,True,'receiver_missing',True); self.assertFalse(self.r.observe(True,False,True,reason,True)); self.assertFalse(self.r.armed)
    def test_absence_required(self):
        for _ in range(5): self.assertFalse(self.r.observe(True,False,True,'receiver_check_failed',True))
    def test_ready_required(self):
        self.r.observe(False,False,False,'receiver_missing',True); self.assertFalse(self.r.missing)
    def test_opt_in(self):
        self.r.observe(False,False,True,'receiver_missing',False); self.assertFalse(self.r.armed)
    def test_scan_error_resets_streak(self):
        self.r.observe(False,False,True,'receiver_missing',True); self.r.observe(True,False,True,'receiver_missing',True); self.r.observe(None,False,True,'receiver_missing',True); self.assertFalse(self.r.observe(True,False,True,'receiver_missing',True)); self.assertTrue(self.r.observe(True,False,True,'receiver_missing',True))
    def test_crash_marker(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'session.json'; a=CrashMarker(p); self.assertFalse(a.previous_unclean); b=CrashMarker(p); self.assertTrue(b.previous_unclean); b.clean(); self.assertFalse(p.exists()); c=CrashMarker(p); self.assertFalse(c.previous_unclean); c.clean()
    def test_backup_skips_invalid_newest(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'profiles.json'; b=p.parent/'backups'; b.mkdir(); (b/'profiles_2.json').write_text('{invalid'); (b/'profiles_1.json').write_text('{"Default":{"X":"text ok"}}'); path,val=latest_valid_backup(p,['X'],lambda s:None); self.assertEqual(path.name,'profiles_1.json'); self.assertEqual(val['Default']['X'],'text ok'); self.assertFalse(p.exists())

class LogTests(unittest.TestCase):
    def test_privacy_and_export(self):
        with tempfile.TemporaryDirectory() as d:
            log=DiagnosticLog(Path(d)/'logs'); log.event('Macro: my private profile and text'); log.event('Macro error: C:\\Users\\private'); log.event('secret arbitrary message'); out=Path(d)/'out.json'; log.export(out,Metrics().snapshot()); log.close(); s=out.read_text(); self.assertNotIn('private',s); self.assertNotIn('secret',s); self.assertEqual([e['event'] for e in json.loads(s)['events']],['macro_completed','macro_error'])
    def test_rotation(self):
        with tempfile.TemporaryDirectory() as d:
            log=DiagnosticLog(d); log.handler.maxBytes=150
            for _ in range(30): log.event('Macro: name')
            log.close(); self.assertLessEqual(len(list(Path(d).glob('events.log*'))),4); self.assertTrue((Path(d)/'events.log.1').exists())
    def test_export_protects_logs(self):
        with tempfile.TemporaryDirectory() as d:
            log=DiagnosticLog(d)
            with self.assertRaises(ValueError): log.export(Path(d)/'events.log',{})
            log.close()

class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import core
        modules={f'core.{name}':getattr(core,name) for name in ('engine','advanced_engine','gesture_engine','smart_engine','radial_engine') if hasattr(core,name)}
        modules['pynput']=types.SimpleNamespace(keyboard=types.SimpleNamespace())
        with patch.dict(sys.modules,modules):
            from core.diagnostic_engine import DiagnosticEngine, MeasuredQueue, Watchdog
        cls.engine_type=DiagnosticEngine; cls.queue_type=MeasuredQueue; cls.watchdog_type=Watchdog
    def test_queue_compatible_and_cancel(self):
        m=Metrics(); q=self.queue_type(m); q.put_nowait('a'); q.put_nowait('b'); token,item=q.get_nowait(); self.assertEqual(item,'a'); q.cancel_all(); self.assertTrue(token.is_set()); q.task_done(); s=m.snapshot(); self.assertEqual(s['counts']['queued'],2); self.assertEqual(s['counts']['cancelled_before_playback'],1); self.assertEqual(s['samples']['queue_ms']['n'],1); self.assertEqual(q.unfinished_tasks,0)
    def test_queue_full(self):
        m=Metrics(); q=self.queue_type(m)
        for i in range(32):q.put_nowait(i)
        with self.assertRaises(queue.Full):q.put_nowait(33)
        self.assertEqual(m.snapshot()['counts']['queue_full'],1)
    def test_worker_success(self):
        e=self.engine_type(lambda _:None,None); e.metrics.begin(); e.jobs.put_nowait(('test',[('text','x')])); done=threading.Event(); k=types.SimpleNamespace(type=lambda _:done.set())
        fake=types.SimpleNamespace(keyboard=types.SimpleNamespace(Controller=lambda:k))
        with patch.dict(sys.modules,{'pynput':fake}),patch.object(ctypes,'windll',types.SimpleNamespace(user32=types.SimpleNamespace(GetAsyncKeyState=lambda _:0)),create=True):
            t=threading.Thread(target=e.worker); t.start(); self.assertTrue(done.wait(1)); e.jobs.join(); e.cancel.set(); t.join(1)
        s=e.metrics.snapshot(); self.assertEqual(s['counts']['job_completed'],1); self.assertEqual(s['counts']['playback_success'],1); self.assertEqual(s['samples']['macro_ms']['n'],1)
    def test_capture_processing_and_cleanup(self):
        e=self.engine_type(lambda _:None,None); e.configure({'Side X1':'text tap'}); e.metrics.begin(); e.enabled=True; e.verify_startup=False; ids={3:'keyboard',14:'mouse'}
        class Driver:
            def __init__(self): self.events=[Mouse(0x40),Mouse(0x80)]; self.closed=False
            def identity(self,s): return ids[s]
            def wait(self,ms):
                if self.events:return 14
                e.cancel.set(); return 0
            def receive(self,s):return self.events.pop(0)
            def send(self,s,m):pass
            def close(self):self.closed=True
        class Session:
            def __init__(self):self.cleared=[]
            def apply(self,s,m):return False
            def clear(self,s):self.cleared.append(s);return False
        d=Driver(); s=Session()
        base=next(c for c in type(e).__mro__ if c.__name__=='Engine')
        with patch.dict(base.capture.__globals__,{'verify_receiver':lambda:None}),patch.object(ctypes,'windll',types.SimpleNamespace(user32=types.SimpleNamespace(GetAsyncKeyState=lambda _:0)),create=True):e.capture(d,s,3,14,ids)
        self.assertTrue(d.closed); self.assertEqual(s.cleared,[14]); self.assertTrue(e.metrics.snapshot()['was_ready']); self.assertEqual(e.metrics.snapshot()['samples']['input_ms']['n'],2); self.assertTrue(e.jobs.empty())
    def test_stop_nonblocking(self):
        e=self.engine_type(lambda _:None,None); e.metrics.begin(); e.enabled=e.ready=True; e.jobs.put_nowait('a'); e.request_stop('watchdog'); self.assertFalse(e.enabled); self.assertTrue(e.cancel.is_set()); self.assertTrue(e.jobs.empty()); self.assertEqual(e.metrics.snapshot()['stop_reason'],'watchdog')
    def test_reconnect_guard_after_emergency(self):
        e=self.engine_type(lambda _:None,None); e.metrics.begin(); e.request_stop('receiver_missing'); e.request_stop('emergency')
        with self.assertRaisesRegex(RuntimeError,'disarmed'): e.restart_after_disconnect()
    def test_watchdog_stall(self):
        e=self.engine_type(lambda _:None,None); e.metrics.begin(); e.thread=types.SimpleNamespace(is_alive=lambda:True); w=self.watchdog_type(e,limit=.02)
        try:self.assertTrue(e.cancel.wait(1)); self.assertEqual(e.metrics.snapshot()['stop_reason'],'watchdog')
        finally:w.close()

if __name__=='__main__':unittest.main()
