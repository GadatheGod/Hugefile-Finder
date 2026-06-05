import os
import time
from PyQt6.QtCore import QAbstractTableModel, Qt, QModelIndex


GOLD_PRIMARY = "#D4AF37"
GOLD_LIGHT = "#F4D03F"
DARK_RED = "#E53935"
DARK_YELLOW = "#FF9800"


class HugefileTableModel(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._all_files = []
        self._files = []
        self._sort_column = 1
        self._sort_order = Qt.SortOrder.DescendingOrder
        self._filter_text = ""
        self._extension_filter = None

    def add_file(self, file_obj):
        self._all_files.append(file_obj)
        self._apply_filter()

    def clear(self):
        self.beginResetModel()
        self._all_files.clear()
        self._files.clear()
        self.endResetModel()

    def set_filter(self, text, extension=None):
        self._filter_text = text.lower() if text else ""
        self._extension_filter = extension
        self._apply_filter()

    def _apply_filter(self):
        self.beginResetModel()
        self._files = self._all_files
        if self._filter_text or self._extension_filter:
            self._files = [
                f for f in self._all_files
                if self._matches_filter(f)
            ]
        self._files.sort(
            key=lambda f: (self._sort_key(f, self._sort_column), f.path),
            reverse=(self._sort_order == Qt.SortOrder.DescendingOrder)
        )
        self.endResetModel()

    def _matches_filter(self, file_obj):
        name = os.path.basename(file_obj.path).lower()
        path = file_obj.path.lower()
        _, ext = os.path.splitext(file_obj.path)
        ext_upper = ext.upper()

        if self._extension_filter and ext_upper != self._extension_filter:
            return False
        if self._filter_text:
            if self._filter_text not in name and self._filter_text not in path:
                return False
        return True

    def get_file(self, index):
        if 0 <= index.row() < len(self._files):
            return self._files[index.row()]
        return None

    def get_selected_files(self, indexes):
        return [self._files[i.row()] for i in indexes if i.row() < len(self._files)]

    def file_count(self):
        return len(self._files)

    def total_size(self):
        return sum(f.size for f in self._files)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            headers = ["Name", "Size (MB)", "Directory", "Extension", "Modified"]
            return headers[section]
        return super().headerData(section, orientation, role)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None

        file_obj = self._files[index.row()]
        if file_obj is None:
            return None

        if role == Qt.ItemDataRole.DisplayRole:
            if index.column() == 0:
                return os.path.basename(file_obj.path)
            elif index.column() == 1:
                return self._format_size(file_obj.size)
            elif index.column() == 2:
                return os.path.dirname(file_obj.path)
            elif index.column() == 3:
                _, ext = os.path.splitext(file_obj.path)
                return ext.upper() if ext else "N/A"
            elif index.column() == 4:
                return time.strftime("%Y-%m-%d %H:%M", time.localtime(file_obj.mtime))

        elif role == Qt.ItemDataRole.TextAlignmentRole:
            if index.column() == 1:
                return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            return Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter

        elif role == Qt.ItemDataRole.ForegroundRole and index.column() == 1:
            size_mb = file_obj.size / (1024 * 1024)
            if size_mb >= 10240:
                from PyQt6.QtGui import QColor
                return QColor(DARK_RED)
            elif size_mb >= 1024:
                from PyQt6.QtGui import QColor
                return QColor(DARK_YELLOW)
            elif size_mb >= 100:
                from PyQt6.QtGui import QColor
                return QColor(GOLD_LIGHT)

        return None

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0
        return len(self._files)

    def columnCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0
        return 5

    def sort(self, column, order=Qt.SortOrder.AscendingOrder):
        self.layoutAboutToBeChanged.emit()
        self._sort_column = column
        self._sort_order = order
        self._files.sort(
            key=lambda f: (self._sort_key(f, column), f.path),
            reverse=(order == Qt.SortOrder.DescendingOrder)
        )
        self.layoutChanged.emit()

    def _sort_key(self, file_obj, column):
        if column == 0:
            return os.path.basename(file_obj.path).lower()
        elif column == 1:
            return file_obj.size
        elif column == 2:
            return os.path.dirname(file_obj.path).lower()
        elif column == 3:
            _, ext = os.path.splitext(file_obj.path)
            return ext.upper()
        elif column == 4:
            return file_obj.mtime
        return 0

    def _format_size(self, size_bytes):
        if size_bytes >= 1024 ** 3:
            return f"{size_bytes / (1024 ** 3):.2f} GB"
        elif size_bytes >= 1024 ** 2:
            return f"{size_bytes / (1024 ** 2):.2f} MB"
        elif size_bytes >= 1024:
            return f"{size_bytes / 1024:.2f} KB"
        return f"{size_bytes} B"

    def get_extension_groups(self):
        groups = {}
        for f in self._all_files:
            _, ext = os.path.splitext(f.path)
            ext_upper = ext.upper() if ext else "(no extension)"
            if len(ext_upper) > 4:
                group = "Other"
            else:
                group = ext_upper
            if group not in groups:
                groups[group] = 0
            groups[group] += 1
        return dict(sorted(groups.items(), key=lambda x: x[1], reverse=True))
