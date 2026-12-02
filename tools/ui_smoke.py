"""Optional local Qt smoke test. Uses temporary profiles and mocks receiver scan.
Run: python -m tools.ui_smoke from the project directory. No device I/O.
"""
import tempfile
from pathlib import Path
from unittest.mock import patch
from PySide6.QtWidgets import QApplication, QBoxLayout
from PySide6.QtCore import QEventLoop, QTimer, Qt
import main
import app_settings as settings

class NoForeground:
    def snapshot(self): return None

def settle(ms=200):
    loop=QEventLoop(); QTimer.singleShot(ms,loop.quit); loop.exec()

app=QApplication([]); main.configure_app(app)
with tempfile.TemporaryDirectory() as tmp, patch.object(main,'STORE',Path(tmp)/'profiles.json'), patch.object(main,'Foreground',NoForeground), patch.object(main,'scan',return_value=[]), patch.object(settings,'read_startup',return_value=None), patch.object(settings,'write_startup') as registry:
    w=main.Window(); w.show(); settle()
    assert w.stack.count()==10
    from ui.driver_setup import DriverSetup
    setup_dialog=DriverSetup(w,Path(tmp)); assert setup_dialog.check.isEnabled()
    assert "not yet configured" in setup_dialog.dll_status.text().lower()
    assert setup_dialog.auto.isEnabled() and not setup_dialog.install.isEnabled(); setup_dialog.close()
    assert isinstance(w.status, main.EngineStatus)
    assert w.status.text() == 'PAUSED' and w.status.property('state') == 'off'
    assert w.status.height() == w.start_btn.sizeHint().height()
    assert w.status.accessibleName() == 'Engine status: paused'
    assert not w.allow_launch.isChecked()
    assert w.studio.record_mode.count()==2
    assert w.studio.action_kind.findData('mousedown')>=0
    assert w.gestures.mode.findText('Hold to repeat')>=0
    from ui.macro_studio import ActionDialog
    for kind,value in [('repeat','3'),('click','left'),('keydown','ctrl'),('scroll','0 -1')]:
        d=ActionDialog(w,kind,value); d.check(); assert d.result_line==kind+' '+value
    w.studio.set_lines(['repeat 2','keydown ctrl','keyup ctrl','click left']); assert w.studio.script().startswith('repeat 2')
    w.studio.set_lines([])
    assert not w.engine.enabled and not w.consent.isChecked() and not w.verify_startup.isChecked()
    assert not w.studio.recording and not w.hardware.live.isChecked() and not w.hardware.auto.isChecked()
    for index in range(10):
        w.navigate(index); settle(); assert w.stack.currentIndex()==index and w.navbuttons[index].isChecked()
    assert not w.radial.enabled.isChecked() and not w.radial_overlay.isVisible()
    w.navigate(8); w.radial.slot_label.setText("Test"); w.radial.script.setPlainText("text hello"); w.radial.save_slot(); assert w.radial.store.profiles[w.radial.profile.currentText()]["slots"]["N"]["label"]=="Test"
    w.navigate(0); w.resize(900,700); settle(); assert w.mapping_row.direction()==QBoxLayout.Direction.TopToBottom
    w.resize(1360,870); settle(); assert w.mapping_row.direction()==QBoxLayout.Direction.LeftToRight
    w.navigate(2); assert w.hardware.tabs.count()==3
    for index in range(3): w.hardware.tabs.setCurrentIndex(index); settle()
    w.navigate(0); w.logged.emit('Macro library saved.'); settle(); assert w.toast.isVisible()
    w.toast.hide(); w.logged.emit('Telemetry: synthetic error'); settle(); assert not w.toast.isVisible()
    if w.titlebar:
        w.titlebar.toggle_max(); settle(); assert w.isMaximized()
        w.titlebar.toggle_max(); settle(); assert not w.isMaximized()
    w.navigate(7); w.settings_page.checks['auto_backup'].setChecked(False); w.settings_page.commit(); settle()
    assert settings.load(w.settings_path)['auto_backup'] is False and not registry.called
    w.settings_page.checks['auto_backup'].setChecked(True); w.settings_page.commit(); settle()
    assert settings.load(w.settings_path)['auto_backup'] is True
    w.navigate(0); assert w.save(); w.editor.setPlainText('text smoke test'); assert w.save()
    assert len(list((w.settings_path.parent/'backups').glob('profiles_*.json')))==1
    w.close(); settle(); assert not w.isVisible()
print('UI smoke checks passed. No interception engine or HID queries were started.')
