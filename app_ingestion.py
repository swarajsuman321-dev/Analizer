"""Generic file readers; source tables are kept separate from projections."""
from pathlib import Path
import re
import zipfile
import numpy as np
import pandas as pd
from app_channel_store import Channel, Dataset


def read_tables(path):
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == '.tdms':
        from app_tdms import read_tdms_tables
        return read_tdms_tables(path)
    if suffix == '.zip':
        with zipfile.ZipFile(path) as archive:
            names = [n for n in archive.namelist() if n.lower().endswith('.csv')]
            if not names:
                raise ValueError('ZIP contains no CSV data')
            return [(n, pd.read_csv(archive.open(n), sep=None, engine='python')) for n in names]
    if suffix in ('.xlsx', '.xls'):
        return list(pd.read_excel(path, sheet_name=None).items())
    if suffix == '.parquet':
        return [(path.name, pd.read_parquet(path))]
    if suffix == '.json':
        return [(path.name, pd.read_json(path))]
    try:
        frame=pd.read_csv(path,sep=None,engine='python')
    except (pd.errors.ParserError,UnicodeDecodeError):
        # Bench instruments such as WT500 prepend a variable-width settings
        # block. Reuse the lossless engineering header/unit reader for these.
        from app_data import smart_read_file
        frame=smart_read_file(path)
    return [(path.name,frame)]


def ingest(store, path, time_column=None, coordinate_unit=None,force_sample=False):
    from app_operation_context import checkpoint
    checkpoint('Reading '+Path(path).name)
    if Path(path).suffix.lower()=='.tdms':
        from app_tdms import ingest_tdms
        return ingest_tdms(store,path,time_column,coordinate_unit,force_sample)
    ids = []
    with store.batch():
        for name, frame in read_tables(path):
            ids.extend(ingest_table(store,name,frame,path,time_column,coordinate_unit,force_sample))
    return ids


