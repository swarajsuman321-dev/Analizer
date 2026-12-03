"""Review unrecognized clocks before an ordinary file import reaches a workspace."""
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from PySide6 import QtCore, QtWidgets

from app_adaptive_ui import ContentDialog
from app_channel_store import ChannelStore
from app_compact_forms import ElidedComboBox
from app_data import timestamp_text
from app_ingestion import ingest_table
from app_time_units import MINUTE_FACTORS
from app_unit_detection import detect_unit, projection_frame


TIME_UNITS = [('Seconds (s)', 's'), ('Milliseconds (ms)', 'ms'),
              ('Microseconds (µs)', 'us'), ('Minutes (min)', 'min'), ('Hours (h)', 'h')]


@dataclass(frozen=True)
class CoordinateChoice:
    column: object = None
    unit: str | None = None
    force_sample: bool = False


def numeric_clock(values):
    """Include sparse numeric text; missing rows cannot supply a time unit."""
    text = timestamp_text(values)
    present = text.notna() & text.ne('')
    numeric = pd.to_numeric(text, errors='coerce')
    return (pd.api.types.is_numeric_dtype(values.dtype)
            or (present.any() and numeric.notna().sum() >= present.sum() * .8))


def automatic_sample_datasets(store):
    """Only new automatic fallbacks need review; historical sample data stays intact."""
    grouped = {}
    for channel in store.channels.values():
        grouped.setdefault(channel.dataset_id, []).append(channel)
    return [dataset for dataset in store.datasets.values()
            if Path(dataset.source).suffix.lower() != '.tdms'
            and grouped.get(dataset.id)
            and all(channel.coordinate_kind == 'sample'
                    and channel.attributes.get('coordinate_selection') == 'automatic'
                    and channel.attributes.get('format') != 'TDMS'
                    for channel in grouped[dataset.id])]


