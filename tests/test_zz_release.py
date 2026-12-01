import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from release_info import VERSION, first_frozen_launch, installer_guard, MUTEX_NAME
from app_settings import startup_command
from core.advanced_macro import script_python, launch_local
import importlib.util

# packaging is also a third-party Python package; load the local checker by path.
spec = importlib.util.spec_from_file_location('flow_check_pe',Path(__file__).resolve().parents[1]/'packaging'/'check_pe.py')
check_pe = importlib.util.module_from_spec(spec); spec.loader.exec_module(check_pe)

class ReleaseTests(unittest.TestCase):
    def test_first_launch_guard_and_next_launch(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root); self.assertTrue(first_frozen_launch(p, True))
            self.assertFalse(first_frozen_launch(p, True))
            self.assertEqual((p/'installed_release.json').read_text().strip(), '{\n  "version": "'+VERSION+'"\n}')
    def test_old_marker(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root); (p/'installed_release.json').write_text('{"version":"0.9.7"}')
            self.assertTrue(first_frozen_launch(p, True))
    def test_corrupt_marker(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root); (p/'installed_release.json').write_text('corrupt')
            self.assertTrue(first_frozen_launch(p, True))
    def test_source_does_not_modify_marker(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root); self.assertFalse(first_frozen_launch(p,False)); self.assertFalse(list(p.iterdir()))
    def test_marker_write_failure_fails_closed(self):
        with tempfile.TemporaryDirectory() as root, patch('app_settings.atomic_json', side_effect=PermissionError):
            self.assertTrue(first_frozen_launch(root,True))
    def test_frozen_script_requires_external_interpreter(self):
        with patch.object(sys,'frozen',True,create=True), patch.dict(os.environ,{'FLOW_PYTHON_EXE':''}):
            with self.assertRaises(RuntimeError): script_python()
    def test_frozen_script_rejects_relative_and_unc(self):
        with patch.object(sys,'frozen',True,create=True), patch('core.advanced_macro.os.path.isfile',return_value=True):
            for path in ('python.exe',r'\python.exe',r'\\server\share\python.exe',r'C:\FlowStudio.exe'):
                with patch.dict(os.environ,{'FLOW_PYTHON_EXE':path}):
                    with self.assertRaises(RuntimeError): script_python()
    def test_frozen_script_accepts_absolute_python(self):
        with patch.object(sys,'frozen',True,create=True), patch.dict(os.environ,{'FLOW_PYTHON_EXE':r'C:\Python 312\python.exe'}), patch('core.advanced_macro.os.path.isfile',return_value=True):
            self.assertEqual(script_python(),r'C:\Python 312\python.exe')
    def test_frozen_startup_does_not_reference_main(self):
        value=startup_command(executable=Path('FLOW Studio')/'FlowStudio.exe',frozen=True)
        self.assertIn('FlowStudio.exe',value); self.assertIn('--autostart',value); self.assertNotIn('main.py',value)
    def test_installer_mutex_name_matches(self):
        p=Path(__file__).resolve().parents[1]/'packaging'/'FlowStudio.iss'
        self.assertIn('AppMutex='+MUTEX_NAME,p.read_text())
    def test_pe_architecture(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/'fake.exe'; data=bytearray(80); data[:2]=b'MZ'; struct.pack_into('<I',data,0x3c,64); data[64:68]=b'PE\0\0'; struct.pack_into('<H',data,68,0x8664); p.write_bytes(data); check_pe.check(p)
            struct.pack_into('<H',data,68,0x14c); p.write_bytes(data)
            with self.assertRaises(ValueError): check_pe.check(p)
    def test_pe_rejects_non_binary(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/'fake.exe'; p.write_text('not a binary')
            with self.assertRaises(ValueError): check_pe.check(p)
