"""Windowed EXE entry point with startup diagnostics and a bundled self-test."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import traceback
import zipfile


def self_test():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd
    from PIL import Image
    import openpyxl
    import xlrd
    from app_comparator import ComparisonEngine
    from app_data import DataEngine, DRUM_SYNC_STRATEGY
    from app_inspection import comparison_traces, sample_trace, format_comparison_samples
    from app_simulation import load_simulation_reference, specs_for_curves
    from app_support import write_excel_frame

    assets = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
    for filename in ('app_icon.ico', 'app_logo.png'):
        with Image.open(assets / filename) as asset:
            asset.load()
    frame = pd.DataFrame({
        'time': [0,1,1,2,3,4], 'drum_speed': [0,40,50,1000,800,0],
        'water_volume': [0,5,5,3,0,0], 'water_amount': [0,5,5,5,5,5],
        'water_temp': [15,20,20,25,22,20], 'water_pressure': [0,500,500,300,0,0],
        'process_state': [0,3,11,26,49,0], 'stwf_number': [0,41,159,2907,73,0],
        'pre_wash_valve_open': [0,1,0,0,0,0], 'main_wash_valve_open': [0,0,0,0,0,0],
        'drain_open': [0,0,0,1,1,0], 'heater_power': [0,2000,2000,0,0,0],
    })
    with tempfile.TemporaryDirectory(prefix='analyzer_exe_check_') as directory:
        directory = Path(directory)
        csv = directory / 'run_simulated_values.csv'
        frame.to_csv(csv, index=False)
        package = directory / 'simulation.zip'
        pd_sync = directory / 'power_sync.csv'
        rd_sync = directory / 'machine_sync.csv'
        pd.DataFrame({'time':[0,1,2,3,4,5], 'P-E1':[2,3,2,53,53,2]}).to_csv(pd_sync,index=False)
        pd.DataFrame({'timestamp':pd.date_range('2026-10-03 10:25:56',periods=6,freq='s'),
                      'Drump speed feedback':[6,0,0,23,30,0]}).to_csv(rd_sync,index=False)
        aligned = DataEngine(str(pd_sync),str(rd_sync),DRUM_SYNC_STRATEGY)
        report = aligned.sync_report
        if (report['drum_event_timestamp'] != report['power_event_timestamp_aligned']
                or report['drum_event_elapsed_seconds'] != 3 or len(aligned.get_data()) != 6):
            raise RuntimeError('First-drum / first-power-rise synchronization failed.')
        with zipfile.ZipFile(package, 'w') as archive:
            archive.write(csv, 'test/run_simulated_values.csv')
        adapter = load_simulation_reference(package, pressure_unit='unknown', pressure_display_unit='Pa', preserve_pressure_numbers=True)
        try:
            curves = adapter.extract_curves()
            if len(curves) != 10 or len(adapter.frame) != 6:
                raise RuntimeError('CSV signals or duplicate samples were lost.')
            if curves['pressure']['value'].max() != 500 or curves['pressure'].attrs['unit'] != 'Pa':
                raise RuntimeError('Original pressure numbers or Pa label were changed.')
            if curves['actual_remaining_time']['value'].iloc[-1] != 0:
                raise RuntimeError('Actual remaining time did not reach zero.')
            bench = pd.DataFrame({'time_min':[0,1,2,3,4], 'heat valve':[0,128,0,0,0],
                                  'water pressure [mbar]':[0,500,300,0,0],
                                  'Drump Speed':[0,1200,1200,1200,0],
                                  'Drump speed feedback':[0,40,1000,800,0]})
            specs = specs_for_curves(curves)
            columns = ComparisonEngine.find_bench_columns(bench,specs)
            pressure = comparison_traces(bench,curves,columns,specs)['pressure']
            if sample_trace(pressure['bench'],1) != 500 or sample_trace(pressure['sim'],1) != 500:
                raise RuntimeError('Pressure cursor converted original numbers.')
            if columns['drum_speed'] != 'Drump speed feedback':
                raise RuntimeError('Actual RPM feedback was not selected.')
            traces = comparison_traces(bench,curves,columns,specs)['heater_power']
            sim = sample_trace(traces['sim'],1.5)
            state = sample_trace(traces['bench'],1.5)
            spec = next(spec for spec in specs if spec['key']=='heater_power')
            if format_comparison_samples(spec,sim,state,traces['bench_kind'])[2] != 'MATCH':
                raise RuntimeError('Heater watts/state mapping failed.')
            card = ComparisonEngine.generate_scorecard(bench,curves).set_index('parameter')
            if card.loc['Total Heating Active Duration','raw_val'] != '1.00 min' or card.loc['Total Heating Active Duration','status'] != 'GREEN':
                raise RuntimeError('Raw 128 heater ON time or colour band failed.')
            fig, axes, twins, error = ComparisonEngine.render_comparison_figure(bench,curves)
            if error or len(axes) != 10 or len(twins) != 1:
                raise RuntimeError('Bundled plot renderer failed.')
            fig.savefig(directory / 'comparison.png')
            plt.close(fig)
            with pd.ExcelWriter(directory / 'comparison.xlsx',engine='openpyxl') as writer:
                write_excel_frame(writer,ComparisonEngine.heater_state_report(bench,curves),'Heater_State_Comparison')
            restored = pd.read_excel(directory / 'comparison.xlsx')
            if len(restored) != 11:
                raise RuntimeError('Excel export/readback did not retain all rows.')
        finally:
            adapter.close()
    from app_workbench_selftest import self_test as qt_self_test
    modern = qt_self_test()
    from app_version import VERSION
    return {'ok':True, 'version':VERSION, 'modern':modern, 'frozen':bool(getattr(sys,'frozen',False)),
            'python':sys.version.split()[0],
            'pandas':pd.__version__, 'numpy':np.__version__, 'matplotlib':matplotlib.__version__,
            'openpyxl':openpyxl.__version__, 'xlrd':xlrd.__version__,
            'checks':['icons','ZIP/CSV import','original pressure numbers with Pa labels','actual remaining time',
                      'RPM feedback','first drum / first power-rise synchronization','128 heater ON time','difference colours',
                      'heater watts/ON-OFF cursor','plot rendering','Excel export/readback']}


def startup_error(details):
    from app_storage import data_directory, data_subdirectory, storage_requested_early
    try:
        if data_directory() is not None:
            base = data_subdirectory('logs')
        elif storage_requested_early():
            raise OSError('No writable managed data folder is available.')
        else:
            base = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'ApplianceSignalStudio'
        base.mkdir(parents=True,exist_ok=True)
        log = base / 'startup-error.log'
        log.write_text(details,encoding='utf-8')
        message = f'The analyzer could not start. Details are saved in:\n{log}'
    except OSError:
        message = 'The analyzer could not start. No fallback log was written.\n\n' + details[-2500:]
    if sys.platform == 'win32':
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,message,'Appliance Signal Studio',0x10)
    elif sys.stderr is not None:
        print(message,file=sys.stderr)


def entry_main():
    parser = argparse.ArgumentParser(description='Appliance Signal Studio')
    parser.add_argument('--self-test',action='store_true')
    parser.add_argument('--installation-check',action='store_true')
    parser.add_argument('--acceptance-check',action='store_true')
    parser.add_argument('--samples',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--report',type=Path)
    parser.add_argument('--restore',type=Path,help='Restore a recovery workspace after an update')
    parser.add_argument('--update-request',type=Path,help=argparse.SUPPRESS)
    parser.add_argument('--managed',action='store_true',help='Use app-local data with IT-managed updates and no plugins')
    parser.add_argument('--data-dir',type=Path,help='Approved absolute folder for application data and temporary files')
    parser.add_argument('--choose-data-dir',action='store_true',help='Choose an approved application data folder before opening')
    args = parser.parse_args()
    report = args.report.resolve() if args.report else None
    diagnostic = args.self_test or args.installation_check or args.acceptance_check
    try:
        from app_storage import configure_storage
        if not configure_storage(args.data_dir,managed=args.managed,choose=args.choose_data_dir,
                                 interactive=not diagnostic):
            return 0
    except Exception:
        details = traceback.format_exc()
        if diagnostic:
            if report:
                report.parent.mkdir(parents=True,exist_ok=True)
                report.write_text(json.dumps({'ok':False,'error':details},indent=2),encoding='utf-8')
            elif sys.stderr is not None:
                print(details,file=sys.stderr)
        else:
            startup_error(details)
        return 1
    if args.self_test or args.installation_check or args.acceptance_check:
        try:
            if args.acceptance_check:
                from app_release_acceptance import run_acceptance
                result = run_acceptance(args.samples, args.output or Path(tempfile.mkdtemp(prefix='signal-acceptance-')))
            elif args.installation_check:
                from app_installation import installation_check
                result = installation_check()
            else:
                result = self_test()
        except Exception:
            result = {'ok':False,'error':traceback.format_exc()}
        from app_storage import storage_diagnostics
        result.update(storage_diagnostics())
        if report:
            report.parent.mkdir(parents=True,exist_ok=True)
            report.write_text(json.dumps(result,indent=2),encoding='utf-8')
        elif sys.stdout is not None:
            print(json.dumps(result,indent=2))
        return 0 if result['ok'] else 1
    try:
        from app_installation import hold_application_mutex
        hold_application_mutex()
        from main import run
        return run()
    except Exception:
        details=traceback.format_exc()
        from app_update_transaction import acknowledge_failure
        acknowledge_failure(details)
        if not args.update_request:startup_error(details)
        return 1


if __name__=='__main__':
    raise SystemExit(entry_main())
