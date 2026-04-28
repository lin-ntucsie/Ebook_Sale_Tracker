import asyncio
import datetime as dt
import gzip
import json
import logging
import os
from collections.abc import Mapping

import aiofiles
import aiohttp
import discord
import dotenv
from bs4 import BeautifulSoup
from discord import app_commands
from discord.ext import commands, tasks
from pydantic_core import ValidationError
from tqdm import tqdm
from tqdm.contrib.logging import logging_redirect_tqdm

from utils.configs import TimeConfig
from utils.data import Table, TableEnum
from utils.network import Analyzer, Scraper
from utils.title import Title
from utils.types import Book, BWInfo, EBJInfo, Genre, KoboInfo, PriceInfo, Series


class Kindle(commands.Cog, Table):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.update_price_info.start()

        dotenv.load_dotenv()
        self.sheet_key = os.environ['SHEET_KEY']
        self.sheet_id = os.environ['SHEET_ID']

        asyncio.create_task(self.init_data())

    async def cog_unload(self) -> None:
        self.update_price_info.cancel()

    async def init_data(self) -> None:
        self.book_table = await self.load_table('db_book_table.json', Book)
        self.series_table = await self.load_table('db_series_table.json', Series)
        self.bw_info_table = await self.load_table('db_bw_info_table.json', BWInfo)
        self.kobo_info_table = await self.load_table('db_kobo_info_table.json', KoboInfo)
        self.ebj_info_table = await self.load_table('db_ebj_info_table.json', EBJInfo)

        self.asin_table = await self.fetch_table(TableEnum.asin)
        self.bw_uuid_table = await self.fetch_table(TableEnum.bw)
        self.kobo_uuid_table = await self.fetch_table(TableEnum.kobo)
        self.ebj_id_table = await self.fetch_table(TableEnum.ebj)

    def get_update_time(self, asin: str, discount: int) -> dt.date:
        now = dt.date.today()
        old = self.book_table.get(asin)
        if old is None or old.update is None:
            return now
        return now if discount > old.discount else old.update

    async def dump_price_cache(
        self, book_table: Mapping[str, Book], series_table: Mapping[str, Series]
    ) -> None:
        price_info = {k: v.model_copy(deep=True) for k, v in series_table.items()}
        for book in book_table.values():
            series_name = book.series
            book_info = PriceInfo(**book.model_dump())

            if book.bw_uuid is not None and book.bw_uuid in self.bw_info_table:
                book_info.bw_price = self.bw_info_table[book.bw_uuid].bw_price
                book_info.bw_discount = self.bw_info_table[book.bw_uuid].bw_discount

            if book.kobo_uuid is not None and book.kobo_uuid in self.kobo_info_table:
                book_info.kobo_price = self.kobo_info_table[book.kobo_uuid].kobo_price
                book_info.kobo_discount = self.kobo_info_table[book.kobo_uuid].kobo_discount

            if book.ebj_id is not None and book.ebj_id in self.ebj_info_table:
                book_info.ebj_price = self.ebj_info_table[book.ebj_id].ebj_price
                book_info.ebj_discount = self.ebj_info_table[book.ebj_id].ebj_discount

            if series_name in price_info:
                price_info[series_name].info.append(book_info)
            else:
                logging.warning(f'Cannot found series info for {book.title}')

        price_cache = filter(lambda x: len(x.info) > 0, price_info.values())
        json_string = json.dumps(
            [s.model_dump(exclude_none=True) for s in price_cache],
            ensure_ascii=False,
            separators=(',', ':'),
        )

        async with aiofiles.open('./cache/price_cache.json', 'w', encoding='utf-8') as f:
            await f.write(json_string)

        with gzip.open('./cache/price_cache.json.gz', 'wt', encoding='utf-8') as f:
            f.write(json_string)

    async def check_price(self, end: int | None = None) -> None:
        await self.init_data()
        resolver = aiohttp.AsyncResolver(nameservers=['8.8.8.8', '1.1.1.1'])
        connector = aiohttp.TCPConnector(resolver=resolver)
        cookie_jar = aiohttp.CookieJar()
        session = aiohttp.ClientSession(connector=connector, cookie_jar=cookie_jar)

        book_table: dict[str, Book] = {}
        series_table: dict[str, Series] = {}
        base_url = 'https://www.listasin.net/kndlsl/asins/{}'

        with logging_redirect_tqdm():
            for book in tqdm(list(self.asin_table.values())[:end], 'Fetching Price Data'):
                try:
                    asin, series_name = book.asin, book.series
                    async with session.get(
                        base_url.format(asin), headers=Scraper.get_request_header()
                    ) as res:
                        res.raise_for_status()
                        text = await res.text()

                    soup = BeautifulSoup(text, 'html.parser')
                    if soup.find('div', class_='item-info') is None:
                        raise ValueError(f'No content for {book.asin}')

                    analyzer = Analyzer(soup)

                    series_info = Series(
                        name=series_name,
                        publisher=analyzer.get_text('span.publi-display', ''),
                        image=analyzer.get_attr('img', 'src', ''),
                        srasin=analyzer.get_attr('span', 'data-srasin', ''),
                    )

                    genre = analyzer.get_text('span.genre-display', '')
                    release = analyzer.get_attr('span', 'data-release-date', '')
                    title = analyzer.get_text('div.item-title > a', '')
                    price = int(analyzer.get_attr('span', 'data-price', '0'))
                    discount = int(analyzer.get_attr('span', 'data-js-discount-rate', '0'))

                    bw_uuid_info = self.bw_uuid_table.get(asin)
                    kobo_uuid_info = self.kobo_uuid_table.get(asin)
                    ebj_id_info = self.ebj_id_table.get(asin)

                    book_info = Book(
                        asin=asin,
                        series=series_name,
                        title=Title(title).remove_label(),
                        origin=int(analyzer.get_text('.item-price > s', str(price))),
                        price=price,
                        point=int(analyzer.get_attr('span', 'data-point', '0')),
                        discount=discount,
                        update=self.get_update_time(asin, discount),
                        genre=Genre(genre),
                        release=dt.datetime.strptime(release, '%Y-%m-%d').date(),
                        bw_uuid=bw_uuid_info.bw_uuid if bw_uuid_info is not None else None,
                        kobo_uuid=kobo_uuid_info.kobo_uuid if kobo_uuid_info is not None else None,
                        ebj_id=ebj_id_info.ebj_id if ebj_id_info is not None else None,
                    )
                except (ValueError, ValidationError, aiohttp.ClientError) as e:
                    logging.warning(f'Cannot fetch {book.title} due to {repr(e)}')
                    series_name = book.series
                    if book.asin in self.book_table:
                        book_table[book.asin] = self.book_table[book.asin]

                    if series_name not in series_table and series_name in self.series_table:
                        series_table[series_name] = self.series_table[series_name]

                    if book.asin in book_table and series_name in series_table:
                        logging.info(f'Resume {book.title}')
                else:
                    book_table[book.asin] = book_info
                    if series_name not in series_table:
                        series_table[series_name] = series_info
                finally:
                    await asyncio.sleep(0.1)

        await session.close()

        await self.dump_table('db_book_table.json', book_table)
        await self.dump_table('db_series_table.json', series_table)
        await self.dump_price_cache(book_table, series_table)
        logging.info('Success fetch price info')

    @tasks.loop(time=TimeConfig.update_kindle_time)
    async def update_price_info(self) -> None:
        await self.check_price()

    @app_commands.command(name='link', description='Link bot to private direct message')
    async def search(self, interaction: discord.Interaction) -> None:
        try:
            await interaction.user.send(
                f"Link to {interaction.user.display_name}'s direct message."
            )
            await interaction.response.send_message('Successfully sent a DM', ephemeral=True)
        except discord.Forbidden:
            await interaction.response.send_message(
                'Please enable DMs or add me as a friend.', ephemeral=True
            )

    @commands.command()
    @commands.is_owner()
    async def price(self, ctx: commands.Context[commands.Bot], arg: int | None) -> None:
        await ctx.send('Please wait for a while')
        await self.check_price(arg)
        await ctx.send('Finish fetching sale price data')

    @commands.command()
    @commands.is_owner()
    async def dump(self, ctx: commands.Context[commands.Bot]) -> None:
        await self.init_data()
        await self.dump_price_cache(self.book_table, self.series_table)
        await ctx.send('Success dump price cache')

    @commands.command()
    @commands.is_owner()
    async def dump_book_table(self, ctx: commands.Context[commands.Bot]) -> None:
        await self.init_data()
        await self.dump_table('db_book_table.json', self.book_table)
        await ctx.send('Success dump book table')

    @commands.command()
    @commands.is_owner()
    async def dump_series_table(self, ctx: commands.Context[commands.Bot]) -> None:
        await self.init_data()
        await self.dump_table('db_series_table.json', self.series_table)
        await ctx.send('Success dump series table')


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Kindle(bot))
