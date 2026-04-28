import asyncio
import logging
import os
import re

import aiohttp
import discord
import dotenv
import requests
from bs4 import BeautifulSoup
from discord import app_commands
from discord.ext import commands, tasks

from utils.configs import TimeConfig
from utils.data import Table, TableEnum
from utils.network import Scraper
from utils.title import Title
from utils.types import Book


class Navi(commands.Cog, Table):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        self.update_navi_info.start()

        dotenv.load_dotenv()
        self.sheet_key = os.environ['SHEET_KEY']
        self.sheet_id = os.environ['SHEET_ID']

        self.unlisted_asin: list[Book] = []

    async def cog_unload(self) -> None:
        self.update_navi_info.cancel()

    async def fetch_navi_articles(self, num_pages: int = 10) -> list[str]:
        navi_url = 'https://yurinavi.com/tag/%E6%9B%B8%E7%B1%8D%E6%83%85%E5%A0%B1/page/{}/'
        article_urls: list[str] = []
        for i in range(num_pages):
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(navi_url.format(i + 1)) as res:
                        text = await res.text()
            except Exception:
                logging.warning(f'Cannot fetch article url from Yurinavi page {i + 1}')
                continue

            soup = BeautifulSoup(text, 'html.parser')
            sel = soup.select('figure.post-featured-image > a')
            for article in sel:
                href = article.get('href')
                if isinstance(href, str):
                    article_urls.append(href)

        return article_urls

    async def fetch_amzn_urls(self, article_urls: list[str]) -> list[str]:
        amzn_urls: list[str] = []
        for url in article_urls:
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(url) as res:
                        text = await res.text()
            except Exception:
                logging.warning(f'Cannot fetch amzn url from {url}')
                continue

            soup = BeautifulSoup(text, 'html.parser')
            tag = soup.select_one('div.syoseki-page3 > p > a')
            if tag is None:
                logging.warning(f'Cannot find selector element in {url}')
                continue

            amzn = tag.get('href')
            if not amzn or not isinstance(amzn, str):
                logging.warning(f'No href found in amzn tag from {url}')
                continue

            amzn_urls.append(amzn)
        return amzn_urls

    def resolve_amzn_urls(self, amzn_urls: list[str]) -> list[str]:
        navi_asin: list[str] = []
        driver = Scraper.get_webdriver()
        driver.implicitly_wait(10)

        for url in amzn_urls:
            if url.startswith('https://amzn.to/'):
                try:
                    driver.get(url)
                    asin_url = driver.current_url
                except Exception:
                    logging.warning(f'Cannot fetch asin from {url}')
                else:
                    regex = re.search(r'(?:[/dp/]|$)(B[A-Z0-9]{9})', asin_url)
                    if regex is None:
                        logging.warning(f'Invalid asin from {url}')
                        continue

                    asin = regex.group()[1:]
                    navi_asin.append(asin)
            elif url.startswith('https://www.amazon.co.jp/dp'):
                regex = re.search(r'(?:[/dp/]|$)(B[A-Z0-9]{9})', url)
                if regex is None:
                    logging.warning(f'Invalid asin from {url}')
                    continue

                asin = regex.group()[1:]
                navi_asin.append(asin)
            else:
                logging.warning(f'Invalid amzn url from {url}')

        driver.quit()
        return navi_asin

    async def fetch_navi_asin(self, num_pages: int = 10) -> list[str]:
        article_urls = await self.fetch_navi_articles(num_pages)
        amzn_urls = await self.fetch_amzn_urls(article_urls)
        navi_asin = await asyncio.to_thread(lambda: self.resolve_amzn_urls(amzn_urls))
        return navi_asin

    async def fetch_known_asin(self) -> set[str]:
        try:
            asin_table = await self.fetch_table(TableEnum.asin)
            return set(asin_table.keys())
        except Exception:
            logging.error('Cannot fetch asin from database')
            return set()

    async def fetch_asin_title(self, asin_list: list[str]) -> list[Book]:
        base_url = 'https://www.listasin.net/kndlsl/asins/{}'
        unlisted_asin: list[Book] = []
        for asin in asin_list:
            try:
                async with aiohttp.request('get', base_url.format(asin)) as res:
                    res.raise_for_status()
                    text = await res.text()
            except aiohttp.ClientError:
                logging.warning(f'Fail to fetch title for {asin}')
                unlisted_asin.append(Book(asin=asin, title=''))
                continue

            soup = BeautifulSoup(text, 'html.parser')
            title_tag = soup.find('a', {'data-title': True})
            title = title_tag.get_text() if title_tag is not None else ''

            unlisted_asin.append(Book(asin=asin, title=Title(title).remove_label()))
        return unlisted_asin

    async def fetch(self, num_pages: int = 10) -> None:
        navi_asin = await self.fetch_navi_asin(num_pages)
        known_asin = await self.fetch_known_asin()

        new_asin = list(set(navi_asin) - known_asin)
        self.unlisted_asin = await self.fetch_asin_title(new_asin)

    def list_massage(self) -> str:
        if not self.unlisted_asin:
            return 'There is no new Yuri books today.'
        return '\n'.join(
            f'{book.asin}\t{book.title if book.title != "" else "No Data"}'
            for book in self.unlisted_asin
        )

    @tasks.loop(time=TimeConfig.update_navi_time)
    async def update_navi_info(self) -> None:
        logging.info('Start fetching data from Yurinavi')
        await self.fetch()
        logging.info('End fetching data from Yurinavi')

        massage = f'### Today New Yuri Book (asin, title):\n{self.list_massage()}'

        try:
            app_info = await self.bot.application_info()
            await app_info.owner.send(massage)
        except discord.Forbidden:
            logging.error('Cannot send DM: User has DMs disabled or blocked the bot.')
        except discord.errors.HTTPException as e:
            logging.error(f'{e} with the following message\n{massage}')

    @app_commands.command(name='news', description='Get unlisted title & asin')
    async def news(self, interaction: discord.Interaction) -> None:
        massage = f'Today New Yuri Book (asin, title):\n{self.list_massage()}'

        try:
            await interaction.response.send_message(massage)
        except discord.errors.HTTPException as e:
            logging.error(f'{e} with the following message\n{massage}')
            await interaction.response.send_message('Fail to send news message')

    @commands.command()
    @commands.is_owner()
    async def update(self, ctx: commands.Context[commands.Bot]):
        try:
            sheet_url = 'https://sheets.googleapis.com/v4/spreadsheets/{}/values/asin?key={}'
            r = requests.get(sheet_url.format(os.getenv('SHEET_ID'), os.getenv('SHEET_KEY')))
            known_asin = {row[2] for row in r.json()['values'][1:]}
        except (AttributeError, TypeError):
            logging.error('Cannot fetch asin from database')
            await ctx.send('Cannot fetch asin from database')
            return

        try:
            msg: str = ''
            for book in self.unlisted_asin:
                if book.asin in known_asin:
                    msg += f'Added {book.title} to database\n'
            msg = 'No new title added to database' if msg == '' else msg
            await ctx.send(msg)
        except (AttributeError, TypeError):
            await ctx.send('Please fetch Navi data first')

    @commands.command()
    @commands.is_owner()
    async def navi(self, ctx: commands.Context[commands.Bot], arg: int = 10):
        await ctx.send('Please wait for a while')
        logging.info('Start fetching data from Yurinavi')
        await self.fetch(arg)
        logging.info('End fetching data from Yurinavi')
        await ctx.send('Finish fetching data from YuriNavi')


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Navi(bot))
