import asyncio
import datetime as dt
import logging
import math
import re
from collections.abc import Mapping, Sequence
from itertools import batched

import aiohttp
from bs4 import BeautifulSoup
from discord.ui import View
from pydantic import ValidationError
from tqdm import tqdm
from tqdm.contrib.logging import logging_redirect_tqdm

from utils.configs import RegexConfig
from utils.data import Table
from utils.network import Analyzer, Scraper
from utils.title import Title
from utils.types import Book, BWInfo, EBJInfo, GenreEnum
from utils.view import PagedView


class EBJ(Table):
    def __init__(
        self,
        asin_table: Mapping[str, Book],
        book_table: Mapping[str, Book],
        bw_info_table: Mapping[str, BWInfo],
        ebj_id_table: Mapping[str, Book],
        ebj_info_table: Mapping[str, EBJInfo],
    ) -> None:
        self.asin_table = asin_table
        self.book_table = book_table
        self.bw_info_table = bw_info_table
        self.ebj_id_table = ebj_id_table
        self.ebj_info_table = ebj_info_table

    async def get_ebj_id(self, asin: str) -> Book:
        ebj_id, message = '', ''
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

            base_url = 'https://ebookjapan.yahoo.co.jp/search/books/?keyword={}&useTitle=0'
            ebj_url = base_url.format(title.replace('<', '').replace('>', ''))

            async with aiohttp.request('get', ebj_url) as res:
                res.raise_for_status()
                html = await res.text()
            soup = BeautifulSoup(html, 'html.parser')

            candidates = soup.select('li.book-list__item')
            for tag in candidates:
                genre_tag = tag.select_one('.cover-main__novel')
                if (genre_tag is None) ^ (genre.genre == GenreEnum.manga):
                    continue

                title_tag = tag.select_one('.title-contents')
                if title_tag is None:
                    continue
                title_text = title_tag.get_text()
                if 'お試し' in title_text or '分冊' in title_text:
                    continue
                ebj_title = Title(title_text).normalize_title().strip()
                garbage = ' ~〜\n\t()ー-:巻'
                if not (Title.compare_title(ebj_title, title_list, garbage)):
                    continue

                ebj_link = Analyzer(tag).get_attr('a', 'href', None)
                if ebj_link is None:
                    continue
                regax = re.search(RegexConfig.regex_ebj, ebj_link)
                if regax is None:
                    continue
                ebj_id = regax.group()
                break
            if not ebj_id:
                raise ValueError(f'Cannot find {title} in ebooksjapan')
        except ValueError as e:
            message = str(e)
        finally:
            await asyncio.sleep(1.5)
        return Book(asin=asin, ebj_id=ebj_id if ebj_id else None, title=message)

    async def fetch_ebj_id(self) -> Sequence[Book]:
        ebj_id: list[Book] = []

        for book in self.asin_table.values():
            if book.asin not in self.ebj_id_table:
                ebj_id.append(await self.get_ebj_id(book.asin))

        return ebj_id

    async def ebj_id_message(self, max_line: int = 10) -> tuple[str, View | None]:
        logging.info('Start fetching id from ebooksjapan')
        ebj_id = await self.fetch_ebj_id()
        logging.info('End fetching id from ebooksjapan')

        massage_lines = [
            f'{b.asin}\t{b.ebj_id}\t{b.title if b.title else self.book_table[b.asin].title}'
            for b in ebj_id
        ]
        massage_blocks = batched(massage_lines, max_line, strict=False)

        head = '### New ebooksjapan ID (asin, ebj_id):\n'
        massage = list(map(lambda x: '\n'.join(x), massage_blocks))
        if len(ebj_id) > max_line:
            return f'{head}\n```\n{massage[0]}\n```', PagedView(massage, head)
        elif ebj_id:
            return f'{head}\n```\n{massage[0]}\n```', None
        else:
            return '### No new ebooksjapan ID\n', None

    async def analyze_ebj(
        self, asin: str, ebj_id: str, session: aiohttp.ClientSession
    ) -> EBJInfo | None:
        book_url = f'https://ebookjapan.yahoo.co.jp/books/{ebj_id}/'
        try:
            async with session.request(
                'get', book_url, headers=Scraper.get_request_header()
            ) as res:
                res.raise_for_status()
                html = await res.text()

            soup = BeautifulSoup(html, 'html.parser')
            tag = soup.select_one('#detail-position')
            if tag is None:
                raise ValueError(f'Invalid EBJ_ID {ebj_id}')

            analyzer = Analyzer(tag)
            title = Title(analyzer.get_text('.book-main__heading', '')).normalize_title()
            price = int(analyzer.get_text('.price__amount', '0').replace(',', ''))

            original = int(
                analyzer.get_text('.price__original', '0').replace(',', '').replace('円', '')
            )
            discount = math.floor((original - price) / original * 100) if original else 0

            update = dt.date.today()
            old_info = self.ebj_info_table.get(ebj_id)
            if (
                old_info is not None
                and old_info.ebj_update is not None
                and old_info.ebj_price <= price
            ):
                update = old_info.ebj_update

            return EBJInfo(
                ebj_id=ebj_id,
                ebj_price=price,
                ebj_title=title,
                ebj_discount=discount,
                ebj_update=update,
            )

        except (aiohttp.ClientError, ValueError, ValidationError) as e:
            logging.warning(f'Cannot fetch {self.book_table[asin].title} due to {repr(e)}')
            if ebj_id in self.ebj_info_table:
                logging.info(f'Resume ebooksjapan info: {ebj_id}')
                return self.ebj_info_table[ebj_id]
        finally:
            await asyncio.sleep(2)

    async def check_ebj_info(self, end: int | None = None) -> None:
        ebj_info: dict[str, EBJInfo] = {}
        ebj_id_list = [(b.asin, b.ebj_id) for b in self.ebj_id_table.values()][:end]

        resolver = aiohttp.AsyncResolver(nameservers=['8.8.8.8', '1.1.1.1'])
        connector = aiohttp.TCPConnector(resolver=resolver)
        cookie_jar = aiohttp.CookieJar()

        async with aiohttp.ClientSession(connector=connector, cookie_jar=cookie_jar) as session:
            with logging_redirect_tqdm():
                for asin, ebj_id in tqdm(ebj_id_list, 'Fetching EBJ data'):
                    if ebj_id is not None:
                        result = await self.analyze_ebj(asin, ebj_id, session)
                        if result is not None:
                            ebj_info[ebj_id] = result

        await self.dump_table('db_ebj_info_table.json', ebj_info)
        logging.info('Success fetch ebooksjapan info')