def ingest_table(store, name, frame, source, time_column=None, coordinate_unit=None, force_sample=False):
    """Project one retained source table without rereading or rewriting its file."""
    from app_operation_context import checkpoint
    ids = []
    selection = ('sample' if force_sample or coordinate_unit == 'sample' else
                 'explicit' if time_column is not None or coordinate_unit is not None else 'automatic')
    with store.batch():
        checkpoint('Preparing '+name)
        ds = Dataset(name, frame.copy(deep=True), str(source))
        store.datasets[ds.id] = ds
        from app_unit_detection import detect_unit,projection_frame
        frame = projection_frame(frame)
        # Python's CSV delimiter sniffer can retain the UTF-8 BOM in the
        # first heading. Normalize only the match, retaining source keys/text.
        from app_data import normalize_clock_heading
        names = {normalize_clock_heading(c): c for c in frame.columns}
        candidates = [c for c in frame.columns if re.match(r'^(?:timestamp|datetime|date[ _]time|time|elapsed|relative[ _](?:time|minutes|seconds)|date)(?:$|[ _\[(])',normalize_clock_heading(c),re.I) and not re.search(r'remain|left|countdown',str(c),re.I)]
        time_origin=None
        clock = None if force_sample else time_column if time_column is not None else (candidates[0] if candidates else None)
        clock_columns={clock}
        unit = coordinate_unit or ('s' if clock is not None else 'sample')
        kind = 'time' if clock is not None and unit!='sample' else 'sample'
        if clock is not None:
            from app_data import timestamp_text, _parse_timestamp_column, _compact_calendar_text
            text = timestamp_text(frame[clock])
            numeric = pd.to_numeric(text, errors='coerce')
            present = text.notna() & text.ne('')
            numeric_clock = numeric.notna().sum() >= max(1, present.sum()*.8)
            # A compact calendar date is numeric, but its paired clock text
            # supplies the subsecond timing. Explicit import choices win.
            date_clock = (time_column is None and not coordinate_unit and clock == names.get('date')
                and 'time' in names
                and timestamp_text(frame[names['time']]).str.fullmatch(r'\d{1,3}:\d{2}(?::\d{2}(?:\.\d+)?)?').fillna(False).sum() > len(frame)*.4)
            calendar_pair = date_clock and _compact_calendar_text(frame[clock]) is not None
            if date_clock and numeric_clock and not calendar_pair and text.str.fullmatch(r'\d{8}(?:\.0+)?').fillna(False).any():
                raise ValueError('Cannot interpret calendar Date values consistently as YYYYMMDD. Correct the date cells or choose explicit coordinate settings.')
            if numeric_clock and not calendar_pair:
                x = numeric.to_numpy(dtype=float)
                if not coordinate_unit:
                    declared=frame.attrs.get('column_units',{}).get(clock)
                    label=normalize_clock_heading(clock)
                    if re.search(r'min',label):unit='min'
                    elif re.search(r'millisecond|(?:^|[^a-z])ms(?:$|[^a-z])',label):unit='ms'
                    elif re.search(r'microsecond|(?:^|[^a-z])(?:us|µs)(?:$|[^a-z])',label):unit='us'
                    elif re.search(r'hour|(?:^|[^a-z])(?:h|hr)(?:$|[^a-z])',label):unit='h'
                    elif label=='time':
                        from app_simulation import is_simulation_frame
                        if is_simulation_frame(frame,time_column=clock):unit='min'
                        if len(frame):
                            from app_time_units import MINUTE_FACTORS
                            first=str(frame[clock].iloc[0]).strip().lower()
                            if first in MINUTE_FACTORS:unit=first
                    if declared:unit=declared
            else:
                if time_column is None and 'date' in names and 'time' in names:
                    from app_data import extract_datetime_series
                    parsed=extract_datetime_series(frame,fallback=False);clock_columns.update([names['date'],names['time']])
                else:parsed = _parse_timestamp_column(frame[clock],clock,
                    frame.attrs.get('column_units',{}).get(clock,''),
                    excel=Path(source).suffix.lower() in ('.xls','.xlsx'))
                valid = parsed.dropna()
                if valid.empty:
                    raise ValueError(f'Cannot interpret coordinate column {clock}')
                time_origin=valid.iloc[0].isoformat()
                x = (parsed-valid.iloc[0]).dt.total_seconds().to_numpy();unit='s'
        else:
            x = np.arange(len(frame), dtype=float)
        source_unit=unit
        if kind=='time':
            from app_time_units import minute_factor
            x=x*minute_factor(unit);unit='min'
        good = np.isfinite(x)
        order = np.flatnonzero(good)[np.argsort(x[good], kind='stable')]
        for column_number,col in enumerate(frame.columns):
            checkpoint('Loading '+name+' · '+str(col),column_number,len(frame.columns))
            if col in clock_columns:
                continue
            from app_actuators import interpret_channel
            y = pd.to_numeric(frame[col], errors='coerce').to_numpy(dtype=float)
            detected_unit,unit_source=detect_unit(frame,col)
            from app_data import classify_signal_kind
            state = bool(re.search(r'valve|state|code|stage|switch|bool', str(col), re.I)) or classify_signal_kind(col) in ('control','door_lock','stage')
            if detected_unit and detected_unit.lower() not in ('state','bool','boolean','code','1'):state=False
            channel = Channel(str(col), x[order], y[order], unit=detected_unit,
                              kind='discrete' if state else 'analog', coordinate_unit=unit,
                              coordinate_kind=kind, dataset_id=ds.id, source=str(source),
                              attributes={'coordinate_selection':selection,'coordinate_column':clock,'time_origin':time_origin,'unit_detection':unit_source,'original_coordinate_unit':source_unit,'source_column':str(col), 'source_rows':len(frame), 'projection_rows':len(order)})
            channel=interpret_channel(channel,raw_series=frame[col].iloc[order].to_numpy())
            if not np.isfinite(channel.y).any() and not channel.attributes.get('actuator_binary'):continue
            ids.append(store.add(channel).id)
    return ids
