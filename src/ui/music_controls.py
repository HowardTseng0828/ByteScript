from typing import TYPE_CHECKING

import discord

if TYPE_CHECKING:
    from src.services.player import GuildPlayer


class MusicControlsView(discord.ui.View):
    def __init__(self, player: "GuildPlayer") -> None:
        super().__init__(timeout=3600)
        self.player = player
        self._sync_pause_label()

    def _sync_pause_label(self) -> None:
        vc = self.player.voice_client
        if vc and vc.is_paused():
            self.pause_resume_button.label = "\u7e7c\u7e8c\u64ad\u653e"
        else:
            self.pause_resume_button.label = "\u66ab\u505c\u64ad\u653e"

    async def _validate_user(self, interaction: discord.Interaction) -> bool:
        vc = interaction.guild.voice_client if interaction.guild else None
        user_state = getattr(interaction.user, "voice", None)
        user_voice = user_state.channel if user_state else None
        if not vc or not user_voice or vc.channel.id != user_voice.id:
            await interaction.response.send_message(
                "\u8acb\u5148\u52a0\u5165\u548c\u6a5f\u5668\u4eba\u76f8\u540c\u7684\u8a9e\u97f3\u983b\u9053\u3002",
                ephemeral=True,
            )
            return False
        return True

    @discord.ui.button(label="\u4e0a\u4e00\u9996", style=discord.ButtonStyle.secondary)
    async def previous_button(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        if not await self._validate_user(interaction):
            return
        moved = await self.player.play_previous()
        if not moved:
            await interaction.response.send_message(
                "\u6c92\u6709\u4e0a\u4e00\u9996\u53ef\u64ad\u653e\u3002",
                ephemeral=True,
            )
            return
        await interaction.response.send_message(
            "\u5df2\u5207\u63db\u5230\u4e0a\u4e00\u9996\u3002",
            ephemeral=True,
        )

    @discord.ui.button(label="\u66ab\u505c\u64ad\u653e", style=discord.ButtonStyle.primary)
    async def pause_resume_button(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        if not await self._validate_user(interaction):
            return
        vc = interaction.guild.voice_client
        if vc.is_paused():
            vc.resume()
            button.label = "\u66ab\u505c\u64ad\u653e"
            await interaction.response.edit_message(view=self)
            await interaction.followup.send("\u5df2\u7e7c\u7e8c\u64ad\u653e\u3002", ephemeral=True)
            return
        if vc.is_playing():
            vc.pause()
            button.label = "\u7e7c\u7e8c\u64ad\u653e"
            await interaction.response.edit_message(view=self)
            await interaction.followup.send("\u5df2\u66ab\u505c\u64ad\u653e\u3002", ephemeral=True)
            return
        await interaction.response.send_message(
            "\u76ee\u524d\u6c92\u6709\u6b63\u5728\u64ad\u653e\u7684\u6b4c\u66f2\u3002",
            ephemeral=True,
        )

    @discord.ui.button(label="\u4e0b\u4e00\u9996", style=discord.ButtonStyle.success)
    async def skip_button(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        if not await self._validate_user(interaction):
            return
        skipped = await self.player.skip()
        if not skipped:
            await interaction.response.send_message(
                "\u76ee\u524d\u6c92\u6709\u53ef\u8df3\u904e\u7684\u6b4c\u66f2\u3002",
                ephemeral=True,
            )
            return
        await interaction.response.send_message(
            "\u5df2\u5207\u63db\u5230\u4e0b\u4e00\u9996\u3002",
            ephemeral=True,
        )

    @discord.ui.button(label="\u505c\u6b62", style=discord.ButtonStyle.danger)
    async def stop_button(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        if not await self._validate_user(interaction):
            return
        await self.player.stop(disconnect=False)
        await interaction.response.send_message(
            "\u5df2\u505c\u6b62\u64ad\u653e\u4e26\u6e05\u7a7a\u4f47\u5217\u3002",
            ephemeral=True,
        )
