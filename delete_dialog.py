from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QMessageBox
)
from PyQt6.QtCore import Qt, QThread
from PyQt6.QtGui import QFont
from delete_utils import DeleteWorker

BG_CARD = "#2D2D2D"
GOLD_PRIMARY = "#D4AF37"
TEXT_WHITE = "#FFFFFF"
TEXT_MUTED = "#888888"
BORDER = "#3D3D3D"


class DeleteProgressDialog(QDialog):
    def __init__(self, files, delete_mode, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Deleting Files")
        self.setFixedSize(450, 150)
        self._files = files
        self._delete_mode = delete_mode
        self._setup_ui()
        self._run_delete()

    def _setup_ui(self):
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {BG_CARD};
                border: 1px solid {BORDER};
                border-radius: 8px;
            }}
            QLabel {{
                color: {TEXT_WHITE};
                font-size: 12px;
            }}
            QPushButton {{
                background-color: {GOLD_PRIMARY};
                color: #000000;
                padding: 8px 20px;
                border: none;
                border-radius: 6px;
                font-weight: bold;
                font-size: 12px;
            }}
            QPushButton:hover {{
                background-color: #F4D03F;
            }}
        """)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        mode_text = "Permanently deleting" if self._delete_mode == "permanent" else "Moving to Recycle Bin"
        self.status_label = QLabel(f"{mode_text} {len(self._files)} file(s)...")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        layout.addWidget(self.status_label)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        self.btn_close = QPushButton("Close")
        self.btn_close.clicked.connect(self.accept)
        btn_layout.addWidget(self.btn_close)
        layout.addLayout(btn_layout)

    def _run_delete(self):
        self._thread = QThread(self)
        self._worker = DeleteWorker(self._files, self._delete_mode == "permanent")
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_finished)
        self._worker.finished.connect(self._thread.quit)
        self._worker.error.connect(self._on_error)
        self._thread.start()

    def _on_finished(self, deleted, errors):
        if errors > 0:
            QMessageBox.warning(self, "Delete Complete",
                              f"Deleted: {deleted}\nFailed: {errors}")
        else:
            QMessageBox.information(self, "Delete Complete",
                                  f"All {deleted} file(s) deleted successfully.")
        self.accept()

    def _on_error(self, filepath, error_msg):
        pass
