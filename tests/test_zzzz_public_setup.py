import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
from core import driver_setup as setup

spec=importlib.util.spec_from_file_location('flow_inventory',Path(__file__).resolve().parents[1]/'packaging'/'dependency_inventory.py')
inv=importlib.util.module_from_spec(spec); spec.loader.exec_module(inv)

class PublicSetupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.data=self.root/'data with spaces'; self.source=self.root/'interception.dll'
        self.payload=b'A'*setup.DLL_SIZE; self.source.write_bytes(self.payload)
        p=patch.object(setup,'EXPECTED_SHA256',hashlib.sha256(self.payload).hexdigest()); p.start(); self.addCleanup(p.stop)

    def test_missing_library_fails_closed(self):
        self.assertFalse(setup.dll_ready(self.data))
        with self.assertRaises(RuntimeError): setup.require_dll(self.data)
    def test_import_copies_exact_bytes_to_external_path(self):
        dest=setup.import_dll(self.source,self.data)
        self.assertEqual(dest,setup.external_dll(self.data)); self.assertEqual(dest.read_bytes(),self.payload)
        self.assertTrue(setup.dll_ready(self.data)); self.assertTrue(self.source.exists())
    def test_invalid_input_preserves_existing_library(self):
        dest=setup.import_dll(self.source,self.data); self.source.write_bytes(b'wrong')
        with self.assertRaises(ValueError): setup.import_dll(self.source,self.data)
        self.assertEqual(dest.read_bytes(),self.payload)
    def test_wrong_digest_same_length(self):
        self.source.write_bytes(b'B'*setup.DLL_SIZE)
        with self.assertRaises(ValueError): setup.import_dll(self.source,self.data)
    def test_oversized_library(self):
        self.source.write_bytes(self.payload+b'1')
        with self.assertRaises(ValueError): setup.import_dll(self.source,self.data)
    def test_edited_library_invalidates_marker(self):
        p=setup.import_dll(self.source,self.data); setup.mark_verified(self.data)
        self.assertTrue(setup.setup_verified(self.data)); p.write_bytes(b'edited')
        self.assertFalse(setup.setup_verified(self.data))
    def test_marker_requires_successful_import(self):
        with self.assertRaises(RuntimeError): setup.mark_verified(self.data)
        setup.import_dll(self.source,self.data); self.assertFalse(setup.setup_verified(self.data))
    def test_corrupt_marker_rejected(self):
        setup.import_dll(self.source,self.data); (self.data/'driver_setup.json').write_text('bad')
        self.assertFalse(setup.setup_verified(self.data))
    def test_import_same_file(self):
        dest=setup.import_dll(self.source,self.data); self.assertEqual(setup.import_dll(dest,self.data),dest)
    def test_atomic_import_failure_does_not_erase_old_file(self):
        dest=setup.import_dll(self.source,self.data)
        with patch.object(setup.os,'replace',side_effect=OSError('locked')):
            with self.assertRaises(OSError): setup.import_dll(self.source,self.data)
        self.assertEqual(dest.read_bytes(),self.payload); self.assertEqual(list(dest.parent.iterdir()),[dest])
    def test_inventory_hashes_payload(self):
        out=self.root/'dist'; out.mkdir(); (out/'app.exe').write_bytes(b'app')
        self.assertEqual(inv.inventory_files(out),[{'path':'app.exe','bytes':3,'sha256':hashlib.sha256(b'app').hexdigest()}])
    def test_inventory_blocks_driver(self):
        out=self.root/'dist'; out.mkdir(); (out/'Interception.DLL').write_bytes(b'dll')
        with self.assertRaises(ValueError): inv.inventory_files(out)
    def test_inventory_blocks_driver_installer(self):
        out=self.root/'dist'; out.mkdir(); (out/'install-interception.exe').write_bytes(b'driver')
        with self.assertRaises(ValueError): inv.inventory_files(out)
    def test_version_consistency(self):
        from release_info import VERSION
        root=Path(__file__).resolve().parents[1]
        self.assertEqual(VERSION,'1.0.2')
        self.assertIn('FLOW_Studio_1.0.2_Setup_x64',(root/'packaging/FlowStudio.iss').read_text())
        self.assertNotIn('$DriverDll',(root/'Build-Windows.ps1').read_text())
    def test_read_only_probe_success(self):
        with patch.object(setup,'os',Mock()) as fake_os, patch('core.driver_install.pending_state',return_value='none'):
            # Mock's name parameter is not an attribute.
            fake_os.name='nt'
            with patch.object(setup.platform,'machine',return_value='AMD64'), patch.object(setup.struct,'calcsize',return_value=8), patch.object(setup,'dll_ready',return_value=True), patch('core.interception.verify_receiver') as verify, patch('core.interception.Driver') as driver:
                self.assertEqual(setup.probe_receiver(),0)
                verify.assert_called_once(); driver.return_value.targets.assert_called_once(); driver.return_value.close.assert_called_once()
                driver.return_value.filter.assert_not_called(); driver.return_value.send.assert_not_called()
    def test_probe_rejects_ambiguous_receiver(self):
        fake=Mock(); fake.name='nt'
        with patch('core.driver_install.pending_state',return_value='none'), patch.object(setup,'os',fake), patch.object(setup.platform,'machine',return_value='AMD64'), patch.object(setup.struct,'calcsize',return_value=8), patch.object(setup,'dll_ready',return_value=True), patch('core.interception.verify_receiver',side_effect=RuntimeError), patch('core.interception.Driver') as driver:
            self.assertEqual(setup.probe_receiver(),3); driver.assert_not_called()
