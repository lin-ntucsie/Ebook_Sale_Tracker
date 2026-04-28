import datetime as dt
import logging
import math
import re
from collections.abc import Mapping, Sequence

import aiohttp
from bs4 import BeautifulSoup
from pydantic import ValidationError
from tqdm import tqdm
from tqdm.contrib.logging import logging_redirect_tqdm

from utils.configs import RegexConfig
from utils.data import Table
from utils.network import Analyzer
from utils.title import Title
from utils.types import Book, BWInfo, Genre, GenreEnum


class BW(Table):
    def __init__(
        self,
        asin_table: Mapping[str, Book],
        book_table: Mapping[str, Book],
        bw_uuid_table: Mapping[str, Book],
        bw_info_table: Mapping[str, BWInfo],
    ) -> None:
        self.asin_table = asin_table
        self.book_table = book_table
        self.bw_uuid_table = bw_uuid_table
        self.bw_info_table = bw_info_table

        self.resolver = aiohttp.AsyncResolver(nameservers=['8.8.8.8', '1.1.1.1'])

    async def get_bookwalker_uuid(self, title: str, genre: Genre | None) -> str:
        manga_filter = '&qcat=2' if genre == GenreEnum.manga else ''
        bw_url = f'https://bookwalker.jp/search/?word={title}&np=1&detail=1{manga_filter}'
        async with aiohttp.request('get', bw_url) as res:
            html = await res.text()
        soup = BeautifulSoup(html, 'html.parser')

        bw_title_card = soup.select_one('.o-card-ttl__text')
        if bw_title_card is None:
            raise ValueError(f'Cannot find {title} in BW')

        bw_title = Title(bw_title_card.get_text()).normalize_title()
        if not Title.compare_title(bw_title, title):
            raise ValueError(f'Unmatch {bw_title} <-> {title}')

        bw_link_card = soup.select_one('.o-card-ttl > a')
        if bw_link_card is None:
            raise ValueError(f'Cannot find uuid for {bw_title} in BW')

        bw_link = bw_link_card.get_attribute_list('href')
        if not bw_link:
            raise ValueError(f'No uuid for {bw_title}')

        regax = re.search(RegexConfig.regex_bw, bw_link[0])
        if not regax:
            raise ValueError(f'Invalid bw link: {bw_link}')

        return regax.group()

    async def fetch_bw_uuid(self) -> Sequence[Book]:
        bw_uuid: list[Book] = []
        for book in self.asin_table.values():
            asin, uuid, message = book.asin, '', ''
            if asin in self.bw_uuid_table:
                continue

            try:
                book = self.book_table.get(asin)
                if book is None:
                    raise ValueError(f'Asin No data: {asin}')

                uuid = await self.get_bookwalker_uuid(book.title, book.genre)
            except ValueError as e:
                message = str(e)
            finally:
                bw_uuid.append(Book(asin=asin, bw_uuid=uuid if uuid else None, title=message))

        return bw_uuid

    async def bw_uuid_message(self) -> str:
        logging.info('Start fetching uuid from BW')
        bw_info = await self.fetch_bw_uuid()
        logging.info('End fetching uuid from BW')

        if bw_info:
            head = '### New Bookwalker UUID (asin, bw_uuid):\n'
            massage = '\n'.join(
                f'{b.asin}\t{b.bw_uuid}\t{b.title if b.title else self.book_table[b.asin].title}'
                for b in bw_info
            )
            return head + massage
        else:
            return '### No new Bookwalker UUID\n'

    async def analyze_bw(self, asin: str, bw_uuid: str) -> BWInfo | None:
        try:
            connector = aiohttp.TCPConnector(resolver=self.resolver)
            async with aiohttp.ClientSession(connector=connector) as session:
                async with session.get(f'https://bookwalker.jp/{bw_uuid}/') as res:
                    res.raise_for_status()
                    html = await res.text()

            soup = BeautifulSoup(html, 'html.parser')
            analyzer = Analyzer(soup)
            title = analyzer.get_text('.t-c-product-main-data__title', '')

            genre = Genre(analyzer.get_text('.t-o-genre-label', ''))

            data_tag = soup.select_one('#js-subscription-check')
            if data_tag is None:
                raise ValueError(f'No price data: {bw_uuid}')

            price_analyzer = Analyzer(data_tag)

            price_text = price_analyzer.get_text('.t-c-product-action-parts-price__value', '')
            price_group = re.match(r'\d+', price_text.replace(',', ''))
            price = int(price_group.group() if price_group is not None else '0')

            prev_price_text = price_analyzer.get_text('.t-c-product-action-parts-price__before', '')
            prev_price_group = re.match(r'\d+', prev_price_text.replace(',', ''))
            prev_price = int(prev_price_group.group() if prev_price_group is not None else '0')

            sale_tag = data_tag.select_one('.t-o-book-label.--sale')
            if sale_tag is not None and (not prev_price_text):
                prev_price = max(self.book_table[asin].origin, price)

            discount = math.floor((prev_price - price) / prev_price * 100) if prev_price else 0

            label_text = analyzer.get_text('dd > a[data-action-label="label"]')
            publisher_text = analyzer.get_text('dd > a[data-action-label="publisher"]')
            series_text = analyzer.get_text('dd > a[data-action-label="series"]')
            series = (
                series_text.replace(f'（{label_text}）', '').strip()
                if series_text is not None
                else None
            )

            update = dt.date.today()
            old_info = self.bw_info_table.get(bw_uuid)
            if (
                old_info is not None
                and old_info.bw_update is not None
                and old_info.bw_price <= price
            ):
                update = old_info.bw_update

            return BWInfo(
                bw_uuid=bw_uuid,
                bw_title=title,
                bw_genre=genre,
                bw_price=price,
                bw_discount=discount,
                bw_series=series,
                bw_label=label_text,
                bw_publisher=publisher_text,
                bw_update=update,
            )
        except (aiohttp.ClientError, ValueError, ValidationError) as e:
            logging.warning(f'Cannot fetch {self.book_table[asin].title} due to {repr(e)}')
            if bw_uuid in self.bw_info_table:
                logging.info(f'Resume bw info: {bw_uuid}')
                return self.bw_info_table[bw_uuid]

    async def check_bw_info(self, end: int | None = None) -> None:
        bw_info: dict[str, BWInfo] = {}

        bw_uuid_list = [(b.asin, b.bw_uuid) for b in self.bw_uuid_table.values()][:end]
        with logging_redirect_tqdm():
            for asin, bw_uuid in tqdm(bw_uuid_list, desc='Fetching BW Data'):
                if bw_uuid is None:
                    continue
                result = await self.analyze_bw(asin, bw_uuid)
                if result is not None:
                    bw_info[bw_uuid] = result

        await self.dump_table('db_bw_info_table.json', bw_info)
        logging.info('Success fetch bookwalker info')
