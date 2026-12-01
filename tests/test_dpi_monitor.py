import threading
import unittest
from core.dpi_monitor import decode, monitor, STAGES
from core.telemetry import STATUS_REQUEST

PATH=b'verified vendor path'
def packet(stage): return bytes.fromhex('B5 66 90 7B 9C E0 40')+bytes([stage])
OTHER=bytes.fromhex('B5 67 90 7B 9C E0 40 00')
STATUS=bytes.fromhex('B5 01 01 38 9C E0 40 00')

class Fake:
    def __init__(self,stop,reports,valid=True):
        self.stop=stop; self.reports=list(reports); self.t=0; self.writes=[]; self.closed=False; self.valid=valid
    def enumerate(self,*args): return [dict(vendor_id=0x32C2,product_id=0x0066,usage_page=0xFFB5,usage=1,path=PATH)] if self.valid else []
    def device(self): return self
    def open_path(self,path): assert path==PATH
    def read(self,*args):
        self.t+=.2
        if self.t<1.5: return packet(0)
        if self.reports: return self.reports.pop(0)
        self.stop.set(); return []
    def write(self,data): self.writes.append(bytes(data)); return 8
    def close(self): self.closed=True
    def clock(self): return self.t

class Tests(unittest.TestCase):
    def test_all_stages(self):
        for i in range(5): self.assertEqual(decode(packet(i)).stage,i)
    def test_unknown(self):
        for raw in [OTHER,STATUS,packet(5),packet(255),b'',packet(2)[:-1],b'\x00'+packet(2)[1:]]: self.assertIsNone(decode(raw))
    def test_metadata(self): self.assertEqual(decode(packet(2)).to_dict()['nominal_dpi_inferred'],1600)
    def test_passive_and_duplicate(self):
        stop=threading.Event(); req=threading.Event(); events=[]
        # First report is within the initial drain. Remaining events are live.
        h=Fake(stop,[packet(4),packet(3),packet(3),OTHER,STATUS,packet(4),packet(0),packet(1),packet(2)])
        monitor(PATH,stop,req,lambda k,v:events.append((k,v)),h,h.clock)
        self.assertEqual([v.stage for k,v in events if k=='dpi'],[3,4,0,1,2]); self.assertEqual(h.writes,[]); self.assertTrue(h.closed); self.assertEqual(events[0][0],'ready')
    def test_status_does_not_erase_dpi(self):
        stop=threading.Event(); req=threading.Event(); events=[]
        h=Fake(stop,[packet(0),packet(2),STATUS,OTHER,packet(2),packet(3)])
        def emit(k,v):
            events.append((k,v))
            if k=='ready': req.set()
        monitor(PATH,stop,req,emit,h,h.clock)
        self.assertEqual(h.writes,[STATUS_REQUEST]); self.assertEqual([v.stage for k,v in events if k=='dpi'],[2,3]); self.assertEqual([v.candidate_percent for k,v in events if k=='status'],[56]); self.assertTrue(h.closed)
    def test_wrong_receiver(self):
        stop=threading.Event(); h=Fake(stop,[],False)
        with self.assertRaises(RuntimeError): monitor(PATH,stop,threading.Event(),lambda *a:None,h,h.clock)
        self.assertFalse(h.writes)
    def test_stop_during_drain(self):
        stop=threading.Event(); stop.set(); h=Fake(stop,[]); events=[]
        monitor(PATH,stop,threading.Event(),lambda *a:events.append(a),h,h.clock)
        self.assertEqual(events,[]); self.assertTrue(h.closed); self.assertFalse(h.writes)

if __name__=='__main__': unittest.main()
