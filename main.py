import sys
import os
import csv
import ctypes
from datetime import datetime

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QCheckBox, QSlider, QSpinBox, QTableView,
    QProgressBar, QStatusBar, QGroupBox, QComboBox,
    QLineEdit, QHeaderView, QMessageBox, QFileDialog, QTabWidget,
    QAbstractItemView, QSplitter, QFrame, QButtonGroup
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QUrl, QAbstractTableModel, QSize, QSettings
from PyQt6.QtGui import QAction, QKeySequence, QDesktopServices, QFont, QColor, QIcon

from scanner import DriveScanner, FileFound
from table_model import HugefileTableModel
from delete_dialog import DeleteProgressDialog


# ============================================================
# COLOR PALETTE - Black & Gold Theme
# ============================================================
GOLD_PRIMARY     = "#D4AF37"
GOLD_LIGHT       = "#F4D03F"
GOLD_DARK        = "#B8860B"

BG_WINDOW        = "#1A1A1A"
BG_CARD          = "#2D2D2D"
BG_ELEVATED      = "#383838"
BG_INPUT         = "#252525"

TEXT_WHITE       = "#FFFFFF"
TEXT_LIGHT       = "#CCCCCC"
TEXT_MUTED       = "#888888"

SUCCESS          = "#4CAF50"
DANGER           = "#E53935"
WARNING          = "#FF9800"
INFO             = "#2196F3"

BORDER           = "#3D3D3D"
BORDER_GOLD      = "#D4AF37"


def get_drives():
    drives = []
    try:
        import ctypes
        masks = ctypes.windll.kernel32.GetLogicalDrives()
        for letter_ord in range(65, 91):
            if masks & 1:
                drive = f'{chr(letter_ord)}:\\'
                drives.append(drive)
            masks >>= 1
    except:
        for letter in 'CDEFGHIJKLMNOPQRSTUVWXYZ':
            path = f'{letter}\\'
            if os.path.exists(path):
                try:
                    os.listdir(path)
                    drives.append(path)
                except:
                    pass
    return drives


def get_drive_space(drive_path):
    try:
        free_available = ctypes.c_ulonglong(0)
        total_bytes = ctypes.c_ulonglong(0)
        total_free = ctypes.c_ulonglong(0)
        result = ctypes.windll.kernel32.GetDiskFreeSpaceExW(
            drive_path,
            ctypes.byref(free_available),
            ctypes.byref(total_bytes),
            ctypes.byref(total_free)
        )
        if result:
            total_gb = total_bytes.value / (1024 ** 3)
            used_gb = (total_bytes.value - total_free.value) / (1024 ** 3)
            return f"{used_gb:.0f}/{total_gb:.0f} GB"
        return None
    except:
        return None


