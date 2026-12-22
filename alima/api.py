import os
import subprocess
import webview

from .config import Config
from .auth_service import AuthService, MARKETPLACES
from .library_service import LibraryService
from .download_db import DownloadDB
from .download_service import DownloadService


class Api:
    def __init__(self):
        self.config = Config()
        self.download_db = DownloadDB()
        self.download_db.migrate_from_json(self.config.DOWNLOADED_FILE)
        self.download_db.validate_files()
        self.auth_service = AuthService(self.config)
        self.library_service = LibraryService(self.config)
        self.download_service = DownloadService(self.config, self.download_db)
        self._window = None

    def set_window(self, window):
        self._window = window

    # --- Auth ---

    def get_auth_state(self):
        return self.auth_service.get_auth_state()

    def get_marketplaces(self):
        return MARKETPLACES

    def get_login_url(self, marketplace):
        return self.auth_service.get_login_url(marketplace)

    def complete_login(self, redirect_url):
        return self.auth_service.complete_login(redirect_url)

    def logout(self):
        result = self.auth_service.logout()
        self.library_service._books = []
        return result

    # --- Library ---

    def get_library(self):
        return self.library_service.get_library()

    def refresh_library(self):
        self.download_db.validate_files()
        return self.library_service.refresh_library(self.auth_service)

    # --- Downloads ---

    def download_book(self, asin):
        books = self.library_service._books
        book_info = next((b for b in books if b.get("asin") == asin), None)
        if not book_info:
            return {"queued": False, "error": "Book not found in library"}
        return self.download_service.queue_book(asin, book_info, self.auth_service)

    def download_all(self):
        books = self.library_service._books
        return self.download_service.queue_all(books, self.auth_service)

    def get_download_statuses(self):
        return self.download_service.get_statuses()

    def cancel_download(self, asin):
        return self.download_service.cancel_download(asin)

    def cancel_all_downloads(self):
        return self.download_service.cancel_all()

    # --- Settings ---

    def get_settings(self):
        return {
            "download_path": self.config.download_path,
            "marketplace": self.config.marketplace,
            "concurrent_downloads": self.config.concurrent_downloads,
        }

    def set_concurrent_downloads(self, count):
        self.config.concurrent_downloads = count
        return {"concurrent_downloads": self.config.concurrent_downloads}

    def set_download_path(self, path=None):
        if path is None and self._window:
            result = self._window.create_file_dialog(
                webview.FOLDER_DIALOG,
                directory=self.config.download_path,
            )
            if result and len(result) > 0:
                path = result[0]
            else:
                return {"cancelled": True}

        if path:
            self.config.download_path = path
            return {"path": path}
        return {"cancelled": True}

    # --- Utilities ---

    def reveal_file(self, path):
        if os.path.exists(path):
            subprocess.run(["open", "-R", path])

    def open_download_folder(self):
        path = self.config.download_path
        os.makedirs(path, exist_ok=True)
        subprocess.run(["open", path])
