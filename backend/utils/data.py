import gzip
import json
import os
from collections.abc import Mapping, Sequence
from enum import StrEnum
from typing import Any, Self

import aiofiles
import aiohttp
import dotenv
from pydantic import BaseModel

from utils.types import Book, Series


async def load_price_cache() -> list[Series]:
    async with aiofiles.open('./cache/price_cache.json', encoding='utf-8') as f:
        datas = await f.read()
    return [Series(**data) for data in json.loads(datas)]


class TableEnum(StrEnum):
    asin = 'asin'
    bw = 'bw'
    kobo = 'kobo'
    ebj = 'ebj'


class Table:
    sheet_id: str = ''
    sheet_key: str = ''

    async def load_table[T: BaseModel](
        self, table_name: str, table_type: type[T]
    ) -> Mapping[str, T]:
        async with aiofiles.open(f'./cache/{table_name}', encoding='utf-8') as f:
            table_string = await f.read()
        table_dict: dict[str, Any] = json.loads(table_string)
        return {k: table_type.model_validate(v) for k, v in table_dict.items()}

    async def dump_table[T: BaseModel](self, table_name: str, table: Mapping[str, T]) -> None:
        table_json = json.dumps(
            {k: v.model_dump(exclude_none=True) for k, v in table.items()}, ensure_ascii=False
        )
        async with aiofiles.open(f'./cache/{table_name}', 'w', encoding='utf-8') as f:
            await f.write(table_json)

    async def dump_compress[T: BaseModel](self, table_name: str, table: Mapping[str, T]) -> None:
        table_json = json.dumps(
            {k: v.model_dump(exclude_none=True) for k, v in table.items()}, ensure_ascii=False
        )
        compressed = gzip.compress(table_json.encode())
        async with aiofiles.open(f'./cache/{table_name}', 'wb') as f:
            await f.write(compressed)

    async def fetch_table(self, table_name: TableEnum) -> Mapping[str, Book]:
        if not self.sheet_id or not self.sheet_key:
            raise KeyError('No Google Sheet ID or API_KEY')

        base_url = 'https://sheets.googleapis.com/v4/spreadsheets/{}/values/{}?key={}'
        sheet_url = base_url.format(self.sheet_id, table_name, self.sheet_key)

        async with aiohttp.request('get', sheet_url) as res:
            res.raise_for_status()
            data = await res.json()

        def safe_id(row: Sequence[str], index: int) -> str | None:
            if len(row) >= index and row[index]:
                return row[index]

        match table_name:
            case TableEnum.asin:
                return {
                    row[2]: Book(asin=row[2], title=row[1], series=row[0])
                    for row in data['values'][1:]
                }
            case TableEnum.bw:
                return {
                    row[0]: Book(asin=row[0], bw_uuid=safe_id(row, 1)) for row in data['values'][1:]
                }
            case TableEnum.kobo:
                return {
                    row[0]: Book(asin=row[0], kobo_uuid=safe_id(row, 1))
                    for row in data['values'][1:]
                }
            case TableEnum.ebj:
                return {
                    row[0]: Book(asin=row[0], ebj_id=safe_id(row, 1)) for row in data['values'][1:]
                }


class Cache(Table):
    _instance: Self | None = None

    def __new__(cls) -> Self:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self) -> None:
        if not self.sheet_id or not self.sheet_key:
            dotenv.load_dotenv()
            self.sheet_key = os.environ['SHEET_KEY']
            self.sheet_id = os.environ['SHEET_ID']
