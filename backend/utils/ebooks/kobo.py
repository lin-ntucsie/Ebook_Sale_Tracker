import asyncio
import datetime as dt
import logging
import math
import random
import re
from collections.abc import Mapping, Sequence

import aiohttp
from bs4 import BeautifulSoup
from pydantic import ValidationError
from tqdm import tqdm
from tqdm.contrib.logging import logging_redirect_tqdm

from utils.configs import RegexConfig
from utils.data import Table
from utils.network import Analyzer, Scraper
from utils.title import Title
from utils.types import Book, BWInfo, GenreEnum, KoboInfo


class Kobo(Table):
    def __init__(
        self,
        asin_table: Mapping[str, Book],
        book_table: Mapping[str, Book],
        bw_info_table: Mapping[str, BWInfo],
        kobo_uuid_table: Mapping[str, Book],
        kobo_info_table: Mapping[str, KoboInfo],
    ) -> None:
        self.asin_table = asin_table
        self.book_table = book_table
        self.bw_info_table = bw_info_table
        self.kobo_uuid_table = kobo_uuid_table
        self.kobo_info_table = kobo_info_table

    async def get_kobo_uuid(
        self,
        book: Book,
        session: aiohttp.ClientSession,
        semaphore: asyncio.Semaphore,
    ) -> Book:
        asin, uuid, message = book.asin, '', ''
        try:
            book_info = self.book_table.get(asin)
            if book_info is None:
                raise ValueError(f'Asin No data: {asin}')

            bw_info: BWInfo | None = None
            if book_info.bw_uuid is not None and book_info.bw_uuid in self.bw_info_table:
                bw_info = self.bw_info_table[book_info.bw_uuid]
                title = bw_info.bw_title
                genre = bw_info.bw_genre
                title_list = [book_info.title, bw_info.bw_title]
            else:
                title = book_info.title
                genre = book_info.genre
                title_list = [book_info.title]

            if not title or genre is None:
                raise ValueError(f'Table No Data: {book_info.title}({book_info.asin})')

            match genre.genre:
                case GenreEnum.manga:
                    genre_option = '101904'
                case GenreEnum.novel | GenreEnum.neo_literure:
                    genre_option = '101903'
                case GenreEnum.literature:
                    genre_option = '101901'
                case GenreEnum.magazine:
                    genre_option = '101950'
                case GenreEnum.other:
                    genre_option = '101'

            base_url = 'https://books.rakuten.co.jp/search?g={}&sitem={}'
            kobo_url = base_url.format(genre_option, title)
            referer = 'https://books.rakuten.co.jp/?l-id=ebook-header-utility-logo'

            async with semaphore:
                await asyncio.sleep(random.uniform(0, 0.5))
                async with session.get(
                    kobo_url, headers=Scraper.get_request_header(referer)
                ) as res:
                    html = await res.text()
            soup = BeautifulSoup(html, 'html.parser')

            candidates = soup.select('.rbcomp__item-list__item__details__lead > h3 > a')
            for tag in candidates:
                title_text = tag.get_text()
                if 'お試し' in title_text or '分冊' in title_text:
                    continue
                kobo_title = Title(Title(title_text).remove_label_full()).normalize_title().strip()
                garbage = ' ~〜\n()ー-:'
                if not (Title.compare_title(kobo_title, title_list, garbage)):
                    continue
                kobo_link = tag.get_attribute_list('href')
                if not kobo_link:
                    continue
                regax = re.search(RegexConfig.regex_kobo, kobo_link[0])
                if regax is None:
                    continue
                uuid = regax.group()
                break
            if not uuid:
                raise ValueError(f'Cannot find {title} in Kobo')
        except ValueError as e:
            message = str(e)
        return Book(asin=asin, kobo_uuid=uuid if uuid else None, title=message)

    async def fetch_kobo_uuid(self) -> Sequence[Book]:
        kobo_uuid: list[Book] = []
        tasks: list[asyncio.Task[Book]] = []

        connector = aiohttp.TCPConnector(limit=10)
        cookie_jar = aiohttp.CookieJar()
        semaphore = asyncio.Semaphore(10)

        async with aiohttp.ClientSession(connector=connector, cookie_jar=cookie_jar) as session:
            for book in self.asin_table.values():
                if book.asin not in self.kobo_uuid_table:
                    tasks.append(asyncio.create_task(self.get_kobo_uuid(book, session, semaphore)))
            for t in tasks:
                kobo_uuid.append(await t)

        return kobo_uuid

    async def kobo_uuid_message(self) -> str:
        logging.info('Start fetching uuid from Kobo')
        kobo_info = await self.fetch_kobo_uuid()
        logging.info('End fetching uuid from Kobo')

        if kobo_info:
            head = '### New Kobo UUID (asin, kobo_uuid):\n'
            massage = '\n'.join(
                f'{b.asin}\t{b.kobo_uuid}\t{b.title if b.title else self.book_table[b.asin].title}'
                for b in kobo_info
            )
            return head + massage
        else:
            return '### No new Kobo UUID\n'

    async def analyze_kobo(
        self,
        asin: str,
        kobo_uuid: str | None,
        session: aiohttp.ClientSession,
        semaphore: asyncio.Semaphore,
    ) -> KoboInfo | None:
        if kobo_uuid is None:
            return
        try:
            async with semaphore:
                await asyncio.sleep(random.uniform(0, 0.5))
                async with session.get(
                    f'https://books.rakuten.co.jp/rk/{kobo_uuid}/',
                    headers=Scraper.get_request_header(),
                ) as res:
                    res.raise_for_status()
                    text = await res.text()

            soup = BeautifulSoup(text, 'html.parser')
            product_tag = soup.select_one('#productInfo')
            if product_tag is None:
                raise ValueError(f'Product Info not found: {kobo_uuid}')

            title_tag = product_tag.select_one('#productTitle > h1')
            if title_tag is None:
                raise ValueError(f'Title not found: {kobo_uuid}')

            title = ''.join(title_tag.find_all(string=True, recursive=False)).strip()
            if 'お試し' in title or '分冊' in title:
                raise ValueError(f'Invalid Kobo UUID: {kobo_uuid}')

            price_tag = product_tag.select_one('span.price')
            if price_tag is None:
                raise ValueError(f'Price not found: {kobo_uuid}')
            price_text = price_tag.get_text().replace('無料', '0')
            price = int(price_text.replace(',', '').replace('円', '').strip())

            prev_price_text = Analyzer(product_tag).get_text('.discount.strikethru', '')
            prev_price_group = re.search(r'\d+', prev_price_text.replace(',', ''))
            prev_price = int(prev_price_group.group()) if prev_price_group else 0

            discount = math.floor((prev_price - price) / prev_price * 100) if prev_price else 0

            update = dt.date.today()
            old_info = self.kobo_info_table.get(kobo_uuid)
            if (
                old_info is not None
                and old_info.kobo_update is not None
                and old_info.kobo_price <= price
            ):
                update = old_info.kobo_update

            return KoboInfo(
                kobo_uuid=kobo_uuid,
                kobo_title=Title(title).remove_label_full(),
                kobo_price=price,
                kobo_discount=discount,
                kobo_update=update,
            )
        except (aiohttp.ClientError, ValueError, ValidationError) as e:
            logging.warning(f'Cannot fetch {self.book_table[asin].title} due to {repr(e)}')
            if kobo_uuid in self.kobo_info_table:
                logging.info(f'Resume kobo info: {kobo_uuid}')
                return self.kobo_info_table[kobo_uuid]

    async def check_kobo_info(self, end: int | None = None) -> None:
        kobo_info: dict[str, KoboInfo] = {}
        tasks: list[asyncio.Task[KoboInfo | None]] = []

        resolver = aiohttp.AsyncResolver(nameservers=['8.8.8.8', '1.1.1.1'])
        connector = aiohttp.TCPConnector(limit=10, resolver=resolver)
        cookie_jar = aiohttp.CookieJar()
        semaphore = asyncio.Semaphore(10)

        kobo_uuid_list = [(b.asin, b.kobo_uuid) for b in self.kobo_uuid_table.values()][:end]
        async with aiohttp.ClientSession(connector=connector, cookie_jar=cookie_jar) as session:
            for asin, kobo_uuid in kobo_uuid_list:
                tasks.append(
                    asyncio.create_task(self.analyze_kobo(asin, kobo_uuid, session, semaphore))
                )
            with logging_redirect_tqdm():
                for t in tqdm(tasks, desc='Fetching Kobo Data'):
                    result = await t
                    if result is not None:
                        kobo_info[result.kobo_uuid] = result

        await self.dump_table('db_kobo_info_table.json', kobo_info)
        logging.info('Success fetch Rakuten Kobo info')
