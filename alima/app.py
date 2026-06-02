import logging
import os
import sys
from urllib.parse import urlparse, parse_qs

import webview

from .api import Api

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)


def get_gui_path():
    if getattr(sys, "frozen", False):
        base = os.path.join(sys._MEIPASS if hasattr(sys, "_MEIPASS") else os.path.dirname(sys.executable), "..")
        gui_path = os.path.join(base, "Resources", "gui")
        if os.path.isdir(gui_path):
            return gui_path
    return os.path.join(os.path.dirname(__file__), "gui")


def main():
    api = Api()
    gui_path = get_gui_path()
    index_url = f"file://{os.path.abspath(os.path.join(gui_path, 'index.html'))}"

    window = webview.create_window(
        "Alima",
        url=index_url,
        js_api=api,
        width=1100,
        height=750,
        min_size=(800, 500),
    )
    api.set_window(window)

    def on_loaded():
        current_url = window.get_current_url() or ""
        if "/ap/maplanding" in current_url:
            parsed = urlparse(current_url)
            params = parse_qs(parsed.query)
            if "openid.oa2.authorization_code" in params:
                result = api.complete_login(current_url)
                window.load_url(index_url)

    window.events.loaded += on_loaded

    webview.start(debug=False)


if __name__ == "__main__":
    main()
