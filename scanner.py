import os
import time
from PyQt6.QtCore import QThread, pyqtSignal


class FileFound:
    __slots__ = ('path', 'size', 'mtime')

    def __init__(self, path, size, mtime):
        self.path = path
        self.size = size
        self.mtime = mtime


class DriveScanner(QThread):
    file_found = pyqtSignal(object)
    progress_updated = pyqtSignal(int, str)
    scan_finished = pyqtSignal(int, int)

    def __init__(self, drives, min_size, parent=None):
        super().__init__(parent)
        self.drives = drives
        self.min_size = min_size
        self._stop = False
        self._file_count = 0
        self._scan_time = 0

    def stop(self):
        self._stop = True

    def run(self):
        start_time = time.time()
        total_files = 0
        found_files = []

        for drive in self.drives:
            if self._stop:
                break
            drive_found = self._scan_drive(drive, found_files)
            total_files += drive_found

        self._scan_time = time.time() - start_time
        self.scan_finished.emit(len(found_files), self._scan_time)

    def _scan_drive(self, drive, found_files):
        count = 0
        min_bytes = self.min_size * 1024 * 1024 * 1024

        try:
            for dirpath, dirnames, filenames in os.walk(drive):
                if self._stop:
                    break

                progress = int(100 * count / 1000000) if count < 1000000 else 100
                self.progress_updated.emit(min(progress, 100), f"Scanning {dirpath}... ({count:,} files checked)")

                for filename in filenames:
                    if self._stop:
                        break

                    filepath = os.path.join(dirpath, filename)
                    try:
                        stat = os.stat(filepath)
                        if stat.st_size >= min_bytes:
                            found_files.append(FileFound(
                                path=filepath,
                                size=stat.st_size,
                                mtime=stat.st_mtime
                            ))
                            self.file_found.emit(found_files[-1])
                            self._file_count += 1
                    except (PermissionError, OSError):
                        pass

                    count += 1
        except (PermissionError, OSError):
            pass

        return count
