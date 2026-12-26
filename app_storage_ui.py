"""Small startup chooser for application data, after Windows permits runtime load."""
from pathlib import Path
from PySide6 import QtCore, QtWidgets


def choose_data_directory(suggested, problem=''):
    dialog = QtWidgets.QDialog()
    dialog.setWindowTitle('Choose Analyzer data folder')
    dialog.setMinimumWidth(600)
    layout = QtWidgets.QVBoxLayout(dialog)
    explanation = QtWidgets.QLabel(
        'Choose a dedicated folder permitted by your organization for temporary analysis files, '
        'settings, logs, caches and output. The default is AnalyzerData beside the application. '
        'Your application files stay in their existing location.')
    explanation.setWordWrap(True)
    layout.addWidget(explanation)
    if problem:
        warning = QtWidgets.QLabel('The previous location could not be used:\n' + problem)
        warning.setWordWrap(True)
        warning.setTextFormat(QtCore.Qt.TextFormat.PlainText)
        layout.addWidget(warning)
    row = QtWidgets.QHBoxLayout()
    field = QtWidgets.QLineEdit(str(suggested))
    field.setAccessibleName('Analyzer data folder')
    browse = QtWidgets.QPushButton('Browse…')
    row.addWidget(field, 1)
    row.addWidget(browse)
    layout.addLayout(row)

    def select():
        path = QtWidgets.QFileDialog.getExistingDirectory(dialog, 'Select an approved data folder', field.text())
        if path:
            field.setText(path)

    browse.clicked.connect(select)
    note = QtWidgets.QLabel(
        'For a custom location, select the same folder on future launches to reuse its settings. '
        'IT can put --data-dir followed by that path in the application shortcut. '
        'No Windows security setting is changed.')
    note.setWordWrap(True)
    layout.addWidget(note)
    buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.StandardButton.Ok |
                                        QtWidgets.QDialogButtonBox.StandardButton.Cancel)
    buttons.button(QtWidgets.QDialogButtonBox.StandardButton.Ok).setText('Use this folder')
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    return Path(field.text()) if dialog.exec() == QtWidgets.QDialog.DialogCode.Accepted else None
