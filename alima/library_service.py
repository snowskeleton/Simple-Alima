from .config import Config
from .utils import format_duration


class LibraryService:
    def __init__(self, config: Config):
        self.config = config
        self._books = []
        self._load_cache()

    def _load_cache(self):
        items, cached_at = self.config.load_library_cache()
        self._books = items

    def get_library(self):
        return {"books": self._books, "from_cache": True}

    def refresh_library(self, auth_service):
        try:
            client = auth_service.get_client()
            response = client.get(
                "1.0/library",
                params={
                    "response_groups": ",".join([
                        "contributors",
                        "media",
                        "product_desc",
                        "series",
                        "product_extended_attrs",
                        "product_attrs",
                        "product_details",
                    ]),
                    "num_results": 999,
                },
            )

            items = response.get("items", [])
            books = [self._normalize_item(item) for item in items]
            self._books = books
            self.config.save_library_cache(books)

            return {"books": books}
        except Exception as e:
            return {"books": self._books, "error": str(e)}

    def _normalize_item(self, item):
        authors = item.get("authors") or []
        author_str = ", ".join(a.get("name", "") for a in authors) if authors else "Unknown Author"

        narrators = item.get("narrators") or []
        narrator_str = ", ".join(n.get("name", "") for n in narrators) if narrators else ""

        series_info = item.get("series") or []
        series = None
        series_position = None
        if series_info:
            series = series_info[0].get("title")
            series_position = series_info[0].get("sequence")

        runtime_min = item.get("runtime_length_min")

        cover_url = None
        product_images = item.get("product_images")
        if product_images:
            cover_url = (
                product_images.get("500")
                or product_images.get("1024")
                or next(iter(product_images.values()), None)
            )

        return {
            "asin": item.get("asin"),
            "title": item.get("title", "Unknown Title"),
            "subtitle": item.get("subtitle"),
            "author": author_str,
            "narrator": narrator_str,
            "series": series,
            "series_position": series_position,
            "cover_url": cover_url,
            "runtime_minutes": runtime_min,
            "runtime_display": format_duration(runtime_min),
            "publisher": item.get("publisher_name"),
        }
