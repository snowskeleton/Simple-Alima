import json
import os
from pathlib import Path


class Config:
    APP_DIR = Path.home() / "Library" / "Application Support" / "Alima"
    SETTINGS_FILE = APP_DIR / "settings.json"
    AUTH_FILE = APP_DIR / "audible_auth.json"
    LIBRARY_CACHE_FILE = APP_DIR / "library_cache.json"
    DOWNLOADED_FILE = APP_DIR / "downloaded.json"  # legacy, used for migration
    TEMP_DIR = APP_DIR / "tmp"

    DEFAULT_DOWNLOAD_PATH = str(Path.home() / "Audiobooks")
    DEFAULT_CONCURRENT_DOWNLOADS = max(1, (os.cpu_count() or 4) - 2)

    def __init__(self):
        self.APP_DIR.mkdir(parents=True, exist_ok=True)
        self.TEMP_DIR.mkdir(parents=True, exist_ok=True)
        self._settings = self._load_json(self.SETTINGS_FILE, {})

    def _load_json(self, path, default):
        if path.exists():
            try:
                with open(path, "r") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass
        return default

    def _save_json(self, path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump(data, f, indent=2)

    @property
    def download_path(self):
        return self._settings.get("download_path", self.DEFAULT_DOWNLOAD_PATH)

    @download_path.setter
    def download_path(self, value):
        self._settings["download_path"] = value
        self._save_json(self.SETTINGS_FILE, self._settings)

    @property
    def marketplace(self):
        return self._settings.get("marketplace", "us")

    @marketplace.setter
    def marketplace(self, value):
        self._settings["marketplace"] = value
        self._save_json(self.SETTINGS_FILE, self._settings)

    @property
    def concurrent_downloads(self):
        return self._settings.get("concurrent_downloads", self.DEFAULT_CONCURRENT_DOWNLOADS)

    @concurrent_downloads.setter
    def concurrent_downloads(self, value):
        self._settings["concurrent_downloads"] = max(1, min(16, int(value)))
        self._save_json(self.SETTINGS_FILE, self._settings)

    def save_library_cache(self, books):
        from datetime import datetime
        data = {"items": books, "cached_at": datetime.now().isoformat()}
        self._save_json(self.LIBRARY_CACHE_FILE, data)

    def load_library_cache(self):
        data = self._load_json(self.LIBRARY_CACHE_FILE, {})
        return data.get("items", []), data.get("cached_at")

    @property
    def has_auth(self):
        return self.AUTH_FILE.exists()

    def clear_auth(self):
        if self.AUTH_FILE.exists():
            self.AUTH_FILE.unlink()

    def clear_all(self):
        for f in [self.SETTINGS_FILE, self.AUTH_FILE,
                  self.LIBRARY_CACHE_FILE, self.DOWNLOADED_FILE]:
            if f.exists():
                f.unlink()
