from abc import ABC, abstractmethod
from collections.abc import Mapping
from datetime import date
from enum import StrEnum
from typing import Any, Final, Literal, Self, cast

from pydantic import BaseModel, Field, GetCoreSchemaHandler, field_serializer, model_validator
from pydantic_core import core_schema

from utils.configs import RegexConfig
from utils.title import Title


class GenreEnum(StrEnum):
    manga = 'manga'
    novel = 'novel'
    literature = 'literature'
    neo_literure = 'neo_literure'
    magazine = 'magazine'
    other = 'other'


class Genre:
    genre_map: Final[Mapping[str, GenreEnum]] = {
        'マンガ': GenreEnum.manga,
        'ライトノベル': GenreEnum.novel,
        'ラノベ': GenreEnum.novel,
        '文学・評論': GenreEnum.literature,
        '文芸': GenreEnum.literature,
        '新文芸': GenreEnum.neo_literure,
        '雑誌': GenreEnum.magazine,
        'その他': GenreEnum.other,
    }

    def __init__(self, genre: 'Genre | str | None') -> None:
        if isinstance(genre, Genre):
            self.value = genre.value
            self.genre = genre.genre
        elif genre is not None and genre in Genre.genre_map:
            self.value = genre
            self.genre = Genre.genre_map[genre]
        else:
            self.value = 'その他'
            self.genre = GenreEnum.other

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Genre):
            return self.genre == other.genre
        if isinstance(other, GenreEnum):
            return self.genre == other
        return NotImplemented

    def __str__(self) -> str:
        return self.value

    @classmethod
    def __get_pydantic_core_schema__(
        cls, source_type: Any, handler: GetCoreSchemaHandler
    ) -> core_schema.CoreSchema:
        return core_schema.union_schema(
            [
                core_schema.no_info_after_validator_function(
                    cls._validate,
                    core_schema.str_schema(),
                ),
                core_schema.is_instance_schema(cls),
            ],
            serialization=core_schema.plain_serializer_function_ser_schema(
                lambda v: str(v),
                info_arg=False,
                return_schema=core_schema.str_schema(),
            ),
        )

    @classmethod
    def _validate(cls, value: str) -> Self:
        return cls(value)


class RDB(ABC):
    @property
    @abstractmethod
    def primary_key(self) -> str: ...


class Book(BaseModel, RDB):
    asin: str = Field(pattern=RegexConfig.regex_asin)
    title: str = ''
    series: str = ''
    origin: int = Field(default=0, ge=0)
    price: int = Field(default=0, ge=0)
    point: int = Field(default=0, ge=0)
    discount: int = Field(default=0, ge=0, le=100)
    genre: Genre | None = None
    update: date | None = None
    release: date | None = None
    bw_uuid: str | None = Field(default=None, pattern=RegexConfig.regex_bw)
    kobo_uuid: str | None = Field(default=None, pattern=RegexConfig.regex_kobo)
    ebj_id: str | None = Field(default=None, pattern=RegexConfig.regex_ebj)

    model_config = {'extra': 'ignore'}

    @property
    def primary_key(self) -> str:
        return self.asin

    @model_validator(mode='after')
    def preprocess(self) -> Self:
        self.title = Title(self.title).normalize_title()
        self.series = Title(self.series).normalize_title()
        return self

    @field_serializer('update', 'release')
    def date_formatter(self, value: date | None) -> str | None:
        if value is None:
            return
        return value.isoformat()


class PriceInfo(Book):
    bw_price: int | None = Field(default=None, ge=0)
    bw_discount: int | None = Field(default=None, ge=0, le=100)
    kobo_price: int | None = Field(default=None, ge=0)
    kobo_discount: int | None = Field(default=None, ge=0, le=100)
    ebj_price: int | None = Field(default=None, ge=0)
    ebj_discount: int | None = Field(default=None, ge=0, le=100)


class Series(BaseModel, RDB):
    name: str
    publisher: str = ''
    image: str = ''
    srasin: str = ''
    info: list[PriceInfo] = Field(
        default_factory=lambda: cast(list[PriceInfo], list()), exclude_if=lambda x: len(x) == 0
    )

    max_discount: int = Field(default=0, exclude=True)

    model_config = {'extra': 'ignore'}

    @property
    def primary_key(self) -> str:
        return self.name

    @model_validator(mode='after')
    def preprocess(self) -> Self:
        self.name = Title(self.name).normalize_title()
        if self.info:
            self.max_discount = max(self.info, key=lambda x: x.discount).discount

        return self

    def find(self, key: str, key_type: Literal['asin', 'bw', 'kobo', 'ebj']) -> Book | None:
        for book in self.info:
            key_table: Mapping[str, str | None] = {
                'asin': book.asin,
                'bw': book.bw_uuid,
                'kobo': book.kobo_uuid,
                'ebj': book.ebj_id,
            }
            if key == key_table[key_type]:
                return book
        return None


class BWInfo(BaseModel, RDB):
    bw_uuid: str = Field(pattern=RegexConfig.regex_bw)
    bw_price: int = Field(default=0, ge=0)
    bw_discount: int = Field(default=0, ge=0, le=100)
    bw_title: str = ''
    bw_genre: Genre | None = None
    bw_series: str | None = None
    bw_label: str | None = None
    bw_publisher: str | None = None
    bw_update: date | None = None

    model_config = {'extra': 'ignore'}

    @property
    def primary_key(self) -> str:
        return self.bw_uuid

    @model_validator(mode='after')
    def preprocess(self) -> Self:
        self.bw_title = Title(self.bw_title).normalize_title()
        return self

    @field_serializer('bw_update')
    def date_formatter(self, value: date | None) -> str | None:
        if value is None:
            return
        return value.isoformat()


class KoboInfo(BaseModel, RDB):
    kobo_uuid: str = Field(pattern=RegexConfig.regex_kobo)
    kobo_price: int = Field(default=0, ge=0)
    kobo_discount: int = Field(default=0, ge=0, le=100)
    kobo_title: str = ''
    kobo_update: date | None = None

    model_config = {'extra': 'ignore'}

    @property
    def primary_key(self) -> str:
        return self.kobo_uuid

    @model_validator(mode='after')
    def preprocess(self) -> Self:
        self.kobo_title = Title(self.kobo_title).normalize_title()
        return self

    @field_serializer('kobo_update')
    def date_formatter(self, value: date | None) -> str | None:
        if value is None:
            return
        return value.isoformat()


class EBJInfo(BaseModel, RDB):
    ebj_id: str = Field(pattern=RegexConfig.regex_ebj)
    ebj_price: int = Field(default=0, ge=0)
    ebj_discount: int = Field(default=0, ge=0, le=100)
    ebj_title: str = ''
    ebj_update: date | None = None

    @property
    def primary_key(self) -> str:
        return self.ebj_id

    @field_serializer('ebj_update')
    def date_formatter(self, value: date | None) -> str | None:
        if value is None:
            return
        return value.isoformat()


class YuriWordle(BaseModel):
    title: str
    vote: str
    rank: str
    books: str
    real: str
    anime: str
    author: str
    date: str
    conti: str
    publisher: str
    url: str
    furigana: str

    model_config = {'extra': 'ignore'}
