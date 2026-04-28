from collections.abc import Sequence

import discord
from discord.ui import Button, View


class PagedView(View):
    def __init__(self, text: Sequence[str], title: str | None = None, timeout: int = 10800) -> None:
        super().__init__(timeout=timeout)
        self.page_title = title
        self.page_data = text
        self.page_range: int = len(text)

        self.page_index: int = 0

        self.index_button: Button[View] = self.label
        self.index_button.label = f'{self.page_index + 1}/{self.page_range}'

    async def page_button_callback(self, interaction: discord.Interaction) -> None:
        self.index_button.label = f'{self.page_index + 1}/{self.page_range}'
        content = f'{self.page_title}\n```\n{self.page_data[self.page_index]}\n```'
        await interaction.response.edit_message(content=content, view=self)

    @discord.ui.button(label='<<', row=4, style=discord.ButtonStyle.grey)
    async def head(self, interaction: discord.Interaction, button: Button[View]):
        self.page_index = 0
        await self.page_button_callback(interaction)

    @discord.ui.button(label='<', row=4, style=discord.ButtonStyle.grey)
    async def prev(self, interaction: discord.Interaction, button: Button[View]):
        self.page_index = max(self.page_index - 1, 0)
        await self.page_button_callback(interaction)

    @discord.ui.button(row=4, style=discord.ButtonStyle.grey, disabled=True)
    async def label(self, interaction: discord.Interaction, button: Button[View]):
        pass

    @discord.ui.button(label='>', row=4, style=discord.ButtonStyle.grey)
    async def next(self, interaction: discord.Interaction, button: Button[View]):
        self.page_index = min(self.page_range - 1, self.page_index + 1)
        await self.page_button_callback(interaction)

    @discord.ui.button(label='>>', row=4, style=discord.ButtonStyle.grey)
    async def tail(self, interaction: discord.Interaction, button: Button[View]):
        self.page_index = self.page_range - 1
        await self.page_button_callback(interaction)
