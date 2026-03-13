import os

from dotenv import load_dotenv


load_dotenv()


def parse_secret(value: str | None) -> str:
    if value is None:
        return ""
    # Tolerate common .env mistakes like quotes or trailing spaces.
    return value.strip().strip('"').strip("'").strip()


DISCORD_TOKEN = parse_secret(os.getenv("DISCORD_TOKEN", ""))
SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET")
FFMPEG_EXECUTABLE = parse_secret(os.getenv("FFMPEG_EXECUTABLE", "ffmpeg")) or "ffmpeg"
MAX_PLAYLIST_TRACKS = int(os.getenv("MAX_PLAYLIST_TRACKS", "100"))


def parse_optional_int(value: str | None) -> int | None:
    if value is None:
        return None
    value = value.strip()
    if not value:
        return None
    return int(value)


SYNC_GUILD_ID = parse_optional_int(os.getenv("SYNC_GUILD_ID"))


def parse_csv_list(value: str | None, default: list[str]) -> list[str]:
    if value is None:
        return default
    items = [item.strip() for item in value.split(",")]
    return [item for item in items if item] or default


def parse_js_runtimes(value: str | None) -> dict[str, dict]:
    runtimes = parse_csv_list(value, ["node", "deno"])
    # yt-dlp API expects {"runtime": {config}}
    parsed: dict[str, dict] = {}
    for item in runtimes:
        if ":" in item:
            runtime, path = item.split(":", 1)
            runtime = runtime.strip()
            path = path.strip()
            parsed[runtime] = {"path": path} if path else {}
        else:
            parsed[item] = {}
    return parsed


YTDLP_JS_RUNTIMES = parse_js_runtimes(os.getenv("YTDLP_JS_RUNTIMES"))

YTDL_OPTIONS = {
    "format": "bestaudio/best",
    "noplaylist": False,
    "quiet": True,
    "extract_flat": False,
    "skip_download": True,
    "default_search": "ytsearch",
    "source_address": "0.0.0.0",
    "js_runtimes": YTDLP_JS_RUNTIMES,
}

FFMPEG_OPTIONS = {
    "before_options": "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5",
    "options": "-vn",
}
