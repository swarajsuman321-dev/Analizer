"""Managed deployments never fetch executable updates or run data-directory code."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from app_extensions import PluginManager
from app_updates import (
    MANIFEST_URL, RELEASES, check_latest, download_update, import_offline_update,
    launch_installer, request, _windows_system_request,
)
from app_update_launcher import stage_folder, launch_transaction, _wait_for_helper_ready
from test_dual_distribution_updates import workspace, package


class ManagedUpdateTests(unittest.TestCase):
    def test_every_update_boundary_rejects_before_network_read_write_or_process(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);destination=root/'must-not-exist';missing=root/'missing'
            actions=(
                lambda:request(MANIFEST_URL),
                lambda:_windows_system_request(MANIFEST_URL),
                check_latest,
                lambda:download_update({},destination),
                lambda:import_offline_update(missing,destination),
                lambda:launch_installer(missing,missing,destination,'invalid'),
                lambda:stage_folder(missing,destination,'invalid'),
                lambda:launch_transaction(missing,missing,destination,{}),
            )
            with patch('app_storage.managed_mode',return_value=True), \
                 patch('urllib.request.urlopen') as network, \
                 patch('subprocess.Popen') as process, \
                 patch.object(Path,'open',side_effect=AssertionError('No files should be opened')):
                for action in actions:
                    with self.subTest(action=action),self.assertRaisesRegex(PermissionError,'IT administrator'):
                        action()
            network.assert_not_called();process.assert_not_called()
            self.assertFalse(destination.exists());self.assertEqual(list(root.iterdir()),[])

    def test_normal_mode_download_retains_integrity_checks(self):
        body=b'normal approved package';manifest=package(body=body)
        class Response(io.BytesIO):
            def geturl(self):return 'https://release-assets.githubusercontent.com/package'
        with tempfile.TemporaryDirectory() as directory,patch('app_storage.managed_mode',return_value=False):
            destination=Path(directory)/'updates'
            with patch('app_updates.request',return_value=Response(body)):
                target=download_update(manifest,destination)
            self.assertEqual(target.read_bytes(),body)
            with patch('app_updates.request',return_value=Response(b'tampered')):
                with self.assertRaisesRegex(ValueError,'verification failed'):
                    download_update(manifest,destination)
            self.assertEqual(target.read_bytes(),body)
            self.assertEqual(list(destination.glob('*.part')),[])

    def test_update_cache_honors_selected_data_root_in_normal_mode(self):
        from app_info import InfoTab
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            with patch('app_storage.managed_mode',return_value=False), \
                 patch('app_storage.data_directory',return_value=root), \
                 patch('app_storage.data_subdirectory',return_value=root/'updates') as selected, \
                 patch('app_installation.distribution_kind',return_value='portable-zip'), \
                 patch('app_info.QtCore.QStandardPaths.writableLocation') as profile:
                result=InfoTab.update_directory(None)
            self.assertEqual(result,root/'updates'/'portable-zip')
            self.assertTrue(result.is_dir());selected.assert_called_once_with('updates');profile.assert_not_called()

    def test_managed_cache_cannot_create_update_storage(self):
        from app_info import InfoTab
        with patch('app_storage.managed_mode',return_value=True), \
             patch('app_storage.data_subdirectory') as folder:
            with self.assertRaisesRegex(PermissionError,'IT administrator'):
                InfoTab.update_directory(None)
        folder.assert_not_called()

    def test_normal_update_restart_preserves_selected_storage_without_global_change(self):
        import os
        from app_updates import restart_environment
        selected=Path('/approved/application-data')
        with patch('app_storage.data_directory',return_value=selected), \
             patch.dict(os.environ,{'ANALIZER_DATA_DIR':'previous-value'}):
            environment=restart_environment()
            self.assertEqual(environment['ANALIZER_DATA_DIR'],str(selected))
            self.assertEqual(os.environ['ANALIZER_DATA_DIR'],'previous-value')


class ManagedExtensionTests(unittest.TestCase):
    def test_existing_plugin_and_malformed_config_are_never_loaded_or_changed(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);plugins=root/'patches';plugins.mkdir()
            marker=root/'executed.txt';source=plugins/'custom.py'
            source.write_text('from pathlib import Path\nPath('+repr(str(marker))+').write_text("executed")\n'
                              'def register_patch(manager):\n manager.custom_kpi_hooks.append(lambda frame:[])\n')
            manager=PluginManager(plugins);manager.config.write_text('{malformed on purpose')
            original=source.read_bytes();config=manager.config.read_bytes()
            with patch('app_storage.managed_mode',return_value=True):
                self.assertEqual(manager.reload(),{});self.assertEqual(manager.files(),[])
                actions=(lambda:manager.install(source),lambda:manager.set_enabled('custom.py',True),
                         lambda:manager._apply_patch(source),lambda:manager.save_states({'custom.py':True}),
                         lambda:manager.remove('custom.py'))
                for action in actions:
                    with self.assertRaisesRegex(PermissionError,'disabled in managed mode'):action()
            self.assertFalse(marker.exists());self.assertEqual(source.read_bytes(),original)
            self.assertEqual(manager.config.read_bytes(),config)
            self.assertEqual(manager.custom_kpi_hooks,[]);self.assertEqual(manager._loaded_modules,{})

    def test_normal_mode_plugin_install_enable_and_disable_remain_available(self):
        with tempfile.TemporaryDirectory() as directory,patch('app_storage.managed_mode',return_value=False):
            root=Path(directory);source=root/'custom.py'
            source.write_text('def register_patch(manager):\n manager.custom_kpi_hooks.append(lambda frame:["ok"])\n')
            manager=PluginManager(root/'patches');manager.install(source)
            self.assertEqual(manager.custom_kpi_hooks[0](None),['ok'])
            manager.set_enabled('custom.py',False);self.assertEqual(manager.custom_kpi_hooks,[])
            manager.set_enabled('custom.py',True);self.assertEqual(manager.custom_kpi_hooks[0](None),['ok'])
            manager.remove('custom.py');self.assertEqual(manager.custom_kpi_hooks,[])

    def test_managed_extension_ui_entry_points_are_passive(self):
        from app_studio_tools import StudioTools
        window=MagicMock()
        with patch('app_storage.managed_mode',return_value=True):
            for action in (StudioTools.extensions_dialog,StudioTools.plugin_plots):
                with self.assertRaisesRegex(PermissionError,'disabled in managed mode'):action(window)
        window.assert_not_called();self.assertEqual(window.method_calls,[])


class UpdateHelperPolicyTests(unittest.TestCase):
    def test_helper_readiness_requires_current_process_and_nonce(self):
        with tempfile.TemporaryDirectory() as directory:
            ready=Path(directory)/'helper-ready.json';process=MagicMock(pid=1234)
            process.poll.return_value=None;process.wait.return_value=0
            for invalid in ({'token':'different','pid':1234},{'token':'expected','pid':999}):
                ready.write_text(json.dumps(invalid))
                with self.assertRaises(TimeoutError):
                    _wait_for_helper_ready(process,ready,'expected',timeout=0)
                process.terminate.assert_called_once();process.reset_mock()
            ready.write_text(json.dumps({'token':'expected','pid':1234}))
            _wait_for_helper_ready(process,ready,'expected',timeout=0)
            process.terminate.assert_not_called()

    def test_policy_rejection_preserves_current_runtime_and_prevents_commit(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);current=root/'app.exe';current.write_bytes(b'old')
            download=root/'new.exe';download.write_bytes(b'new');recovery=workspace(root/'snapshot')
            process=MagicMock(pid=1234);process.poll.return_value=1
            with patch('app_storage.managed_mode',return_value=False), \
                 patch('sys.executable',str(current)), \
                 patch('app_update_launcher.subprocess.Popen',return_value=process) as launch, \
                 patch('app_operation_context.mark_committed') as committed:
                with self.assertRaisesRegex(PermissionError,'current app remains open'):
                    launch_transaction(download,recovery,root/'updates',package(),parent_pid=42)
            self.assertEqual(current.read_bytes(),b'old');self.assertEqual(download.read_bytes(),b'new')
            committed.assert_not_called();process.terminate.assert_not_called()
            command=launch.call_args.args[0]
            self.assertNotIn('-ExecutionPolicy',command);self.assertNotIn('Bypass',command)
            script=next((root/'updates').rglob('install-update.ps1')).read_text(encoding='utf-8-sig')
            self.assertLess(script.index('helper-ready.json'),script.index('Wait-Process'))
            recovery_note=next((root/'updates').rglob('RECOVERY.txt')).read_text()
            self.assertNotIn('ExecutionPolicy',recovery_note)

    def test_timeout_terminates_helper_before_handing_control_to_it(self):
        with tempfile.TemporaryDirectory() as directory:
            process=MagicMock(pid=1234);process.poll.return_value=None;process.wait.return_value=0
            with self.assertRaisesRegex(TimeoutError,'current app remains open'):
                _wait_for_helper_ready(process,Path(directory)/'missing','nonce',timeout=0)
            process.terminate.assert_called_once();process.wait.assert_called_once_with(timeout=5)
            process.kill.assert_not_called()

    def test_cancellation_stops_waiting_helper_before_runtime_switch(self):
        import threading
        from app_operation_context import operation_context
        with tempfile.TemporaryDirectory() as directory:
            process=MagicMock(pid=1234);process.poll.return_value=None;process.wait.return_value=0
            cancelled=threading.Event();cancelled.set()
            with operation_context(cancelled,lambda *args:None):
                with self.assertRaises(InterruptedError):
                    _wait_for_helper_ready(process,Path(directory)/'missing','nonce')
            process.terminate.assert_called_once()

    def test_spawn_denial_is_visible_and_does_not_commit(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);current=root/'app.exe';current.write_bytes(b'old')
            download=root/'new.exe';download.write_bytes(b'new');recovery=workspace(root/'snapshot')
            with patch('app_storage.managed_mode',return_value=False), \
                 patch('sys.executable',str(current)), \
                 patch('app_update_launcher.subprocess.Popen',side_effect=PermissionError('policy')), \
                 patch('app_operation_context.mark_committed') as committed:
                with self.assertRaisesRegex(OSError,'current app remains open'):
                    launch_transaction(download,recovery,root/'updates',package(),parent_pid=42)
            self.assertEqual(current.read_bytes(),b'old');committed.assert_not_called()


class ManagedUpdateUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6 import QtWidgets
        cls.app=QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def test_managed_ui_disables_update_actions_and_callbacks_cannot_reenable_them(self):
        from PySide6 import QtCore,QtWidgets
        from app_info import InfoTab
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);window=QtWidgets.QMainWindow()
            with patch('app_storage.managed_mode',return_value=True), \
                 patch('app_output.output_directory',return_value=root/'outputs'), \
                 patch('app_lifecycle.settings_directory',return_value=root/'settings'), \
                 patch('app_info.UpdateTask') as worker,patch('app_info.open_file') as dialog:
                info=InfoTab(window)
                for action in (info.check,info.import_offline,info.update):action()
                info.checked({},None);info.offline_imported(({},root/'untrusted.exe'),None)
                info.downloaded(root/'untrusted.exe',None)
                for button in (info.check_button,info.install_button,info.offline_button):
                    self.assertFalse(button.isEnabled())
                self.assertIn('IT administrator',info.status.text())
                self.assertEqual(info.deployment_label.text(),'Deployment: Managed by IT')
                self.assertIn('Application runtime:',info.storage_labels['runtime'].text())
                self.assertIn('Temporary data:',info.storage_labels['temp'].text())
                self.assertIsNone(info.download);self.assertIsNone(info.manifest)
                worker.assert_not_called();dialog.assert_not_called()
                self.assertEqual(list(root.iterdir()),[])
                info.close();info.deleteLater();window.close();window.deleteLater()
                self.app.sendPostedEvents(None,QtCore.QEvent.Type.DeferredDelete);self.app.processEvents()


if __name__=='__main__':
    unittest.main()
