import logging
import os
import shutil
import threading
from collections import OrderedDict
from pathlib import Path

import httpx
from audible.aescipher import decrypt_voucher_from_licenserequest

from . import snowcrypt
from .config import Config
from .utils import sanitize_filename

logger = logging.getLogger(__name__)


class DownloadStatus:
    NOT_STARTED = "not_started"
    QUEUED = "queued"
    DOWNLOADING = "downloading"
    DECRYPTING = "decrypting"
    DONE = "done"
    FAILED = "failed"


class DownloadService:
    def __init__(self, config: Config):
        self.config = config
        self._queue = OrderedDict()
        self._statuses = {}
        self._lock = threading.Lock()
        self._thread = None
        self._running = False

    def get_statuses(self):
        with self._lock:
            result = dict(self._statuses)
            for asin, filepath in self.config.downloaded_asins.items():
                if asin not in result:
                    result[asin] = {
                        "status": DownloadStatus.DONE,
                        "path": filepath,
                    }
            return result

    def queue_book(self, asin, book_info, auth_service):
        with self._lock:
            if asin in self._statuses and self._statuses[asin]["status"] in (
                DownloadStatus.QUEUED,
                DownloadStatus.DOWNLOADING,
                DownloadStatus.DECRYPTING,
            ):
                return {"queued": False, "error": "Already in progress"}

            if self.config.is_downloaded(asin):
                return {"queued": False, "error": "Already downloaded"}

            self._statuses[asin] = {"status": DownloadStatus.QUEUED}
            self._queue[asin] = {
                "asin": asin,
                "book_info": book_info,
                "auth_service": auth_service,
            }

        self._ensure_worker()
        return {"queued": True}

    def queue_all(self, books, auth_service):
        count = 0
        for book in books:
            asin = book.get("asin")
            if not asin:
                continue
            if self.config.is_downloaded(asin):
                continue
            with self._lock:
                if asin in self._statuses and self._statuses[asin]["status"] in (
                    DownloadStatus.QUEUED,
                    DownloadStatus.DOWNLOADING,
                    DownloadStatus.DECRYPTING,
                ):
                    continue
            result = self.queue_book(asin, book, auth_service)
            if result.get("queued"):
                count += 1
        return {"queued": count}

    def _ensure_worker(self):
        if self._thread is None or not self._thread.is_alive():
            self._running = True
            self._thread = threading.Thread(target=self._worker, daemon=True)
            self._thread.start()

    def _worker(self):
        while True:
            with self._lock:
                if not self._queue:
                    self._running = False
                    return
                asin, entry = next(iter(self._queue.items()))
                del self._queue[asin]

            self._process_download(
                entry["asin"],
                entry["book_info"],
                entry["auth_service"],
            )

    def _process_download(self, asin, book_info, auth_service):
        try:
            logger.info(f"Starting download for {asin}: {book_info.get('title')}")
            with self._lock:
                self._statuses[asin] = {"status": DownloadStatus.DOWNLOADING, "progress": 0}

            client = auth_service.get_client()

            # Request license
            license_response = client.post(
                f"content/{asin}/licenserequest",
                body={
                    "drm_type": "Adrm",
                    "consumption_type": "Download",
                    "quality": "High",
                },
            )

            content_license = license_response.get("content_license", {})
            status_code = content_license.get("status_code")

            if status_code != "Granted":
                message = content_license.get("message", "Unknown reason")
                raise ValueError(f"License denied: {message}")

            # Get download URL
            content_metadata = content_license.get("content_metadata", {})
            if not content_metadata:
                raise ValueError("No content metadata in license response")

            download_url = None
            try:
                download_url = content_metadata["content_url"]["offline_url"]
            except KeyError:
                if "content_reference" in content_metadata:
                    download_url = content_metadata["content_reference"]["content_url"]
                elif "offline_url" in content_metadata:
                    download_url = content_metadata["offline_url"]

            if not download_url:
                raise ValueError("Could not find download URL")

            # Download .aaxc file
            self.config.TEMP_DIR.mkdir(parents=True, exist_ok=True)
            aaxc_path = self.config.TEMP_DIR / f"{asin}.aaxc"

            is_cloudfront = "cloudfront.net" in download_url.lower()
            if is_cloudfront:
                headers = {"User-Agent": "Audible/671 CFNetwork/1240.0.4 Darwin/20.6.0"}
                with httpx.stream("GET", download_url, headers=headers, follow_redirects=True, timeout=600) as resp:
                    resp.raise_for_status()
                    total = int(resp.headers.get("content-length", 0))
                    downloaded = 0
                    with open(aaxc_path, "wb") as f:
                        for chunk in resp.iter_bytes(chunk_size=65536):
                            f.write(chunk)
                            downloaded += len(chunk)
                            if total > 0:
                                progress = int(downloaded / total * 100)
                                with self._lock:
                                    self._statuses[asin] = {
                                        "status": DownloadStatus.DOWNLOADING,
                                        "progress": progress,
                                    }
            else:
                resp = httpx.get(download_url, follow_redirects=True, timeout=600)
                resp.raise_for_status()
                with open(aaxc_path, "wb") as f:
                    f.write(resp.content)

            # Get decryption key/iv from voucher
            voucher = decrypt_voucher_from_licenserequest(
                auth_service.auth, license_response
            )

            # Decrypt
            with self._lock:
                self._statuses[asin] = {"status": DownloadStatus.DECRYPTING}

            author = sanitize_filename(book_info.get("author", "Unknown Author"))
            title = sanitize_filename(book_info.get("title", "Unknown Title"))

            temp_m4a = self.config.TEMP_DIR / f"{asin}.m4a"
            snowcrypt.decrypt_aaxc(str(aaxc_path), str(temp_m4a), voucher["key"], voucher["iv"])

            # Move to final location
            dest_dir = Path(self.config.download_path) / author
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest_path = dest_dir / f"{title}.m4a"

            counter = 1
            while dest_path.exists():
                dest_path = dest_dir / f"{title} ({counter}).m4a"
                counter += 1

            shutil.move(str(temp_m4a), str(dest_path))

            # Clean up temp
            if aaxc_path.exists():
                aaxc_path.unlink()

            # Record as downloaded
            self.config.mark_downloaded(asin, str(dest_path))

            with self._lock:
                self._statuses[asin] = {
                    "status": DownloadStatus.DONE,
                    "path": str(dest_path),
                }

        except Exception as e:
            logger.exception(f"Download failed for {asin}: {e}")
            with self._lock:
                self._statuses[asin] = {
                    "status": DownloadStatus.FAILED,
                    "error": str(e),
                }
            # Clean up temp files on failure
            for ext in (".aaxc", ".m4a"):
                temp = self.config.TEMP_DIR / f"{asin}{ext}"
                if temp.exists():
                    temp.unlink()
