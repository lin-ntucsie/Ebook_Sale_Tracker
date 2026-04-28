import logging
from collections import Counter

import discord
from discord import SelectOption, app_commands
from discord.ext import commands
from discord.ui import Button, Select, View

from utils.data import load_price_cache
from utils.types import Series


class PageView(View):
    def __init__(
        self, content: list[Series], publishers: list[str], timeout: int | None = 600
    ) -> None:
        super().__init__(timeout=timeout)
        self.price_info: list[Series] = content
        self.sale_info = self.price_info
        self.stage: str = 'sale'
        self.index: int = 0
        self.content_len: int = (len(content) - 1) // 25 + 1
        self.publishers: list[str] = publishers
        self.publisher: str | None = None
        self.series_index: dict[str, int] = {s.name: i + 1 for i, s in enumerate(self.price_info)}

        self.check_button_range()
        self.init_publisher_select()
        self.init_series_select()

    def init_publisher_select(self) -> None:
        self.pub_options = [SelectOption(label='すべて')]
        self.pub_options += [SelectOption(label=p) for p in self.publishers if p != ''][:24]
        self.pub_select: Select[View] = Select(
            placeholder='Publisher: すべて',
            min_values=1,
            max_values=1,
            options=self.pub_options,
            row=3,
        )
        self.pub_select.callback = self.pub_callback
        self.add_item(self.pub_select)

    def get_series_options(self) -> list[discord.SelectOption]:
        return [
            discord.SelectOption(
                label=f'({self.series_index[s.name]:>3}) {s.name}',
                value=str(i + self.index * 25),
            )
            for i, s in enumerate(self.sale_info[self.index * 25 : self.index * 25 + 25])
        ]

    def init_series_select(self) -> None:
        self.series_select: Select[View] = Select(
            placeholder='View Series Sale Info',
            min_values=0,
            max_values=1,
            options=self.get_series_options(),
            row=4,
        )
        self.series_select.callback = self.series_callback
        self.add_item(self.series_select)

    async def pub_callback(self, interaction: discord.Interaction) -> None:
        data = interaction.data
        if data is None or 'values' not in data:
            self.publisher = None
        else:
            values = data['values']
            selected = values[0]
            self.publisher = selected if selected != 'すべて' else None
        self.pub_select.placeholder = f'Publisher: {self.publisher}'
        self.index = 0
        await self.send_page(interaction)

    async def series_callback(self, interaction: discord.Interaction) -> None:
        data = interaction.data
        if data is None or 'values' not in data:
            await interaction.response.send_message('Please select at least one Series')
            return

        for item in self.children:
            if isinstance(item, Button):
                item.disabled = item.label != 'Back'
            if isinstance(item, Select):
                item.disabled = item.placeholder == 'Publisher'

        series_index = data['values'][0]
        series = self.sale_info[int(series_index)]
        msg: str = ''
        for i in series.info:
            msg += f'{i.discount:>3}%OFF ￥{i.price}({i.point}pt) {i.title}\n'
        amazon_url = 'https://www.amazon.co.jp/dp/{}'
        amazon_url = amazon_url.format(series.info[0].asin)
        embed = discord.Embed(title=series.name, color=discord.Color.random(), url=amazon_url)
        embed.set_image(url=series.image)

        await interaction.response.edit_message(content=f'```{msg}```', embed=embed, view=self)

    def check_button_range(self) -> None:
        for item in self.children:
            if isinstance(item, discord.ui.Button):
                match item.label:
                    case 'Prev' | 'Head':
                        item.disabled = self.index == 0
                    case 'Next' | 'Last':
                        item.disabled = self.index >= self.content_len - 1
                    case 'Back':
                        item.disabled = True
                    case _:
                        item.disabled = False
            if isinstance(item, discord.ui.Select):
                item.disabled = False

    async def send_page(self, interaction: discord.Interaction) -> None:
        if self.publisher is None:
            self.sale_info = self.price_info
        else:
            self.sale_info = [data for data in self.price_info if data.publisher == self.publisher]
        self.content_len = (len(self.sale_info) - 1) // 25 + 1
        self.check_button_range()
        self.series_select.options = self.get_series_options()

        msg: str = ''
        grouped_msg: list[str] = []
        for i, series in enumerate(self.sale_info):
            discount_info = f'{series.max_discount:02}'
            info = f'{discount_info:>3}%OFF {series.name}'
            book_index = [series.name for series in self.price_info].index(series.name)
            msg += f'({book_index + 1:>3}){info}\n'
            if (i + 1) % 25 == 0 or i + 1 == len(self.sale_info):
                grouped_msg.append(f'```\n{msg}```')
                msg = ''

        pub_word = self.publisher + ' ' if self.publisher is not None else ''
        page_info = f'{pub_word}Kindle Sale Page {self.index + 1}/{len(grouped_msg)}'
        content = grouped_msg[self.index] + page_info
        try:
            await interaction.response.edit_message(content=content, embed=None, view=self)
        except discord.errors.HTTPException as e:
            logging.error(f'{e} with the following message\n{content}')

    @discord.ui.button(label='Head', row=1, style=discord.ButtonStyle.gray)
    async def head_page(self, interaction: discord.Interaction, button: Button[View]):
        if self.index != 0:
            self.index = 0
            await self.send_page(interaction)

    @discord.ui.button(label='Prev', row=1, style=discord.ButtonStyle.blurple)
    async def prev_page(self, interaction: discord.Interaction, button: Button[View]):
        if self.index > 0:
            self.index -= 1
            await self.send_page(interaction)

    @discord.ui.button(label='Next', row=1, style=discord.ButtonStyle.blurple)
    async def next_page(self, interaction: discord.Interaction, button: Button[View]):
        if self.index < self.content_len - 1:
            self.index += 1
            await self.send_page(interaction)

    @discord.ui.button(label='Last', row=1, style=discord.ButtonStyle.blurple)
    async def last_page(self, interaction: discord.Interaction, button: Button[View]):
        if self.index != self.content_len - 1:
            self.index = self.content_len - 1
            await self.send_page(interaction)

    @discord.ui.button(label='Back', row=1, disabled=True, style=discord.ButtonStyle.gray)
    async def back_page(self, interaction: discord.Interaction, button: Button[View]):
        await self.send_page(interaction)


