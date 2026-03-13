from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

from src.models.track import Track
from src.services.player import PlayerRegistry
from src.services.spotify import SpotifyResolver
from src.ui.embeds import build_queue_embed, format_source


SERVER_ONLY_MESSAGE = "\u9019\u500b\u6307\u4ee4\u53ea\u80fd\u5728\u4f3a\u670d\u5668\u6587\u5b57\u983b\u9053\u4f7f\u7528\u3002"
JOIN_VOICE_FIRST_MESSAGE = "\u8acb\u5148\u52a0\u5165\u8a9e\u97f3\u983b\u9053\u3002"
SAME_VOICE_FIRST_MESSAGE = "\u8acb\u5148\u52a0\u5165\u548c\u6a5f\u5668\u4eba\u76f8\u540c\u7684\u8a9e\u97f3\u983b\u9053\u3002"


class MusicCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.spotify = SpotifyResolver()
        self.players = PlayerRegistry(bot, self.spotify)

    @staticmethod
    def _user_voice_channel(interaction: discord.Interaction) -> Optional[discord.VoiceChannel]:
        user = interaction.user
        if not isinstance(user, discord.Member):
            return None
        if not user.voice or not user.voice.channel:
            return None
        channel = user.voice.channel
        if isinstance(channel, discord.VoiceChannel):
            return channel
        return None

    @staticmethod
    async def _respond(
        interaction: discord.Interaction,
        *,
        content: Optional[str] = None,
        embed: Optional[discord.Embed] = None,
        ephemeral: bool = False,
    ) -> None:
        if interaction.response.is_done():
            await interaction.followup.send(content=content, embed=embed, ephemeral=ephemeral)
            return
        await interaction.response.send_message(content=content, embed=embed, ephemeral=ephemeral)

    async def _ensure_same_voice_channel(self, interaction: discord.Interaction) -> bool:
        vc = interaction.guild.voice_client if interaction.guild else None
        if not vc:
            return True
        user_channel = self._user_voice_channel(interaction)
        if not user_channel or user_channel.id != vc.channel.id:
            await self._respond(interaction, content=SAME_VOICE_FIRST_MESSAGE, ephemeral=True)
            return False
        return True

    @app_commands.command(
        name="\u52a0\u5165",
        description="\u8b93\u6a5f\u5668\u4eba\u52a0\u5165\u4f60\u6240\u5728\u7684\u8a9e\u97f3\u983b\u9053",
    )
    @app_commands.guild_only()
    async def join(self, interaction: discord.Interaction) -> None:
        user_channel = self._user_voice_channel(interaction)
        if not user_channel:
            await self._respond(interaction, content=JOIN_VOICE_FIRST_MESSAGE, ephemeral=True)
            return

        if not interaction.guild or not interaction.channel:
            await self._respond(interaction, content=SERVER_ONLY_MESSAGE, ephemeral=True)
            return

        player = self.players.get_or_create(interaction.guild, interaction.channel)
        try:
            await player.connect(user_channel)
        except Exception as exc:
            await self._respond(
                interaction,
                content=f"\u52a0\u5165\u8a9e\u97f3\u983b\u9053\u5931\u6557\uff1a{exc}",
                ephemeral=True,
            )
            return
        await self._respond(interaction, content=f"\u5df2\u52a0\u5165 `{user_channel.name}`\u3002")

    @app_commands.command(
        name="\u64ad\u653e",
        description="\u64ad\u653e YouTube\u3001Spotify \u6216 SoundCloud \u97f3\u6a02",
    )
    @app_commands.guild_only()
    @app_commands.describe(
        query="\u6b4c\u66f2\u540d\u7a31\u3001YouTube URL\u3001Spotify URL \u6216 SoundCloud URL"
    )
    async def play(self, interaction: discord.Interaction, query: str) -> None:
        user_channel = self._user_voice_channel(interaction)
        if not user_channel:
            await self._respond(interaction, content=JOIN_VOICE_FIRST_MESSAGE, ephemeral=True)
            return

        if not await self._ensure_same_voice_channel(interaction):
            return

        if not interaction.guild or not interaction.channel:
            await self._respond(interaction, content=SERVER_ONLY_MESSAGE, ephemeral=True)
            return

        await interaction.response.defer(thinking=True)
        player = self.players.get_or_create(interaction.guild, interaction.channel)
        try:
            await player.connect(user_channel)
        except Exception as exc:
            await self._respond(
                interaction,
                content=f"\u52a0\u5165\u8a9e\u97f3\u983b\u9053\u5931\u6557\uff1a{exc}",
            )
            return

        try:
            tracks = await player.enqueue(query, interaction.user)
        except Exception as exc:
            await self._respond(interaction, content=f"\u52a0\u5165\u6b4c\u66f2\u5931\u6557\uff1a{exc}")
            return

        if not tracks:
            await self._respond(interaction, content="\u627e\u4e0d\u5230\u53ef\u64ad\u653e\u7684\u7d50\u679c\u3002")
            return

        await self._respond(interaction, embed=self._build_queued_embed(tracks))
        await player.start_if_idle()

    @app_commands.command(
        name="\u4f47\u5217",
        description="\u67e5\u770b\u76ee\u524d\u64ad\u653e\u4f47\u5217",
    )
    @app_commands.guild_only()
    async def queue(self, interaction: discord.Interaction) -> None:
        if not interaction.guild or not interaction.channel:
            await self._respond(interaction, content=SERVER_ONLY_MESSAGE, ephemeral=True)
            return

        player = self.players.get_or_create(interaction.guild, interaction.channel)
        if not player.current and not player.queue:
            await self._respond(interaction, content="\u64ad\u653e\u4f47\u5217\u76ee\u524d\u662f\u7a7a\u7684\u3002")
            return

        embed = build_queue_embed(player.current, player.queue)
        await self._respond(interaction, embed=embed)

    @app_commands.command(
        name="\u4e0b\u4e00\u9996",
        description="\u8df3\u5230\u4e0b\u4e00\u9996\u6b4c\u66f2",
    )
    @app_commands.guild_only()
    async def skip(self, interaction: discord.Interaction) -> None:
        if not await self._ensure_same_voice_channel(interaction):
            return
        if not interaction.guild or not interaction.channel:
            await self._respond(interaction, content=SERVER_ONLY_MESSAGE, ephemeral=True)
            return

        player = self.players.get_or_create(interaction.guild, interaction.channel)
        if not await player.skip():
            await self._respond(interaction, content="\u76ee\u524d\u6c92\u6709\u53ef\u8df3\u904e\u7684\u6b4c\u66f2\u3002")
            return
        await self._respond(interaction, content="\u5df2\u5207\u63db\u5230\u4e0b\u4e00\u9996\u3002")

    @app_commands.command(
        name="\u4e0a\u4e00\u9996",
        description="\u64ad\u653e\u4e0a\u4e00\u9996\u6b4c\u66f2",
    )
    @app_commands.guild_only()
    async def prev(self, interaction: discord.Interaction) -> None:
        if not await self._ensure_same_voice_channel(interaction):
            return
        if not interaction.guild or not interaction.channel:
            await self._respond(interaction, content=SERVER_ONLY_MESSAGE, ephemeral=True)
            return

        player = self.players.get_or_create(interaction.guild, interaction.channel)
        moved = await player.play_previous()
        if not moved:
            await self._respond(interaction, content="\u6c92\u6709\u4e0a\u4e00\u9996\u53ef\u64ad\u653e\u3002")
            return
        await self._respond(interaction, content="\u5df2\u5207\u63db\u5230\u4e0a\u4e00\u9996\u3002")

    @app_commands.command(
        name="\u66ab\u505c",
        description="\u66ab\u505c\u76ee\u524d\u64ad\u653e",
    )
    @app_commands.guild_only()
    async def pause(self, interaction: discord.Interaction) -> None:
        if not await self._ensure_same_voice_channel(interaction):
            return
        vc = interaction.guild.voice_client if interaction.guild else None
        if vc and vc.is_playing():
            vc.pause()
            await self._respond(interaction, content="\u5df2\u66ab\u505c\u64ad\u653e\u3002")
            return
        await self._respond(interaction, content="\u76ee\u524d\u6c92\u6709\u6b63\u5728\u64ad\u653e\u7684\u6b4c\u66f2\u3002")

    @app_commands.command(
        name="\u7e7c\u7e8c",
        description="\u7e7c\u7e8c\u64ad\u653e\u76ee\u524d\u6b4c\u66f2",
    )
    @app_commands.guild_only()
    async def resume(self, interaction: discord.Interaction) -> None:
        if not await self._ensure_same_voice_channel(interaction):
            return
        vc = interaction.guild.voice_client if interaction.guild else None
        if vc and vc.is_paused():
            vc.resume()
            await self._respond(interaction, content="\u5df2\u7e7c\u7e8c\u64ad\u653e\u3002")
            return
        await self._respond(interaction, content="\u76ee\u524d\u6c92\u6709\u88ab\u66ab\u505c\u7684\u6b4c\u66f2\u3002")

    @app_commands.command(
        name="\u505c\u6b62",
        description="\u505c\u6b62\u64ad\u653e\u4e26\u6e05\u7a7a\u4f47\u5217",
    )
    @app_commands.guild_only()
    async def stop(self, interaction: discord.Interaction) -> None:
        if not await self._ensure_same_voice_channel(interaction):
            return
        if not interaction.guild or not interaction.channel:
            await self._respond(interaction, content=SERVER_ONLY_MESSAGE, ephemeral=True)
            return

        player = self.players.get_or_create(interaction.guild, interaction.channel)
        await player.stop(disconnect=False)
        await self._respond(interaction, content="\u5df2\u505c\u6b62\u64ad\u653e\u4e26\u6e05\u7a7a\u4f47\u5217\u3002")

    @app_commands.command(
        name="\u96e2\u958b",
        description="\u8b93\u6a5f\u5668\u4eba\u96e2\u958b\u8a9e\u97f3\u983b\u9053",
    )
    @app_commands.guild_only()
    async def leave(self, interaction: discord.Interaction) -> None:
        if not await self._ensure_same_voice_channel(interaction):
            return
        if not interaction.guild or not interaction.channel:
            await self._respond(interaction, content=SERVER_ONLY_MESSAGE, ephemeral=True)
            return

        player = self.players.get_or_create(interaction.guild, interaction.channel)
        await player.stop(disconnect=True)
        await self._respond(interaction, content="\u5df2\u96e2\u958b\u8a9e\u97f3\u983b\u9053\u3002")

    @staticmethod
    def _build_queued_embed(tracks: list[Track]) -> discord.Embed:
        if len(tracks) == 1:
            track = tracks[0]
            embed = discord.Embed(
                title="\u5df2\u52a0\u5165\u4f47\u5217",
                description=f"[{track.title}]({track.webpage_url or track.query})",
                color=discord.Color.blurple(),
            )
            embed.add_field(name="\u9ede\u6b4c\u8005", value=track.requester_mention, inline=True)
            embed.add_field(name="\u4f86\u6e90", value=format_source(track.source), inline=True)
            if track.cover_url:
                embed.set_thumbnail(url=track.cover_url)
            elif track.thumbnail_url:
                embed.set_thumbnail(url=track.thumbnail_url)
            return embed

        embed = discord.Embed(
            title="\u64ad\u653e\u6e05\u55ae\u5df2\u52a0\u5165",
            description=f"\u5df2\u52a0\u5165 **{len(tracks)}** \u9996\u6b4c\u66f2\u5230\u4f47\u5217\u3002",
            color=discord.Color.blurple(),
        )
        embed.add_field(name="\u9ede\u6b4c\u8005", value=tracks[0].requester_mention, inline=True)
        embed.add_field(name="\u7b2c\u4e00\u9996", value=tracks[0].title, inline=False)
        return embed


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(MusicCog(bot))
