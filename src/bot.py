import discord
import os
import shutil
from discord.ext import commands

from src.config import DISCORD_TOKEN, FFMPEG_EXECUTABLE, SYNC_GUILD_ID


class DiscordMusicBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.guilds = True
        intents.voice_states = True
        super().__init__(command_prefix=commands.when_mentioned, intents=intents)

    async def setup_hook(self) -> None:
        await self.load_extension("src.cogs.music")
        if SYNC_GUILD_ID:
            guild = discord.Object(id=SYNC_GUILD_ID)
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            print(
                f"\u5df2\u540c\u6b65 {len(synced)} \u500b\u4f3a\u670d\u5668 Slash \u6307\u4ee4\u5230 {SYNC_GUILD_ID}\u3002"
            )
            return
        synced = await self.tree.sync()
        print(f"\u5df2\u540c\u6b65 {len(synced)} \u500b\u5168\u57df Slash \u6307\u4ee4\u3002")

    async def on_ready(self) -> None:
        if self.user:
            print(f"\u6a5f\u5668\u4eba\u5df2\u4e0a\u7dda\uff1a{self.user} (ID: {self.user.id})")


def run_bot() -> None:
    if not DISCORD_TOKEN:
        raise RuntimeError(
            "\u8acb\u5148\u5728\u74b0\u5883\u8b8a\u6578\u6216 .env \u6a94\u8a2d\u5b9a DISCORD_TOKEN\u3002"
        )

    ffmpeg_ok = bool(shutil.which(FFMPEG_EXECUTABLE))
    if not ffmpeg_ok and not os.path.isfile(FFMPEG_EXECUTABLE):
        raise RuntimeError(
            "\u627e\u4e0d\u5230 ffmpeg\u3002\u8acb\u5b89\u88dd ffmpeg \u4e26\u52a0\u5165 PATH\uff0c"
            "\u6216\u5728 .env \u8a2d\u5b9a FFMPEG_EXECUTABLE=\u5b8c\u6574\u8def\u5f91"
        )

    bot = DiscordMusicBot()
    bot.run(DISCORD_TOKEN)
