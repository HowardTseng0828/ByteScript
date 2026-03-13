from dataclasses import dataclass
from typing import Optional

import discord


@dataclass
class Track:
    query: str
    title: str
    requester_id: int
    requester_name: str
    requester_mention: str
    source: str
    requester_avatar_url: Optional[str] = None
    webpage_url: Optional[str] = None
    duration: Optional[int] = None
    cover_url: Optional[str] = None
    thumbnail_url: Optional[str] = None

    @property
    def artwork_url(self) -> Optional[str]:
        return self.cover_url or self.thumbnail_url

    @classmethod
    def create(
        cls,
        *,
        query: str,
        title: str,
        requester: discord.abc.User,
        source: str,
        webpage_url: Optional[str] = None,
        duration: Optional[int] = None,
        cover_url: Optional[str] = None,
        thumbnail_url: Optional[str] = None,
    ) -> "Track":
        avatar_url = None
        if requester.display_avatar:
            avatar_url = str(requester.display_avatar.url)
        return cls(
            query=query,
            title=title,
            requester_id=requester.id,
            requester_name=requester.display_name,
            requester_mention=requester.mention,
            requester_avatar_url=avatar_url,
            source=source,
            webpage_url=webpage_url,
            duration=duration,
            cover_url=cover_url,
            thumbnail_url=thumbnail_url,
        )
