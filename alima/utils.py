import re
import unicodedata


def sanitize_filename(name):
    if not name:
        return "Unknown"
    name = unicodedata.normalize("NFKD", name)
    name = re.sub(r'[<>:"/\\|?*]', "", name)
    name = re.sub(r"\s+", " ", name).strip()
    name = name.strip(". ")
    if not name:
        return "Unknown"
    return name[:200]


def format_duration(minutes):
    if not minutes:
        return ""
    hours = int(minutes) // 60
    mins = int(minutes) % 60
    if hours > 0:
        return f"{hours}h {mins}m"
    return f"{mins}m"
