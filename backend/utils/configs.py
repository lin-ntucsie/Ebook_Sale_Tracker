import datetime as dt
from typing import Final


class TimeConfig:
    tz: Final = dt.timezone(offset=dt.timedelta(hours=8))

    update_kindle_time: Final = dt.time(hour=3, minute=0, tzinfo=tz)
    update_navi_time: Final = dt.time(hour=22, minute=0, tzinfo=tz)

    update_bw_uuid_time: Final = dt.time(hour=22, minute=0, tzinfo=tz)
    update_bw_info_time: Final = dt.time(hour=4, minute=0, tzinfo=tz)

    update_kobo_uuid_time: Final = dt.time(hour=22, minute=3, tzinfo=tz)
    update_kobo_info_time: Final = dt.time(hour=5, minute=30, tzinfo=tz)

    update_ebj_id_time: Final = dt.time(hour=22, minute=1, tzinfo=tz)
    update_ebj_info_time: Final = dt.time(hour=8, minute=0, tzinfo=tz)


class RegexConfig:
    regex_asin: Final = r'B[A-Z0-9]{9}'
    regex_bw: Final = r'de[0-9a-z]{8}-(?:[0-9a-z]{4}-){3}[0-9a-z]{12}'
    regex_kobo: Final = r'[a-z0-9]{32}'
    regex_ebj: Final = r'\d{6,7}/A\d{9}'