def format_size(size_bytes):
    if size_bytes >= 1024 ** 4:
        return f"{size_bytes / (1024 ** 4):.2f} TB"
    elif size_bytes >= 1024 ** 3:
        return f"{size_bytes / (1024 ** 3):.2f} GB"
    elif size_bytes >= 1024 ** 2:
        return f"{size_bytes / (1024 ** 2):.2f} MB"
    elif size_bytes >= 1024:
        return f"{size_bytes / 1024:.2f} KB"
    return f"{size_bytes} B"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Hugefile Finder")
        self.setMinimumSize(1100, 750)
        self._drives = get_drives()
        self._scanner = None
        self._delete_mode = "permanent"
        self._setup_icon()
        self._setup_ui()
        self._setup_theme()
        self._load_window_state()

    def _setup_icon(self):
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon.svg")
        if os.path.exists(icon_path):
            self.setWindowIcon(QIcon(icon_path))

    def _load_window_state(self):
        settings = QSettings("HugefileFinder", "HugefileFinder")
        geometry = settings.value("geometry")
        if geometry:
            self.restoreGeometry(geometry)

    def save_window_state(self):
        settings = QSettings("HugefileFinder", "HugefileFinder")
        settings.setValue("geometry", self.saveGeometry())

    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setSpacing(12)
        main_layout.setContentsMargins(16, 16, 16, 16)

        self._setup_scan_panel(main_layout)
        self._setup_filter_panel(main_layout)
        self._setup_table_section(main_layout)
        self._setup_progress_section(main_layout)
        self._setup_status_bar()

    def _setup_scan_panel(self, parent_layout):
        panel = QFrame()
        panel.setObjectName("card")
        layout = QVBoxLayout(panel)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        top_row = QHBoxLayout()
        top_row.setSpacing(16)

        # Left: Drive selection
        drive_group = QGroupBox("Scan Location")
        drive_group.setObjectName("group")
        drive_layout = QVBoxLayout(drive_group)
        drive_layout.setSpacing(6)
        drive_layout.setContentsMargins(8, 8, 8, 8)
        self.drive_checkboxes = []
        self.drive_space_labels = []
        for drive in self._drives:
            cb_hbox = QHBoxLayout()
            cb = QCheckBox(drive)
            cb.setChecked(drive == "C:\\")
            self.drive_checkboxes.append(cb)
            cb_hbox.addWidget(cb)
            space_label = QLabel("")
            space_text = get_drive_space(drive)
            if space_text:
                space_label.setText(f"({space_text})")
                space_label.setObjectName("muted")
            self.drive_space_labels.append(space_label)
            cb_hbox.addWidget(space_label)
            cb_hbox.addStretch()
            drive_layout.addLayout(cb_hbox)
        drive_layout.addStretch()
        top_row.addWidget(drive_group, 1)

        # Right: Scan settings
        settings_group = QGroupBox("Scan Settings")
        settings_group.setObjectName("group")
        settings_layout = QVBoxLayout(settings_group)
        settings_layout.setSpacing(10)
        settings_layout.setContentsMargins(12, 12, 12, 12)

        size_hbox = QHBoxLayout()
        size_hbox.addWidget(QLabel("Min Size:"))
        self.size_spin = QSpinBox()
        self.size_spin.setRange(1, 100)
        self.size_spin.setValue(1)
        self.size_spin.setSuffix(" GB")
        self.size_spin.setObjectName("spinbox")
        self.size_spin.setFixedWidth(100)
        self.size_spin.valueChanged.connect(self._on_spin_changed)
        size_hbox.addWidget(self.size_spin)
        size_hbox.addStretch()
        settings_layout.addLayout(size_hbox)

        self.size_slider = QSlider(Qt.Orientation.Horizontal)
        self.size_slider.setRange(1, 100)
        self.size_slider.setValue(1)
        self.size_slider.setObjectName("slider")
        self.size_slider.valueChanged.connect(self._on_slider_changed)
        settings_layout.addWidget(self.size_slider)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.scan_btn = QPushButton()
        self.scan_btn.setIcon(QIcon(os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon-scan.png")))
        self.scan_btn.setText("Start Scan")
        self.scan_btn.setObjectName("btn-success")
        self.scan_btn.setFixedHeight(36)
        self.scan_btn.clicked.connect(self._start_scan)
        btn_row.addWidget(self.scan_btn)

        self.stop_btn = QPushButton()
        self.stop_btn.setIcon(QIcon(os.path.join(os.path.dirname(os.path.abspath(__file__)), "icon-stop.png")))
        self.stop_btn.setText("Stop")
        self.stop_btn.setObjectName("btn-danger")
        self.stop_btn.setFixedHeight(36)
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self._stop_scan)
        btn_row.addWidget(self.stop_btn)

        settings_layout.addLayout(btn_row)
        settings_layout.addStretch()
        top_row.addWidget(settings_group, 1)

        layout.addLayout(top_row)
        parent_layout.addWidget(panel)

    def _on_slider_changed(self, value):
        self.size_spin.setValue(value)

    def _on_spin_changed(self, value):
        self.size_slider.setValue(value)

    def _setup_filter_panel(self, parent_layout):
        panel = QFrame()
        panel.setObjectName("card")
        layout = QVBoxLayout(panel)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 12, 16, 12)

        # Delete mode row
        mode_row = QHBoxLayout()
        mode_row.setSpacing(8)

        delete_label = QLabel("Delete:")
        delete_label.setObjectName("label")
        mode_row.addWidget(delete_label)

        self.delete_mode_group = QButtonGroup()
        icon_dir = os.path.dirname(os.path.abspath(__file__))

        self.permanent_radio = QPushButton()
        self.permanent_radio.setIcon(QIcon(os.path.join(icon_dir, "icon-delete.png")))
        self.permanent_radio.setIconSize(QSize(18, 18))
        self.permanent_radio.setCheckable(True)
        self.permanent_radio.setFixedSize(32, 32)
        self.permanent_radio.setChecked(True)
        self.permanent_radio.setToolTip("Permanent Delete")
        self.delete_mode_group.addButton(self.permanent_radio)
        self.permanent_radio.clicked.connect(lambda: self._set_delete_mode("permanent"))
        mode_row.addWidget(self.permanent_radio)

        self.recycle_radio = QPushButton()
        self.recycle_radio.setIcon(QIcon(os.path.join(icon_dir, "icon-recycle.png")))
        self.recycle_radio.setIconSize(QSize(18, 18))
        self.recycle_radio.setCheckable(True)
        self.recycle_radio.setFixedSize(32, 32)
        self.recycle_radio.setToolTip("Recycle Bin")
        self.delete_mode_group.addButton(self.recycle_radio)
        self.recycle_radio.clicked.connect(lambda: self._set_delete_mode("recycle"))
        mode_row.addWidget(self.recycle_radio)

        mode_row.addStretch()
        layout.addLayout(mode_row)

        # Action buttons row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.delete_btn = QPushButton()
        self.delete_btn.setIcon(QIcon(os.path.join(icon_dir, "icon-delete.png")))
        self.delete_btn.setText("Delete Selected")
        self.delete_btn.setObjectName("btn-danger")
        self.delete_btn.clicked.connect(self._delete_selected)
        self.delete_btn.setEnabled(False)
        btn_row.addWidget(self.delete_btn)

        self.open_dir_btn = QPushButton()
        self.open_dir_btn.setIcon(QIcon(os.path.join(icon_dir, "icon-folder.png")))
        self.open_dir_btn.setText("Open Folder")
        self.open_dir_btn.setObjectName("btn-secondary")
        self.open_dir_btn.clicked.connect(self._open_selected_directory)
        self.open_dir_btn.setEnabled(False)
        btn_row.addWidget(self.open_dir_btn)

        self.export_btn = QPushButton()
        self.export_btn.setIcon(QIcon(os.path.join(icon_dir, "icon-export.png")))
        self.export_btn.setText("Export CSV")
        self.export_btn.setObjectName("btn-secondary")
        self.export_btn.clicked.connect(self._export_csv)
        self.export_btn.setEnabled(False)
        btn_row.addWidget(self.export_btn)

        btn_row.addStretch()
        layout.addLayout(btn_row)

        parent_layout.addWidget(panel)

    def _set_delete_mode(self, mode):
        self._delete_mode = mode
        self._apply_delete_mode_style()

    def _apply_delete_mode_style(self):
        if self._delete_mode == "permanent":
            self.permanent_radio.setStyleSheet(f"""
                QPushButton {{
                    background-color: {DANGER};
                    border: 2px solid {DANGER};
                    border-radius: 6px;
                }}
                QPushButton:hover {{
                    background-color: #C62828;
                }}
            """)
            self.recycle_radio.setStyleSheet(f"""
                QPushButton {{
                    background-color: transparent;
                    border: 2px solid {BORDER};
                    border-radius: 6px;
                }}
                QPushButton:hover {{
                    border-color: {BORDER_GOLD};
                }}
            """)
        else:
            self.recycle_radio.setStyleSheet(f"""
                QPushButton {{
                    background-color: {WARNING};
                    border: 2px solid {WARNING};
                    border-radius: 6px;
                }}
                QPushButton:hover {{
                    background-color: #F57C00;
                }}
            """)
            self.permanent_radio.setStyleSheet(f"""
                QPushButton {{
                    background-color: transparent;
                    border: 2px solid {BORDER};
                    border-radius: 6px;
                }}
                QPushButton:hover {{
                    border-color: {BORDER_GOLD};
                }}
            """)

    def _setup_table_section(self, parent_layout):
        self.table = QTableView()
        self.table_model = HugefileTableModel()
        self.table.setModel(self.table_model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setAlternatingRowColors(True)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Interactive)
        header.resizeSection(0, 300)
        header.resizeSection(1, 120)
        header.resizeSection(3, 100)
        header.resizeSection(4, 140)
        header.setSortIndicator(1, Qt.SortOrder.DescendingOrder)
        self.table.sortByColumn(1, Qt.SortOrder.DescendingOrder)
        self.table.verticalHeader().setVisible(False)
        self.table.setShowGrid(False)
        self.table.doubleClicked.connect(self._on_table_double_clicked)
        self.table.selectionModel().selectionChanged.connect(self._on_selection_changed)

        parent_layout.addWidget(self.table, 1)

    def _setup_progress_section(self, parent_layout):
        progress_container = QWidget()
        progress_container.setObjectName("progress-container")
        progress_layout = QVBoxLayout(progress_container)
        progress_layout.setContentsMargins(0, 0, 0, 0)
        progress_layout.setSpacing(4)

        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("progressbar")
        self.progress_bar.setFixedHeight(4)
        self.progress_bar.setValue(0)
        progress_layout.addWidget(self.progress_bar)

        parent_layout.addWidget(progress_container)

    def _setup_status_bar(self):
        self.status_bar = QStatusBar()
        self.status_bar.setObjectName("statusbar")
        self.setStatusBar(self.status_bar)
        self.file_count_label = QLabel("Files: 0")
        self.file_count_label.setObjectName("muted")
        self.total_size_label = QLabel("Total: 0 B")
        self.total_size_label.setObjectName("muted")
        self.scan_time_label = QLabel("Time: 0s")
        self.scan_time_label.setObjectName("muted")
        self.status_bar.addPermanentWidget(self.file_count_label)
        self.status_bar.addPermanentWidget(self.total_size_label)
        self.status_bar.addPermanentWidget(self.scan_time_label)
        self.status_bar.showMessage("Ready")

    def _start_scan(self):
        selected_drives = [cb.text() for cb in self.drive_checkboxes if cb.isChecked()]
        if not selected_drives:
            QMessageBox.warning(self, "No Drives Selected", "Please select at least one drive to scan.")
            return

        min_size = self.size_spin.value()
        self.table_model.clear()
        self.progress_bar.setValue(0)
        self.scan_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.delete_btn.setEnabled(False)
        self.open_dir_btn.setEnabled(False)
        self.export_btn.setEnabled(False)
        self.status_bar.showMessage("Scanning...")

        self._scanner = DriveScanner(selected_drives, min_size)
        self._scanner.file_found.connect(self._on_file_found)
        self._scanner.progress_updated.connect(self._on_progress)
        self._scanner.scan_finished.connect(self._on_scan_finished)
        self._scanner.start()

    def _stop_scan(self):
        if self._scanner:
            self._scanner.stop()

    def _on_file_found(self, file_obj):
        self.table_model.add_file(file_obj)

    def _on_progress(self, value, message):
        self.progress_bar.setValue(value)
        self.status_bar.showMessage(message)

    def _on_scan_finished(self, count, scan_time):
        self.scan_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.delete_btn.setEnabled(count > 0)
        self.open_dir_btn.setEnabled(count > 0)
        self.export_btn.setEnabled(count > 0)
        self.progress_bar.setValue(100)
        total = format_size(self.table_model.total_size())
        self.status_bar.showMessage(f"Found {count:,} files totaling {total} in {scan_time:.1f}s")
        self.file_count_label.setText(f"Files: {count:,}")
        self.total_size_label.setText(f"Total: {total}")
        self.scan_time_label.setText(f"Time: {scan_time:.1f}s")

        self._update_group_tab()

    def _update_group_tab(self):
        pass

    def _update_counts(self):
        count = self.table_model.file_count()
        total = format_size(self.table_model.total_size())
        self.file_count_label.setText(f"Files: {count:,}")
        self.total_size_label.setText(f"Total: {total}")

    def _on_selection_changed(self):
        selected = self.table.selectionModel().selectedRows()
        self.delete_btn.setEnabled(len(selected) > 0)
        self.open_dir_btn.setEnabled(len(selected) > 0)

    def _delete_selected(self):
        selected = self.table.selectionModel().selectedRows()
        files = self.table_model.get_selected_files(selected)
        if not files:
            return

        mode = "permanent" if self._delete_mode == "permanent" else "recycle"
        msg = "This will permanently delete" if mode == "permanent" else "This will move to Recycle Bin"
        reply = QMessageBox.question(self, "Confirm Delete",
                                   f"{msg} {len(files)} file(s)?",
                                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.No:
            return

        dialog = DeleteProgressDialog(files, mode, self)
        dialog.exec()

    def _open_selected_directory(self):
        selected = self.table.selectionModel().selectedRows()
        files = self.table_model.get_selected_files(selected)
        if not files:
            return
        dir_path = os.path.dirname(files[0].path)
        QDesktopServices.openUrl(QUrl.fromLocalFile(dir_path))

    def _on_table_double_clicked(self, index):
        file_obj = self.table_model.get_file(index)
        if file_obj:
            dir_path = os.path.dirname(file_obj.path)
            QDesktopServices.openUrl(QUrl.fromLocalFile(dir_path))

    def _export_csv(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "Export CSV",
                                                  f"hugefile_scan_{datetime.now():%Y%m%d_%H%M%S}.csv",
                                                  "CSV Files (*.csv)")
        if not file_path:
            return

        with open(file_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(["Path", "Size (bytes)", "Size (formatted)", "Modified"])
            for i in range(self.table_model.rowCount()):
                file_obj = self.table_model.get_file(self.table_model.index(i, 0))
                if file_obj:
                    writer.writerow([
                        file_obj.path,
                        file_obj.size,
                        format_size(file_obj.size),
                        datetime.fromtimestamp(file_obj.mtime).strftime("%Y-%m-%d %H:%M")
                    ])
        QMessageBox.information(self, "Export Complete", f"Exported to:\n{file_path}")

    def _setup_theme(self):
        self.setStyleSheet(f"""
            QMainWindow {{
                background-color: {BG_WINDOW};
            }}
            QFrame#card {{
                background-color: {BG_CARD};
                border-radius: 8px;
                border: 1px solid {BORDER};
            }}
            QGroupBox#group {{
                font-weight: semibold;
                font-size: 13px;
                color: {TEXT_WHITE};
                border: 1px solid {BORDER};
                border-radius: 6px;
                margin-top: 8px;
                padding-top: 12px;
                background-color: transparent;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
                color: {GOLD_PRIMARY};
            }}
            QPushButton {{
                background-color: {BG_ELEVATED};
                color: {TEXT_WHITE};
                padding: 8px 16px;
                border: 1px solid {BORDER};
                border-radius: 6px;
                font-size: 12px;
                font-weight: semibold;
            }}
            QPushButton:hover {{
                background-color: #454545;
                border-color: {BORDER_GOLD};
            }}
            QPushButton:disabled {{
                background-color: #2A2A2A;
                color: {TEXT_MUTED};
                border-color: {BORDER};
            }}
            QPushButton#btn-success {{
                background-color: {SUCCESS};
                border: 1px solid {SUCCESS};
                font-weight: bold;
            }}
            QPushButton#btn-success:hover {{
                background-color: #43A047;
            }}
            QPushButton#btn-danger {{
                background-color: {DANGER};
                border: 1px solid {DANGER};
                font-weight: bold;
            }}
            QPushButton#btn-danger:hover {{
                background-color: #C62828;
            }}
            QPushButton#btn-secondary {{
                background-color: {BG_ELEVATED};
                border: 1px solid {BORDER};
                color: {TEXT_WHITE};
                font-weight: semibold;
            }}
            QPushButton#btn-secondary:hover {{
                background-color: #454545;
                border-color: {BORDER_GOLD};
            }}
            QCheckBox {{
                font-size: 12px;
                color: {TEXT_WHITE};
                spacing: 8px;
            }}
            QCheckBox::indicator {{
                width: 16px;
                height: 16px;
                border: 1px solid {BORDER};
                border-radius: 4px;
                background-color: {BG_INPUT};
            }}
            QCheckBox::indicator:checked {{
                background-color: {GOLD_PRIMARY};
                border-color: {GOLD_PRIMARY};
            }}
            QTableView {{
                background-color: {BG_INPUT};
                border: 1px solid {BORDER};
                border-radius: 6px;
                font-size: 12px;
                color: {TEXT_WHITE};
                gridline-color: {BORDER};
            }}
            QTableView::item {{
                padding: 6px 8px;
                color: {TEXT_WHITE};
            }}
            QTableView::item:selected {{
                background-color: {GOLD_PRIMARY};
                color: #000000;
            }}
            QHeaderView::section {{
                background-color: {BG_ELEVATED};
                padding: 8px;
                border: none;
                border-bottom: 2px solid {GOLD_PRIMARY};
                font-weight: bold;
                font-size: 12px;
                color: {GOLD_PRIMARY};
            }}
            QSpinBox#spinbox {{
                padding: 6px 10px;
                border: 1px solid {BORDER};
                border-radius: 6px;
                font-size: 12px;
                background-color: {BG_INPUT};
                color: {TEXT_WHITE};
            }}
            QSlider#slider {{
                color: {GOLD_PRIMARY};
            }}
            QSlider::groove:horizontal {{
                height: 6px;
                background: {BG_ELEVATED};
                border-radius: 3px;
            }}
            QSlider::handle:horizontal {{
                background: {GOLD_PRIMARY};
                width: 18px;
                height: 18px;
                margin: -6px 0;
                border-radius: 9px;
            }}
            QSlider::handle:horizontal:hover {{
                background: {GOLD_LIGHT};
            }}
            QProgressBar#progressbar {{
                border: none;
                background-color: {BG_ELEVATED};
                border-radius: 2px;
                text-align: center;
                color: transparent;
            }}
            QProgressBar::chunk {{
                background-color: {GOLD_PRIMARY};
                border-radius: 2px;
            }}
            QStatusBar#statusbar {{
                background-color: {BG_CARD};
                border-top: 1px solid {BORDER};
                font-size: 11px;
                color: {TEXT_MUTED};
            }}
            QLabel#label {{
                color: {TEXT_LIGHT};
                font-size: 12px;
                font-weight: semibold;
            }}
            QLabel#muted {{
                color: {TEXT_MUTED};
                font-size: 11px;
            }}
        """)

    def closeEvent(self, event):
        self.save_window_state()
        super().closeEvent(event)


class HugefileGroupModel(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = []

    def add_row(self, ext, count):
        self._rows.append((ext, count))

    def clear(self):
        self.beginResetModel()
        self._rows.clear()
        self.endResetModel()

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return ["Extension", "File Count"] if section < 2 else None
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        row = index.row()
        col = index.column()
        if row >= len(self._rows):
            return None
        ext, count = self._rows[row]
        if role == Qt.ItemDataRole.DisplayRole:
            if col == 0:
                return ext
            elif col == 1:
                return f"{count:,}"
        elif role == Qt.ItemDataRole.TextAlignmentRole:
            return Qt.AlignmentFlag.AlignCenter
        return None

    def rowCount(self, parent=None):
        return len(self._rows)

    def columnCount(self, parent=None):
        return 2


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
