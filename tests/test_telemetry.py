import json
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone
from core.telemetry import (vendor_path, query_status, parse_status, TelemetryState,
                            STATUS_REQUEST, load_settings, save_settings, validate_settings, DEFAULT_SETTINGS)

PATH = b'verified vendor path'

def device(path=PATH, **kw):
    return dict({'vendor_id':0x32C2,'product_id':0x0066,'usage_page':0xFFB5,'usage':1,'path':path},**kw)

RAW = bytes.fromhex('B5 01 01 38 9C E0 40 00')

class FakeHID:
    def __init__(self, reports=(), devices=None, written=8, open_error=False):
        self.reports=list(reports); self.devices=devices if devices is not None else [device()]; self.written=written
        self.open_error=open_error; self.opened=None; self.writes=[]; self.closed=False; self.reads=[]
    def enumerate(self,vid,pid):
        assert (vid,pid)==(0x32C2,0x0066); return self.devices
    def device(self): return self
    def open_path(self,path):
        if self.open_error: raise OSError('open failed')
        self.opened=path
    def write(self,data): self.writes.append(bytes(data)); return self.written
    def read(self,n,timeout): self.reads.append((n,timeout)); return list(self.reports.pop(0)) if self.reports else []
    def close(self): self.closed=True

class TelemetryTests(unittest.TestCase):
    def test_unique_vendor(self): self.assertEqual(vendor_path([device(),device(usage_page=1,usage=2)]),PATH)
    def test_wrong_vid(self): self.assertIsNone(vendor_path([device(vendor_id=0x1234)]))
    def test_wrong_pid(self): self.assertIsNone(vendor_path([device(product_id=0x1234)]))
    def test_wrong_usage(self): self.assertIsNone(vendor_path([device(usage=2)]))
    def test_wrong_path_type(self): self.assertIsNone(vendor_path([device('not bytes')]))
    def test_ambiguous(self): self.assertIsNone(vendor_path([device(),device(b'another')]))
    def test_parse(self):
        s=parse_status(RAW); self.assertEqual(s.candidate_percent,56); self.assertEqual(s.raw_hex,'B5 01 01 38 9C E0 40 00'); self.assertEqual(s.to_dict()['candidate_percent_unverified'],56)
    def test_invalid_candidate(self): self.assertIsNone(parse_status(bytes.fromhex('B5 01 01 FF 00 00 00 00')).candidate_percent)
    def test_zero_valid_candidate(self): self.assertEqual(parse_status(bytes.fromhex('B5 01 01 00 00 00 00 00')).candidate_percent,0)
    def test_wrong_report(self):
        for r in [b'',b'\xb5\x01',bytes.fromhex('B5 67 90 7B 9C E0 40 00'),bytes.fromhex('B4 01 01 38 9C E0 40 00')]:
            with self.subTest(r=r), self.assertRaises(ValueError): parse_status(r)
    def test_query_only_known_packet(self):
        h=FakeHID([bytes.fromhex('B5 67 90 7B 9C E0 40 00'),RAW]); s=query_status(PATH,h)
        self.assertEqual(s.raw,RAW); self.assertEqual(h.opened,PATH); self.assertEqual(h.writes,[STATUS_REQUEST]); self.assertTrue(h.closed); self.assertEqual(len(h.reads),2)
    def test_mismatch_no_write(self):
        h=FakeHID(devices=[device(b'new')]);
        with self.assertRaises(RuntimeError): query_status(PATH,h)
        self.assertFalse(h.writes); self.assertIsNone(h.opened)
    def test_ambiguous_no_write(self):
        h=FakeHID(devices=[device(),device(b'other')]);
        with self.assertRaises(RuntimeError): query_status(PATH,h)
        self.assertFalse(h.writes)
    def test_partial_write_closes(self):
        h=FakeHID(written=7)
        with self.assertRaises(OSError): query_status(PATH,h)
        self.assertTrue(h.closed); self.assertFalse(h.reads)
    def test_open_error_closes(self):
        h=FakeHID(open_error=True)
        with self.assertRaises(OSError): query_status(PATH,h)
        self.assertTrue(h.closed); self.assertFalse(h.writes)
    def test_timeout_closes(self):
        h=FakeHID(); ticks=iter([0,0,3])
        with self.assertRaises(TimeoutError): query_status(PATH,h,clock=lambda:next(ticks))
        self.assertTrue(h.closed); self.assertEqual(h.writes,[STATUS_REQUEST])
    def test_reconnect_discards_old_sample(self):
        s=TelemetryState(); s.observe([device()]); g=s.generation; s.complete(g,parse_status(RAW)); self.assertIsNotNone(s.latest)
        s.observe([]); s.observe([device()]); self.assertFalse(s.complete(g,parse_status(RAW))); self.assertIsNone(s.latest)
    def test_same_scan_keeps_sample(self):
        s=TelemetryState(); s.observe([device()]); g=s.generation; s.complete(g,parse_status(RAW)); self.assertFalse(s.observe([device()])); self.assertEqual(g,s.generation); self.assertEqual(len(s.history),1)
    def test_failure_preserves_historical_sample(self):
        s=TelemetryState(); s.observe([device()]); s.complete(s.generation,parse_status(RAW)); s.complete(s.generation,error='timeout'); self.assertEqual(s.error,'timeout'); self.assertIsNotNone(s.latest)
    def test_repeated_values_and_change(self):
        s=TelemetryState(); s.observe([device()]);
        for _ in range(4): s.complete(s.generation,parse_status(RAW))
        self.assertEqual(s.repeats,4); s.complete(s.generation,parse_status(bytes.fromhex('B5 01 01 37 00 00 00 00'))); self.assertEqual(s.repeats,1)
    def test_history_bounded(self):
        s=TelemetryState(); s.observe([device()]);
        for _ in range(80): s.complete(s.generation,parse_status(RAW))
        self.assertEqual(len(s.history),60)
    def test_settings_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'prefs.json'; self.assertEqual(load_settings(p),DEFAULT_SETTINGS)
            data={'interval_seconds':15,'dpi_note':1600,'mode_note':'Win+D'}; save_settings(p,data); self.assertEqual(load_settings(p),data); self.assertFalse(p.with_suffix('.tmp').exists())
    def test_invalid_settings(self):
        for item in [None,{'interval_seconds':1},{'interval_seconds':True},{'dpi_note':3201},{'dpi_note':True},{'mode_note':'other'}]:
            with self.subTest(item=item), self.assertRaises(ValueError): validate_settings(item)
    def test_bad_json_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'prefs.json'; p.write_text('broken');
            with self.assertRaises(ValueError): load_settings(p)
            self.assertEqual(p.read_text(),'broken')

if __name__=='__main__': unittest.main()
