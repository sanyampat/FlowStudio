import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
import zipfile

from core import driver_install as install, driver_setup as setup


def digest(value): return hashlib.sha256(value).hexdigest()

class AutoDriverTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.data=Path(self.tmp.name)/'data'
        self.dll=b'D'*setup.DLL_SIZE; self.exe=b'E'*install.INSTALLER_SIZE
        f=io.BytesIO()
        with zipfile.ZipFile(f,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr(install.DLL_MEMBER,self.dll); z.writestr(install.INSTALLER_MEMBER,self.exe)
            z.writestr('../../ignored.txt',b'not extracted')
        self.archive=f.getvalue()
        for obj, field, value in ((setup,'EXPECTED_SHA256',digest(self.dll)),(install,'INSTALLER_SHA256',digest(self.exe)),(install,'ARCHIVE_SHA256',digest(self.archive)),(install,'ARCHIVE_SIZE',len(self.archive)),(install,'supported_host',lambda:True)):
            p=patch.object(obj,field,value); p.start(); self.addCleanup(p.stop)
        self.boot='638000000000000000'
    def marker(self, value=None):
        self.data.mkdir(parents=True,exist_ok=True)
        install.pending_path(self.data).write_text(json.dumps({'boot':value or self.boot}))
    def test_archive_exact_members(self):
        self.assertEqual(install.checked_archive(self.archive),(self.dll,self.exe))
    def test_archive_modified_byte(self):
        with self.assertRaises(ValueError): install.checked_archive(self.archive[:-1]+b'X')
    def test_archive_excess_byte(self):
        with self.assertRaises(ValueError): install.checked_archive(self.archive+b'X')
    def test_installer_digest_mismatch(self):
        with self.assertRaises(ValueError): install.verify_installer(b'Z'*install.INSTALLER_SIZE)
    def test_untrusted_redirects(self):
        for url in ('http://github.com/a','https://github.com.evil.test/a','https://user@github.com/a','https://github.com:81/a','https://evil.test/a'):
            self.assertFalse(install.allowed_url(url),url)
        self.assertTrue(install.allowed_url(install.DOWNLOAD_URL))
        self.assertTrue(install.allowed_url('https://release-assets.githubusercontent.com/a'))
        with self.assertRaises(ValueError): install.ReleaseRedirect().redirect_request(None,None,302,'',{},'https://evil.test/a')
    def test_download_uses_pinned_url(self):
        response=Mock(); response.geturl.return_value='https://release-assets.githubusercontent.com/a'; response.read1.side_effect=[self.archive,b'']
        response.__enter__=Mock(return_value=response); response.__exit__=Mock(return_value=False)
        with patch.object(install.urllib.request,'build_opener') as factory:
            opener=factory.return_value; opener.open.return_value=response
            self.assertEqual(install.download_release(),(self.dll,self.exe))
            self.assertEqual(opener.open.call_args.args[0].full_url,install.DOWNLOAD_URL)
    def test_download_rejects_final_url(self):
        response=Mock(); response.geturl.return_value='https://evil.test/a'; response.__enter__=Mock(return_value=response); response.__exit__=Mock(return_value=False)
        with patch.object(install.urllib.request,'build_opener') as factory:
            factory.return_value.open.return_value=response
            with self.assertRaises(ValueError): install.download_release()
            response.read1.assert_not_called()
    def test_download_import_only_dll(self):
        with patch.object(install,'download_release',return_value=(self.dll,self.exe)), patch.object(install,'run_elevated') as run:
            path=install.download_dll(self.data); self.assertEqual(path.read_bytes(),self.dll); run.assert_not_called()
            self.assertEqual([p.name for p in self.data.rglob('*') if p.is_file()],['interception.dll'])
    def test_existing_dll_skips_network(self):
        setup.import_verified_bytes(self.dll,self.data)
        with patch.object(install,'download_release') as dl:
            self.assertEqual(install.download_dll(self.data),setup.external_dll(self.data)); dl.assert_not_called()
    def test_existing_partial_unknown_never_installed(self):
        for state in ('registered','partial','unknown'):
            with patch.object(install,'service_state',return_value=state), patch.object(install,'download_release') as dl, patch.object(install,'run_elevated') as run:
                with self.assertRaises(RuntimeError): install.install_missing_driver(self.data)
                dl.assert_not_called(); run.assert_not_called()
    def test_state_changes_during_download(self):
        with patch.object(install,'service_state',side_effect=['missing','registered']), patch.object(install,'download_release',return_value=(self.dll,self.exe)), patch.object(install,'run_elevated') as run:
            with self.assertRaises(RuntimeError): install.install_missing_driver(self.data)
            run.assert_not_called(); self.assertFalse(install.has_pending(self.data))
    def test_unknown_boot_never_elevates(self):
        with patch.object(install,'service_state',return_value='missing'), patch.object(install,'download_release',return_value=(self.dll,self.exe)), patch.object(install,'boot_identity',return_value=None), patch.object(install,'run_elevated') as run:
            with self.assertRaises(RuntimeError): install.install_missing_driver(self.data)
            run.assert_not_called()
    def run_install(self, effect):
        with patch.object(install,'service_state',return_value='missing'), patch.object(install,'download_release',return_value=(self.dll,self.exe)), patch.object(install,'boot_identity',return_value=self.boot), patch.object(install,'run_elevated',side_effect=effect):
            return install.install_missing_driver(self.data)
    def test_success_requires_restart_and_no_installer_left(self):
        staged=[]
        def elevate(path):
            staged.append(path); self.assertEqual(path.read_bytes(),self.exe); self.assertTrue(install.has_pending(self.data)); self.assertFalse(setup.setup_verified(self.data)); return 0
        self.assertEqual(self.run_install(elevate),0); self.assertFalse(staged[0].exists()); self.assertTrue(setup.dll_ready(self.data)); self.assertTrue(install.has_pending(self.data))
    def test_uac_decline_clears_pending(self):
        with self.assertRaises(install.ElevationCancelled): self.run_install(install.ElevationCancelled())
        self.assertFalse(install.has_pending(self.data)); self.assertFalse(setup.setup_verified(self.data))
    def test_elevation_failure_retains_pending(self):
        with self.assertRaises(OSError): self.run_install(OSError('failure'))
        self.assertTrue(install.has_pending(self.data)); self.assertFalse(setup.setup_verified(self.data))
    def test_nonzero_exit_retains_pending(self):
        self.assertEqual(self.run_install(lambda _:1),1); self.assertTrue(install.has_pending(self.data))
    def test_pending_blocks_second_install(self):
        self.marker()
        with patch.object(install,'download_release') as dl:
            with self.assertRaises(RuntimeError): install.install_missing_driver(self.data)
            dl.assert_not_called()
    def test_pending_same_boot_blocks_setup(self):
        setup.import_verified_bytes(self.dll,self.data); setup.mark_verified(self.data); self.marker()
        with patch.object(install,'boot_identity',return_value=self.boot):
            self.assertEqual(install.pending_state(self.data),'waiting'); self.assertFalse(setup.setup_verified(self.data))
            with self.assertRaises(RuntimeError): setup.mark_verified(self.data)
    def test_new_boot_requires_probe_confirmation(self):
        setup.import_verified_bytes(self.dll,self.data); self.marker()
        with patch.object(install,'boot_identity',return_value='638000000000000001'):
            self.assertEqual(install.pending_state(self.data),'restarted'); self.assertFalse(setup.setup_verified(self.data)); setup.mark_verified(self.data)
        self.assertFalse(install.has_pending(self.data)); self.assertTrue(setup.setup_verified(self.data))
    def test_corrupt_marker_fails_closed(self):
        setup.import_verified_bytes(self.dll,self.data); setup.mark_verified(self.data); self.marker(); install.pending_path(self.data).write_text('bad')
        self.assertEqual(install.pending_state(self.data),'unknown'); self.assertFalse(setup.setup_verified(self.data))
    def test_probe_restart_gate_before_driver(self):
        fake=Mock(); fake.name='nt'
        with patch.object(setup,'os',fake), patch.object(setup.platform,'machine',return_value='AMD64'), patch.object(setup.struct,'calcsize',return_value=8), patch.object(install,'pending_state',return_value='waiting'), patch('core.interception.Driver') as driver:
            self.assertEqual(setup.probe_receiver(),6); driver.assert_not_called()
    def test_probe_unknown_gate_before_driver(self):
        fake=Mock(); fake.name='nt'
        with patch.object(setup,'os',fake), patch.object(setup.platform,'machine',return_value='AMD64'), patch.object(setup.struct,'calcsize',return_value=8), patch.object(install,'pending_state',return_value='unknown'), patch('core.interception.Driver') as driver:
            self.assertEqual(setup.probe_receiver(),7); driver.assert_not_called()
    def test_marker_write_failure_never_elevates(self):
        with patch.object(install,'service_state',return_value='missing'), patch.object(install,'download_release',return_value=(self.dll,self.exe)), patch.object(install,'boot_identity',return_value=self.boot), patch.object(install,'run_elevated') as run, patch('app_settings.atomic_json',side_effect=OSError('write failed')):
            with self.assertRaises(OSError): install.install_missing_driver(self.data)
            run.assert_not_called()
