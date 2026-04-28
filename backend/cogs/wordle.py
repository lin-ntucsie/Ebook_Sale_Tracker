import csv
import logging
import random

import discord
from discord import app_commands
from discord.ext import commands
from discord.ui import Button, Select, View

from utils.types import YuriWordle

OPTION_LEN = 10


class Guess(discord.ui.View):
    def __init__(self, user: YuriWordle, ans: YuriWordle) -> None:
        super().__init__()

        tcolor = discord.ButtonStyle.green
        fcolor = discord.ButtonStyle.red
        self.add_item(
            Button(
                style=tcolor if user.publisher == ans.publisher else fcolor,
                label=f'出版社：{user.publisher}',
                disabled=True,
                row=0,
            )
        )
        self.add_item(
            Button(
                style=tcolor if user.conti == ans.conti else fcolor,
                label=f'{user.conti}',
                disabled=True,
                row=0,
            )
        )
        self.add_item(
            Button(
                style=tcolor if user.anime == ans.anime else fcolor,
                label=f'アニメ：{user.anime}',
                disabled=True,
                row=0,
            )
        )

        def compare_emoji(a: int, b: int) -> str | None:
            if a == b:
                return '\u25b6'
            elif a > b:
                return '\U0001f53d'
            elif a < b:
                return '\U0001f53c'

        user_books, ans_books = int(user.books), int(ans.books)
        self.add_item(
            Button(
                style=tcolor if user.books == ans.books else fcolor,
                label=f'既刊：{user.books}冊',
                disabled=True,
                row=1,
                emoji=compare_emoji(user_books, ans_books),
            )
        )

        user_rank, ans_rank = int(user.rank), int(ans.rank)
        self.add_item(
            Button(
                style=tcolor if user_rank // 10 == ans_rank // 10 else fcolor,
                label=f'順位：{user_rank // 10}1~{user_rank // 10 + 1}0',
                disabled=True,
                row=1,
                emoji=compare_emoji(ans_rank // 10, user_rank // 10),
            )
        )
        self.add_item(
            Button(
                style=tcolor if len(user.author) == len(ans.author) else fcolor,
                label=f'作者：{"○" * len(user.author)}',
                disabled=True,
                row=1,
                emoji=compare_emoji(len(user.author), len(ans.author)),
            )
        )


class Attempt(View):
    def __init__(
        self, yuri_data: list[YuriWordle], ans: int | None = None, timeout: int | None = 600
    ) -> None:
        super().__init__(timeout=timeout)
        self.yuri_data: list[YuriWordle] = sorted(yuri_data, key=lambda x: x.furigana)
        self.options_range: int = (len(self.yuri_data) - 1) // OPTION_LEN + 1

        self.yuri_index: int = 0
        self.yuri_selector = Select[View](
            placeholder=f'「{self.yuri_data[self.yuri_index * OPTION_LEN].furigana[0]}」'
            f'～「{self.yuri_data[(self.yuri_index + 1) * OPTION_LEN - 1].furigana[0]}」',
            options=self.get_yuri_select_options(),
            row=3,
        )
        self.add_item(self.yuri_selector)
        self.yuri_selector.callback = self.yuri_selector_callback

        self.index_button: Button[View] = self.label
        self.index_button.label = f'{self.yuri_index + 1}/{self.options_range}'

        if ans is None:
            ans = random.randint(0, len(self.yuri_data) - 1)
        self.ans_index = ans
        self.ans = self.yuri_data[ans]
        logging.info(f'Wordle Ans: {self.ans.title}')

    async def yuri_selector_callback(self, interaction: discord.Interaction) -> None:
        data = interaction.data
        if data is None or 'values' not in data:
            await interaction.response.send_message('Please select at least one Series')
            return

        data_index = data['values'][0]
        user_guess: YuriWordle = self.yuri_data[int(data_index)]

        if user_guess.title != self.ans.title:
            view = Guess(user_guess, self.ans)
            await interaction.response.edit_message(content=f'{user_guess.title}', view=view)
            await interaction.followup.send(view=self)
        else:
            embed = discord.Embed(title=f'正解：{user_guess.title}')
            embed.set_image(url=self.ans.url)
            await interaction.response.edit_message(embed=embed, view=None)

    def get_yuri_select_options(self) -> list[discord.SelectOption]:
        return [
            discord.SelectOption(label=y.title, value=str(i)) for i, y in enumerate(self.yuri_data)
        ][self.yuri_index * OPTION_LEN : (self.yuri_index + 1) * OPTION_LEN]

    async def page_button_callback(self, interaction: discord.Interaction) -> None:
        new_options = self.get_yuri_select_options()
        self.yuri_selector.options = new_options
        self.yuri_selector.placeholder = (
            f'「{self.yuri_data[self.yuri_index * OPTION_LEN].furigana[0]}」'
            + f'～「{self.yuri_data[(self.yuri_index + 1) * OPTION_LEN - 1].furigana[0]}」'
        )
        self.index_button.label = f'{self.yuri_index + 1}/{self.options_range}'
        await interaction.response.edit_message(view=self)

    @discord.ui.button(label='<<', row=4, style=discord.ButtonStyle.grey)
    async def head(self, interaction: discord.Interaction, button: Button[View]):
        self.yuri_index = 0
        await self.page_button_callback(interaction)

    @discord.ui.button(label='<', row=4, style=discord.ButtonStyle.grey)
    async def prev(self, interaction: discord.Interaction, button: Button[View]):
        self.yuri_index = max(self.yuri_index - 1, 0)
        await self.page_button_callback(interaction)

    @discord.ui.button(row=4, style=discord.ButtonStyle.grey, disabled=True)
    async def label(self, interaction: discord.Interaction, button: Button[View]):
        pass

    @discord.ui.button(label='>', row=4, style=discord.ButtonStyle.grey)
    async def next(self, interaction: discord.Interaction, button: Button[View]):
        self.yuri_index = min(self.options_range - 1, self.yuri_index + 1)
        await self.page_button_callback(interaction)

    @discord.ui.button(label='>>', row=4, style=discord.ButtonStyle.grey)
    async def tail(self, interaction: discord.Interaction, button: Button[View]):
        self.yuri_index = self.options_range - 1
        await self.page_button_callback(interaction)


class Wordle(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.load_yuri_data()

    def load_yuri_data(self) -> None:
        self.yuri: list[YuriWordle] = []
        with open('wordle_data.csv', newline='', encoding='utf-8-sig') as f:
            reader = csv.reader(f)
            headers = next(reader)
            for row in reader:
                data = dict(zip(headers, row, strict=True))
                self.yuri.append(YuriWordle(**data))

    @app_commands.command(name='yuri_wordle', description='Strat YuriWordle Wordle')
    async def wordle(self, interaction: discord.Interaction):
        view = Attempt(self.yuri)
        await interaction.response.send_message(view=view)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Wordle(bot))
