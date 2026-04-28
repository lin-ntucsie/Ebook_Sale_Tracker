import os
from collections.abc import Mapping
from typing import Final

from bs4 import Tag
from selenium import webdriver
from selenium.webdriver.remote.webdriver import WebDriver as RemoteWebDriver


class Analyzer:
    def __init__(self, tag: Tag) -> None:
        self.tag: Final = tag

    def get_text[T](self, selector: str, default: T = None) -> str | T:
        tag = self.tag.select_one(selector)
        return default if tag is None else tag.get_text()

    def get_attr[T](self, name: str, attr: str, default: T = None) -> str | T:
        tag = self.tag.find(name, {attr: True})
        if tag is None:
            return default

        attribute = tag.get(attr)
        if isinstance(attribute, str):
            return attribute
        elif isinstance(attribute, list) and attribute:
            return attribute[0]
        return default


class Scraper:
    @staticmethod
    def get_request_header(referer: str | None = None) -> Mapping[str, str]:
        if referer is None:
            referer = 'https://www.google.com/'
        return {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36 Edg/143.0.0.0',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
            'Accept-Language': 'ja,zh-TW;q=0.9,zh;q=0.8,en;q=0.7,en-GB;q=0.6,en-US;q=0.5',
            'Referer': referer,
            'Accept-Encoding': 'gzip, deflate, br, zstd',
            'Cache-Control': 'no-cache',
        }

    @staticmethod
    def get_webdriver() -> RemoteWebDriver:
        is_local_webdriver = os.getenv('DRIVER_PATH') is not None
        if is_local_webdriver:
            from selenium.webdriver.chrome.options import Options
            from selenium.webdriver.chrome.service import Service

            options = Options()
            options.add_argument('--headless')
            service = Service(executable_path=os.getenv('DRIVER_PATH'))
            driver = webdriver.Chrome(service=service, options=options)
        else:
            from selenium.webdriver.firefox.options import Options
            from selenium.webdriver.firefox.service import Service

            options = Options()
            options.add_argument('--headless')
            options.add_argument('--disk-cache-size=0')
            service = Service()
            driver = webdriver.Firefox(service=service, options=options)

        return driver
