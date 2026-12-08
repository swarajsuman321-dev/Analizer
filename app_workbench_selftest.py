"""Bundle smoke test for the modern frontend and its core runtime dependencies."""
def check_fresh_csv_timing():
    """Check real fresh-open and recovery paths in source and frozen runtimes."""
    import csv
    import os
    import sys
    import tempfile
    import time
    from datetime import datetime, timedelta
    from pathlib import Path
    from unittest.mock import patch
    import numpy as np
    from PySide6 import QtWidgets
    from app_workbench import AdvancedStudioWindow

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    stamps = ['="2026-11-10 12:00:00.123456"', '="2026-11-10 12:00:00.223456"',
              '="2026-11-10 12:00:00.323456"', '="2026-11-10 12:00:00.423956"',
              '="2026-11-10 12:00:00.523956"', '="2026-11-10 12:00:00.624206"']
    seconds = np.array([0., .1, .2, .3005, .4005, .50075])
    readings = {'Power [W]': [10, 20, 30, 40, 50, 60],
                'Speed [RPM]': [0, 50, 100, 50, 0, 25]}
    clocks = ['="' + stamp[2:-1].split(' ', 1)[1] + '"' for stamp in stamps]
    formats = {
        'bom_datetime': {'datetime': stamps},
        'bom_split_datetime': {' Date ': ['="2026-11-10"'] * 6, ' Time ': clocks},
        'numeric_calendar_clock': {'Date': [20261110] * 6, 'Time': clocks},
    }
    # Preserve real clock irregularity: a duplicate and a long gap are not a 10 Hz grid.
    irregular_us = [0, 99000, 99000, 201000, 120201000, 120201123]
    origin = datetime(2026, 11, 10, 12, 0, 0, 123456)
    formats['bom_chinese_time'] = {'时间': [(origin + timedelta(microseconds=value)).strftime('%Y-%m-%d %H:%M:%S.%f')
                                         for value in irregular_us]}
    timings = {name: seconds for name in formats}
    timings['bom_chinese_time'] = np.array(irregular_us) / 1000000
    errors = []

    def require(condition, message):
        if not condition:
            raise RuntimeError(message)

    def events():
        app.processEvents()
        time.sleep(.025)  # Release the GIL so the real Python worker can finish.
        app.processEvents()

    def wait(window):
        deadline = time.monotonic() + 30
        while (window.busy or window.workers) and time.monotonic() < deadline:
            events()
        if window.busy or window.workers:
            window.cancel_operation()
            cleanup = time.monotonic() + 5
            while (window.busy or window.workers) and time.monotonic() < cleanup:
                events()
            raise RuntimeError('CSV timing check worker exceeded its 30-second deadline')
        events()
        if errors:
            raise RuntimeError('CSV timing check application errors: ' + '; '.join(errors))

    def check_format(root, clock_columns, expected_seconds):
        path = root / 'synthetic-clock.csv'
        with path.open('w', encoding='utf-8-sig', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow([*clock_columns, *readings])
            writer.writerows(zip(*clock_columns.values(), *readings.values()))
        original = path.read_bytes()
        workspace = root / 'timing-workspace.json'

        def verify(window, count):
            require(len(window.store.datasets) == count, 'Fresh open did not add a recording')
            require(len(window.store.channels) == count * len(readings), 'CSV signals were lost')
            for dataset in window.store.datasets.values():
                frame = dataset.frame
                require(len(frame) == len(stamps), 'Source rows were lost')
                for index, (name, values) in enumerate(clock_columns.items()):
                    require(str(frame.columns[index]).lstrip('\ufeff') == name, 'Original clock heading changed')
                    require(frame.iloc[:, index].tolist() == values, 'Original clock text or date values changed')
                for name, values in readings.items():
                    np.testing.assert_array_equal(frame[name], values)
            for channel in window.store.channels.values():
                require((channel.coordinate_kind, channel.coordinate_unit) == ('time', 'min'), 'CSV used sample coordinates')
                require(channel.attributes['time_origin'] == '2026-11-10T12:00:00.123456', 'Timestamp origin lost precision')
                np.testing.assert_allclose(channel.x, expected_seconds / 60, rtol=0, atol=1e-12)
                np.testing.assert_allclose(np.diff(channel.x) * 60, np.diff(expected_seconds), rtol=0, atol=1e-10)
                np.testing.assert_array_equal(channel.y, readings[channel.name])
            panes = [pane for pane in window.dashboard.visible_panes() if pane.ids]
            require(panes, 'Freshly opened CSV was not plotted')
            for pane in panes:
                axis = pane.getAxis('bottom')
                require(pane.coordinate == ('time', 'min'), 'Plot coordinate is not time in minutes')
                require((axis.labelText, axis.labelUnits) == ('time', 'min'), 'Plot axis labels do not match its clock')
            require(path.read_bytes() == original, 'Opening or restoring rewrote the source CSV')

        def open_csv(window):
            with patch.object(QtWidgets.QFileDialog, 'getOpenFileNames', return_value=([str(path)], 'Data')):
                require(window.open_data(), 'Open Data Files did not start')
            wait(window)

        with patch.object(QtWidgets.QMessageBox, 'warning', side_effect=lambda *args: errors.append(str(args[-1]))), \
                patch.object(sys, 'excepthook', side_effect=lambda kind, value, traceback: errors.append(str(value))):
            for restore in (False, True):
                # Separate empty settings prove neither run relies on prior configuration.
                settings = root / ('restored-settings' if restore else 'fresh-settings')
                settings.mkdir()
                from app_storage import data_directory
                from contextlib import ExitStack
                with ExitStack() as context:
                    context.enter_context(patch.dict(os.environ, {'ANALIZER_SETTINGS_DIR': str(settings), 'ANALIZER_OUTPUT_DIR': str(root / 'output')}))
                    if data_directory() is not None:
                        # Managed data routing intentionally ignores legacy env
                        # overrides. Isolate smoke settings inside its own Temp
                        # tree without weakening that production behavior.
                        context.enter_context(patch('app_lifecycle.settings_directory',return_value=settings))
                    window = AdvancedStudioWindow()
                    try:
                        window.show()
                        events()
                        require(not window.store.channels and not window.store.datasets, 'Workbench did not start empty')
                        if restore:
                            with patch.object(QtWidgets.QFileDialog, 'getOpenFileName', return_value=(str(workspace), 'Workspace')):
                                window.restore()
                            wait(window)
                            verify(window, 1)
                            open_csv(window)
                            verify(window, 2)
                        else:
                            open_csv(window)
                            verify(window, 1)
                            with patch.object(QtWidgets.QFileDialog, 'getSaveFileName', return_value=(str(workspace), 'Workspace')):
                                window.save()
                            wait(window)
                            require(workspace.is_file(), 'Workspace save did not finish')
                    finally:
                        window.close()
                        app.processEvents()
            if errors:
                raise RuntimeError('CSV timing check application errors: ' + '; '.join(errors))
    with tempfile.TemporaryDirectory(prefix='analyzer_csv_timing_') as directory:
        for name, clock_columns in formats.items():
            root = Path(directory) / name
            root.mkdir()
            try:
                check_format(root, clock_columns, timings[name])
            except Exception as exc:
                raise RuntimeError(f'{name} fresh CSV timing check failed: {exc}') from exc
    return {'fresh_open': True, 'workspace_restore': True, 'fresh_open_after_restore': True,
            'rows_per_recording': len(stamps), 'channels_per_recording': len(readings),
            'span_seconds': float(seconds[-1]), 'source_preserved': True, 'formats': list(formats),
            'format_spans_seconds': {name: float(values[-1]) for name, values in timings.items()}}


def self_test():
    import tempfile
    from pathlib import Path
    import numpy as np
    from PySide6 import QtWidgets,QtCore
    from app_workbench import AdvancedStudioWindow
    from app_signal_processing import transform
    from app_workspace_io import save_workspace,load_workspace,render_report
    app=QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    csv_timing = check_fresh_csv_timing()
    window=AdvancedStudioWindow();window.show()
    from app_channel_store import Channel
    x=np.linspace(0,10,1001)
    first=window.store.add(Channel('Synthetic test signal',x,np.sin(x),unit='V',coordinate_unit='min',attributes={'match_percent':90}))
    window.dashboard.assign([first.id]);app.processEvents()
    try:
        if window.windowIcon().isNull() or app.windowIcon().isNull():raise RuntimeError('Application icon was not loaded')
        first=next(iter(window.store.channels.values()));fft=window.store.add(transform(first,'FFT'))
        window.dashboard.assign([fft.id]);app.processEvents()
        if window.dashboard.layout_name!='Horizontal split':raise RuntimeError('Frequency layout separation failed')
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);path=save_workspace(root/'workspace.json',window.store,[w.state() for w in window.workspaces],window.ui_state())
            restored,views,ui=load_workspace(path)
            for id,c in window.store.channels.items():np.testing.assert_array_equal(c.y,restored.channels[id].y)
            render_report(root/'report.svg',window.store,window.dashboard.state())
            if (root/'report.svg').stat().st_size<100:raise RuntimeError('SVG export failed')
            from app_version import VERSION
            if VERSION not in window.info.manuals or 'Updates' not in window.info.manual.toPlainText():raise RuntimeError('Bundled Info manual is missing')
            if window.tabs.count()!=2 or not hasattr(window,'help_action') or window.help.topics.findText('View menu and panel layout')<0:raise RuntimeError('Manual navigation is missing')
            if not window.info_dialog.isModal() or window.help_dialog.isModal() or window.help.parentWidget() is not window.help_dialog:raise RuntimeError('About/Help window separation failed')
            if hasattr(window.portal,'select_all') or not window.dashboard.navigation_actions:raise RuntimeError('Dataset isolation or header navigation is missing')
            import sys
            if sys.platform=='win32' and getattr(sys,'frozen',False):
                from app_lifecycle import windows_product_version,PRODUCT
                metadata=windows_product_version(sys.executable)
                if not metadata or metadata['ProductName']!=PRODUCT or metadata['FileVersion']!=VERSION+'.0':raise RuntimeError('Windows product/version metadata mismatch')
            from app_reporting import export_report
            for suffix in ('pdf','png','xlsx','csv'):
                export_report(root/('report.'+suffix),window.store,window.dashboard.state())
                if (root/('report.'+suffix)).stat().st_size<100:raise RuntimeError(f'{suffix} report export failed')
            from app_studio_state import channel_preset,export_full_workbook
            preset=channel_preset(window.store,window.dashboard,window.studio.options)
            if window.studio.apply_preset(preset)!=2:raise RuntimeError('Channel preset roundtrip failed')
            window.studio.toggle_normalized();window.studio.toggle_normalized()
            from app_extensions import PluginManager
            from app_storage import managed_mode
            window.studio.plugins=PluginManager(root/'extensions')
            if managed_mode():
                try:
                    window.studio.plugins.install(root/'not-created.py')
                except PermissionError:
                    pass
                else:
                    raise RuntimeError('Managed package allowed plugin installation')
                if (root/'extensions').exists():
                    raise RuntimeError('Managed plugin rejection wrote a plugin directory')
            else:
                plugin=root/'smoke_plugin.py';plugin.write_text("def register_patch(manager):\n manager.custom_kpi_hooks.append(lambda frame:[('Rows',len(frame))])\n manager.custom_plot_hooks.append(lambda fig,axes,frame:axes[0].plot(frame.relative_minutes,frame.power))\n")
                window.studio.plugins.install(plugin)
            import pandas as pd
            from app_analysis_service import add_table,load_reference
            frame=pd.DataFrame({'relative_minutes':x,'power':np.sin(x)})
            add_table(window.store,'Smoke data',frame,sheet='Synchronized_Series')
            if not managed_mode():
                dialog=window.studio.plugin_plots();app.processEvents();dialog.close()
            export_full_workbook(root/'complete.xlsx',window.store,window.dashboard.state())
            if (root/'complete.xlsx').stat().st_size<100:raise RuntimeError('Complete workbook failed')
            from nptdms import TdmsWriter,ChannelObject
            from app_channel_store import ChannelStore
            from app_ingestion import ingest
            tdms=root/'smoke.tdms'
            with TdmsWriter(tdms) as writer:
                writer.write_segment([ChannelObject('Temperature','Time',np.array([0.,60.,120.]),properties={'unit_string':'s'}),ChannelObject('Temperature','Reading',np.array([20.,21.,22.]),properties={'unit_string':'°C'})])
            tdms_store=ChannelStore();ingest(tdms_store,tdms);tdms_channel=next(iter(tdms_store.channels.values()))
            np.testing.assert_allclose(tdms_channel.x,[0,1,2])
            if tdms_channel.unit!='°C':raise RuntimeError('Bundled TDMS reader lost engineering units')
            from app_tdms_templates import ParameterTemplates,ParameterReview
            templates=ParameterTemplates(root/'parameters.json');review=ParameterReview(templates.unknown(tdms_store),window)
            templates.save(review.entries());review.close();templates.apply(tdms_store)
            if templates.unknown(tdms_store):raise RuntimeError('Bundled TDMS template did not persist')
            window.merge_store(tdms_store);dataset_ids=list(tdms_store.datasets);window.drop_recordings(dataset_ids)
            if any(id in window.store.channels for id in tdms_store.channels):raise RuntimeError('Complete recording removal failed')
            hover_pane=window.dashboard.panes[0];positions=[line.value() for line in hover_pane.cursor_lines]
            hover_pane._mouse_hover((hover_pane.getViewBox().sceneBoundingRect().center(),))
            if hover_pane.hover_state is None:raise RuntimeError('Mouse XY hover failed')
            if hasattr(hover_pane,'hover_label') or 'Mouse X' not in window.dashboard.hover_readout.toolTip():raise RuntimeError('Mouse readout must stay outside the canvas')
            header=window.tabs.cornerWidget(QtCore.Qt.Corner.TopRightCorner)
            if header is None or window.dashboard.navigation_bar.parentWidget() is not header or not {'x','y','xy','pan','reset'}<=window.dashboard.navigation_actions.keys():raise RuntimeError('Graph-header navigation controls are missing')
            if window.about_menu.actions()!=[window.help_action,window.info_action]:raise RuntimeError('About menu navigation is missing')
            if [line.value() for line in hover_pane.cursor_lines]!=positions:raise RuntimeError('Hover moved measurement cursors')
            hover_pane.clear_hover()
            from PIL import Image,ImageDraw
            image=Image.new('RGB',(800,704),'white');draw=ImageDraw.Draw(image)
            draw.rectangle((50,40,750,620),outline='black',width=2);draw.line((55,250,745,250),fill=(32,32,32),width=3);image.save(root/'reference.png')
            reference=load_reference(root/'reference.png',calibration={'duration_min':10,'plot_bounds':[50,750,40,620]})
            if not reference.channels:raise RuntimeError('Image reference extraction failed')
            from app_engineering_analytics import analyze_run
            from app_appliance_profiles import load_profile
            from app_engineering_reports import export_engineering,SHEETS
            from app_channel_store import Dataset
            engineering_store=ChannelStore();dataset=Dataset('Engineering smoke',pd.DataFrame());engineering_store.datasets[dataset.id]=dataset
            engineering_store.add(Channel('Power',[0,60,120],[1000,1000,1000],unit='W',coordinate_unit='s',dataset_id=dataset.id))
            engineering=analyze_run(engineering_store,load_profile())
            energy=next(k for k in engineering['kpis'] if k['id']=='total_energy')
            if not np.isclose(energy['value'],1/30):raise RuntimeError('Engineering energy conversion failed')
            for suffix in ('pdf','xlsx'):
                export_engineering(root/('engineering.'+suffix),engineering_store,[engineering])
            if list(pd.read_excel(root/'engineering.xlsx',sheet_name=None))!=SHEETS:raise RuntimeError('Engineering workbook sheets missing')
            if hasattr(window.dashboard,'quick_zoom_bar'):raise RuntimeError('Duplicate navigation controls remain')
        return {'qt_gui_checked':True,'channels':len(window.store.channels),'csv_timing':csv_timing,'checks':['Qt startup','fresh BOM CSV timestamps and recovery timing','application and window icons','bundled version manual','separate About and User Manual windows','single header navigation and fixed hover readout','per-file channel controls','Windows product/version identity','TDMS reader and units','TDMS parameter review and saved template','whole recording removal','mouse XY hover','synthetic channel data','FFT coordinate separation','portable workspace','SVG presentation','PDF/PNG reports','interval Excel/CSV','presets','normalized tracks','managed plugin rejection' if managed_mode() else 'extension hooks and Qt plot','full workbook','image-reference calibration','bundled appliance profiles','engineering KPI energy','engineering PDF and nine-sheet workbook']}
    finally:window.close();app.processEvents()
