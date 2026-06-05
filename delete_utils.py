import os
import shutil
from PyQt6.QtCore import QObject, pyqtSignal


class DeleteWorker(QObject):
    deleted = pyqtSignal(str)
    error = pyqtSignal(str, str)
    finished = pyqtSignal(int, int)

    def __init__(self, files, permanent, parent=None):
        super().__init__(parent)
        self._files = files
        self._permanent = permanent
        self._deleted_count = 0
        self._error_count = 0

    def run(self):
        try:
            from send2trash import send2trash
        except ImportError:
            send2trash = None

        for file_obj in self._files:
            filepath = file_obj.path
            try:
                if self._permanent:
                    os.remove(filepath)
                else:
                    if send2trash:
                        send2trash(filepath)
                    else:
                        shutil.move(filepath, shutil.get_cache_dir() + os.sep + os.path.basename(filepath))
                self.deleted.emit(filepath)
                self._deleted_count += 1
            except Exception as e:
                self.error.emit(filepath, str(e))
                self._error_count += 1

        self.finished.emit(self._deleted_count, self._error_count)
