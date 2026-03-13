import asyncio
import re
from typing import Optional

import discord

from src.config import MAX_PLAYLIST_TRACKS, SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET
from src.models.track import Track

try:
    import spotipy
    from spotipy.oauth2 import SpotifyClientCredentials
except ImportError:
    spotipy = None
    SpotifyClientCredentials = None


SPOTIFY_URL_RE = re.compile(r"https?://open\.spotify\.com/(track|album|playlist)/([a-zA-Z0-9]+)")


class SpotifyResolver:
    def __init__(self) -> None:
        self.client = None
        if SPOTIFY_CLIENT_ID and SPOTIFY_CLIENT_SECRET and spotipy and SpotifyClientCredentials:
            auth = SpotifyClientCredentials(
                client_id=SPOTIFY_CLIENT_ID,
                client_secret=SPOTIFY_CLIENT_SECRET,
            )
            self.client = spotipy.Spotify(auth_manager=auth)

    @property
    def enabled(self) -> bool:
        return self.client is not None

    @staticmethod
    def is_spotify_url(text: str) -> bool:
        return bool(SPOTIFY_URL_RE.match(text.strip()))

    @staticmethod
    def _images_to_cover(images: list[dict]) -> Optional[str]:
        if not images:
            return None
        return images[0].get("url")

    @staticmethod
    def _track_to_query(track_data: dict) -> str:
        name = track_data.get("name", "")
        artists = ", ".join(artist.get("name", "") for artist in track_data.get("artists", []))
        return f"ytsearch1:{artists} - {name} audio"

    def _make_track(
        self,
        track_data: dict,
        requester: discord.abc.User,
        *,
        cover_url: Optional[str] = None,
    ) -> Track:
        artists = ", ".join(artist.get("name", "") for artist in track_data.get("artists", []))
        title = f"{artists} - {track_data.get('name', '\u672a\u77e5')}".strip(" -")
        album = track_data.get("album", {})
        album_cover = self._images_to_cover(album.get("images", []))
        final_cover = album_cover or cover_url
        return Track.create(
            query=self._track_to_query(track_data),
            title=title,
            requester=requester,
            source="spotify",
            webpage_url=track_data.get("external_urls", {}).get("spotify"),
            duration=(track_data.get("duration_ms") or 0) // 1000,
            cover_url=final_cover,
            thumbnail_url=final_cover,
        )

    async def resolve_spotify_url(self, url: str, requester: discord.abc.User) -> list[Track]:
        if not self.client:
            raise RuntimeError(
                "\u5c1a\u672a\u8a2d\u5b9a Spotify \u529f\u80fd\uff0c\u8acb\u5728 .env \u8a2d\u5b9a "
                "SPOTIFY_CLIENT_ID \u8207 SPOTIFY_CLIENT_SECRET\u3002"
            )
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._resolve_sync, url, requester)

    def _resolve_sync(self, url: str, requester: discord.abc.User) -> list[Track]:
        match = SPOTIFY_URL_RE.match(url.strip())
        if not match:
            return []

        kind, entity_id = match.group(1), match.group(2)
        tracks: list[Track] = []

        if kind == "track":
            track_data = self.client.track(entity_id)
            tracks.append(self._make_track(track_data, requester))
            return tracks

        if kind == "album":
            album_data = self.client.album(entity_id)
            album_cover = self._images_to_cover(album_data.get("images", []))
            offset = 0
            while len(tracks) < MAX_PLAYLIST_TRACKS:
                page = self.client.album_tracks(entity_id, limit=50, offset=offset)
                for item in page.get("items", []):
                    if len(tracks) >= MAX_PLAYLIST_TRACKS:
                        break
                    tracks.append(self._make_track(item, requester, cover_url=album_cover))
                if not page.get("next"):
                    break
                offset += 50
            return tracks

        if kind == "playlist":
            offset = 0
            while len(tracks) < MAX_PLAYLIST_TRACKS:
                page = self.client.playlist_items(entity_id, limit=100, offset=offset)
                for item in page.get("items", []):
                    if len(tracks) >= MAX_PLAYLIST_TRACKS:
                        break
                    track_data = item.get("track")
                    if not track_data or track_data.get("is_local"):
                        continue
                    tracks.append(self._make_track(track_data, requester))
                if not page.get("next"):
                    break
                offset += 100
            return tracks

        return tracks
