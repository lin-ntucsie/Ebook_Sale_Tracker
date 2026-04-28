import re
import unicodedata
from collections.abc import Sequence


class Title:
    def __init__(self, title: str) -> None:
        self._title = title

    def __str__(self) -> str:
        return self._title

    def remove_bracket(self, title: str | None = None) -> str:
        if title is None:
            title = self._title
        return re.sub(r'\s*【[^】]*】', '', re.sub(r'\s*\[[^]]*\]', '', title))

    def remove_label(self, title: str | None = None) -> str:
        if title is None:
            title = self._title
        pattern = r'\s*\((?![0-9１２３４５６７８９０]+)(?![上下中前後])[^()]*\)\s*(?!.*\([^()]*\))'
        return re.sub(pattern, '', title, count=1)

    def remove_label_full(self, title: str | None = None) -> str:
        if title is None:
            title = self._title
        pattern = (
            r'\s*（(?![0-9１２３４５６７８９０]+)(?![上下中前後])[^（）]*）\s*(?!.*（[^（）]*）)'
        )
        return re.sub(pattern, '', title, count=1)

    def normalize_title(self, title: str | None = None) -> str:
        if title is None:
            title = self._title
        return unicodedata.normalize('NFKC', self.remove_bracket(title))

    @staticmethod
    def compare_title(
        title: str,
        target: str | Sequence[str | None] | None = None,
        garbage: str | None = None,
    ) -> bool:
        if target is None:
            return False
        if garbage is None:
            garbage = ' ~〜\n'

        table = str.maketrans('', '', garbage)

        title = title.translate(table)
        if isinstance(target, str):
            return title == target.translate(table)

        result = False
        for t in target:
            if t is None:
                continue
            result |= title == t.translate(table)

        return result