class Price(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.publishers: list[str] = []

    @app_commands.command(name='sale', description='View sale info')
    async def sale(self, interaction: discord.Interaction) -> None:
        try:
            self.price_info = await load_price_cache()
        except FileNotFoundError:
            await interaction.response.send_message('Please wait for fetching Kindle data')
            return

        self.price_info.sort(key=lambda x: -x.max_discount)

        valid_series = filter(lambda x: x.max_discount >= 30, self.price_info)
        publisher_counter = Counter(map(lambda x: x.publisher, valid_series))
        self.publishers = [name for name, _ in publisher_counter.most_common()]

        index: int = 0
        sale_info = self.price_info

        msg: str = ''
        grouped_msg: list[str] = []
        for i, series in enumerate(sale_info):
            discount_info = f'{series.max_discount:02}'
            info = f'{discount_info:>3}%OFF {series.name}'
            book_index = [series.name for series in self.price_info].index(series.name)
            msg += f'({book_index + 1:>3}){info}\n'
            if (i + 1) % 25 == 0 or i + 1 == len(sale_info):
                grouped_msg.append(f'```\n{msg}```')
                msg = ''

        page_info = f'Kindle Sale Page {index + 1}/{len(grouped_msg)}'
        view = PageView(content=self.price_info, publishers=self.publishers)

        try:
            await interaction.response.send_message(grouped_msg[index] + page_info, view=view)
        except discord.errors.HTTPException as e:
            logging.error(f'{e} with the following message\n{msg}')
            await interaction.response.send_message('Fail to send price message')

    @app_commands.command(name='overview', description='Get Yuri sale overview')
    async def overview(self, interaction: discord.Interaction) -> None:
        await interaction.response.send_message(
            '<https://www.csie.ntu.edu.tw/~b10902004/yuri/overview/index.html>'
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Price(bot))