class CoordinateImportDialog(ContentDialog):
    def __init__(self, dataset, parent=None):
        super().__init__(parent)
        self.setWindowTitle('Choose recording time')
        self.dataset = dataset
        self.columns = list(dataset.frame.columns)
        # Only the small preview is examined on the GUI thread. The chosen
        # column is parsed and checked against the complete table by the worker.
        self.preview = projection_frame(dataset.frame.head(256))
        layout = QtWidgets.QVBoxLayout(self)
        name = f'{Path(dataset.source).name} · {dataset.name}'
        message = QtWidgets.QLabel(
            f'No time column was recognized in {name}. '
            'Choose the column that records time, or keep sample numbers.')
        message.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        message.setWordWrap(True)
        message.setMaximumWidth(420)
        layout.addWidget(message)
        form = QtWidgets.QFormLayout()
        self.coordinate = ElidedComboBox(self)
        self.coordinate.setAccessibleName('Coordinate')
        self.coordinate.addItem('Choose a time column…')
        for column in self.columns:
            self.coordinate.addItem(str(column))
        self.coordinate.addItem('Keep sample numbers')
        self.unit = ElidedComboBox(self)
        self.unit.setAccessibleName('Time unit')
        self.unit.addItem('Choose the recorded unit…')
        for label, unit in TIME_UNITS:
            self.unit.addItem(label, unit)
        form.addRow('&Coordinate', self.coordinate)
        form.addRow('Time &unit', self.unit)
        layout.addLayout(form)
        self.note = QtWidgets.QLabel()
        self.note.setWordWrap(True)
        self.note.setMaximumWidth(420)
        layout.addWidget(self.note)
        buttons = QtWidgets.QDialogButtonBox()
        self.continue_button = buttons.addButton('Continue', QtWidgets.QDialogButtonBox.ButtonRole.AcceptRole)
        buttons.addButton('Cancel import', QtWidgets.QDialogButtonBox.ButtonRole.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.coordinate.currentIndexChanged.connect(self._coordinate_changed)
        self.unit.currentIndexChanged.connect(self._validate)
        self._coordinate_changed()

    def _coordinate_changed(self, *_):
        index = self.coordinate.currentIndex()
        self.numeric = False
        self.unit.setCurrentIndex(0)
        if index == len(self.columns) + 1:
            self.note.setText('Samples have no elapsed-time unit. No sampling interval will be assumed.')
        elif index > 0:
            column = self.columns[index - 1]
            values = self.preview[column]
            self.numeric = numeric_clock(values)
            if self.numeric:
                self.note.setText('Choose the unit used by the recorded numbers.')
                declared, origin = detect_unit(self.preview, column)
                factor = MINUTE_FACTORS.get(declared.strip().lower())
                if origin in ('declared', 'suffix') and factor is not None:
                    for _, unit in TIME_UNITS:
                        if MINUTE_FACTORS[unit] == factor:
                            self.unit.setCurrentIndex(self.unit.findData(unit))
                            break
            else:
                self.note.setText('Timestamp text will be parsed as recorded. '
                                  'For numeric values, choose their recorded unit.')
        else:
            self.note.setText('Choose a recorded time column, or keep sample numbers.')
        # A blank or textual preview may precede later numeric rows. Keep an
        # explicit unit available without scanning the full table on the GUI.
        self.unit.setEnabled(0 < index <= len(self.columns))
        self._validate()

    def _validate(self, *_):
        self.continue_button.setEnabled(
            self.coordinate.currentIndex() > 0 and (not self.numeric or self.unit.currentIndex() > 0))

    def choice(self):
        if not self.continue_button.isEnabled():
            raise ValueError('Choose a coordinate and its recorded time unit before continuing.')
        index = self.coordinate.currentIndex()
        if index == len(self.columns) + 1:
            return CoordinateChoice(force_sample=True)
        return CoordinateChoice(self.columns[index - 1], self.unit.currentData())


def reproject_import(store, choices):
    """Build a complete staged result without rereading files or changing the input."""
    from app_operation_context import checkpoint
    result = ChannelStore()
    grouped = {}
    for channel in store.channels.values():
        grouped.setdefault(channel.dataset_id, []).append(channel)
    with result.batch():
        for dataset in store.datasets.values():
            checkpoint('Applying recording time · ' + dataset.name)
            if dataset.id not in choices:
                result.datasets[dataset.id] = dataset
                for channel in grouped.get(dataset.id, []):
                    result.add(channel)
                continue
            choice = choices[dataset.id]
            if not choice.force_sample and choice.unit is None:
                values = dataset.frame[choice.column]
                if len(dataset.frame) and projection_frame(dataset.frame.head(1)).empty:
                    values = values.iloc[1:]
                if numeric_clock(values):
                    raise ValueError(f'Choose the recorded numeric time unit for {dataset.name} · {choice.column}. '
                                     'No sampling interval was assumed. Import the files again with a time unit.')
            ids = ingest_table(result, dataset.name, dataset.frame, dataset.source,
                               choice.column, choice.unit, force_sample=choice.force_sample)
            if not ids:
                raise ValueError(f'No measurement channels remain in {dataset.name}. Choose a different time column.')
        for channel in store.channels.values():
            if channel.dataset_id not in store.datasets:
                result.add(channel)
        checkpoint()
    return result


def review_import_coordinates(window, store, on_ready):
    """Return whether review owns this staged batch, including cancellation."""
    pending = automatic_sample_datasets(store)
    if not pending:
        return False
    choices = {}
    for dataset in pending:
        dialog = CoordinateImportDialog(dataset, window)
        try:
            if dialog.exec() != QtWidgets.QDialog.DialogCode.Accepted:
                window.statusBar().showMessage('Import cancelled; workspace unchanged.')
                return True
            choices[dataset.id] = dialog.choice()
        finally:
            dialog.deleteLater()
    window.background(lambda: reproject_import(store, choices), on_ready, title='Applying recording time')
    return True
