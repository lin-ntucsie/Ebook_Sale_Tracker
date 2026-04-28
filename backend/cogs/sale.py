import logging
import os
from collections import Counter

import discord
import dotenv
from discord.ext import commands, tasks
from pydantic_core import ValidationError

from utils import ebooks
from utils.configs import TimeConfig
from utils.data import Table, TableEnum
from utils.types import Book, BWInfo, EBJInfo, KoboInfo


class Sale(commands.Cog, Table):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

        dotenv.load_dotenv()
        self.sheet_key = os.environ['SHEET_KEY']
        self.sheet_id = os.environ['SHEET_ID']

        self.update_bw_uuid.start()
        self.update_bw_info.start()

        self.update_kobo_uuid.start()
        self.update_kobo_info.start()

        self.update_ebj_id.start()
        self.update_ebj_info.start()

    async def cog_unload(self) -> None:
        self.update_bw_uuid.cancel()
        self.update_bw_info.cancel()

        self.update_kobo_uuid.cancel()
        self.update_kobo_info.cancel()

        self.update_ebj_id.cancel()
        self.update_ebj_info.cancel()

        return await super().cog_unload()

    @commands.command()
    @commands.is_owner()
    async def integral(self, ctx: commands.Context[commands.Bot]) -> None:
        for table_name in TableEnum:
            try:
                data_table = await self.fetch_table(table_name)
                match table_name:
                    case TableEnum.asin:
                        continue
                    case TableEnum.bw:
                        sub_key = [b.bw_uuid for b in data_table.values()]
                    case TableEnum.kobo:
                        sub_key = [b.kobo_uuid for b in data_table.values()]
                    case TableEnum.ebj:
                        sub_key = [b.ebj_id for b in data_table.values()]
                counter = Counter(sub_key)
                duplicate = list(
                    filter(lambda x: x[0] is not None and x[1] > 1, counter.most_common())
                )
                if duplicate:
                    raise ValueError(
                        f'### In {str(table_name)}\n{"\n".join(map(lambda x: str(x[0]), duplicate))}'
                    )
            except (ValueError, ValidationError) as e:
                logging.error(repr(e))
                await ctx.send(str(e))

    async def init_bw_data(self) -> ebooks.BW:
        asin_table = await self.fetch_table(TableEnum.asin)
        book_table = await self.load_table('db_book_table.json', Book)
        bw_uuid_table = await self.fetch_table(TableEnum.bw)
        bw_info_table = await self.load_table('db_bw_info_table.json', BWInfo)

        return ebooks.BW(asin_table, book_table, bw_uuid_table, bw_info_table)

    @commands.command()
    @commands.is_owner()
    async def bw_uuid(self, ctx: commands.Context[commands.Bot]) -> None:
        await ctx.send('Please wait for a while')
        bw = await self.init_bw_data()
        massage = await bw.bw_uuid_message()
        await ctx.send(massage)

    @tasks.loop(time=TimeConfig.update_bw_uuid_time)
    async def update_bw_uuid(self) -> None:
        bw = await self.init_bw_data()
        massage = await bw.bw_uuid_message()

        try:
            app_info = await self.bot.application_info()
            await app_info.owner.send(massage)
        except discord.Forbidden:
            logging.error('Cannot send DM: User has DMs disabled or blocked the bot.')
        except discord.errors.HTTPException as e:
            logging.error(f'{e} with the following message\n{massage}')

    @tasks.loop(time=TimeConfig.update_bw_info_time)
    async def update_bw_info(self) -> None:
        bw = await self.init_bw_data()
        await bw.check_bw_info()

    @commands.command()
    @commands.is_owner()
    async def bw_info(self, ctx: commands.Context[commands.Bot], arg: int | None) -> None:
        await ctx.send('Please wait for a while')
        bw = await self.init_bw_data()
        await bw.check_bw_info(arg)
        await ctx.send('Finish fetching BW price data')

    async def init_kobo_data(self) -> ebooks.Kobo:
        asin_table = await self.fetch_table(TableEnum.asin)
        book_table = await self.load_table('db_book_table.json', Book)
        bw_info_table = await self.load_table('db_bw_info_table.json', BWInfo)
        kobo_uuid_table = await self.fetch_table(TableEnum.kobo)
        kobo_info_table = await self.load_table('db_kobo_info_table.json', KoboInfo)

        return ebooks.Kobo(asin_table, book_table, bw_info_table, kobo_uuid_table, kobo_info_table)

    @tasks.loop(time=TimeConfig.update_kobo_uuid_time)
    async def update_kobo_uuid(self) -> None:
        kobo = await self.init_kobo_data()
        massage = await kobo.kobo_uuid_message()

        try:
            app_info = await self.bot.application_info()
            await app_info.owner.send(massage)
        except discord.Forbidden:
            logging.error('Cannot send DM: User has DMs disabled or blocked the bot.')
        except discord.errors.HTTPException as e:
            logging.error(f'{e} with the following message\n{massage}')

    @commands.command()
    @commands.is_owner()
    async def kobo_uuid(self, ctx: commands.Context[commands.Bot]) -> None:
        await ctx.send('Please wait for a while')
        kobo = await self.init_kobo_data()
        massage = await kobo.kobo_uuid_message()
        await ctx.send(massage)

    @tasks.loop(time=TimeConfig.update_kobo_info_time)
    async def update_kobo_info(self) -> None:
        kobo = await self.init_kobo_data()
        await kobo.check_kobo_info()

    @commands.command()
    @commands.is_owner()
    async def kobo_info(self, ctx: commands.Context[commands.Bot], arg: int | None) -> None:
        await ctx.send('Please wait for a while')
        kobo = await self.init_kobo_data()
        await kobo.check_kobo_info(arg)
        await ctx.send('Finish fetching Kobo price data')

    async def init_ebj_data(self) -> ebooks.EBJ:
        asin_table = await self.fetch_table(TableEnum.asin)
        book_table = await self.load_table('db_book_table.json', Book)
        bw_info_table = await self.load_table('db_bw_info_table.json', BWInfo)
        ebj_id_table = await self.fetch_table(TableEnum.ebj)
        ebj_info_table = await self.load_table('db_ebj_info_table.json', EBJInfo)

        return ebooks.EBJ(asin_table, book_table, bw_info_table, ebj_id_table, ebj_info_table)

    @tasks.loop(time=TimeConfig.update_ebj_id_time)
    async def update_ebj_id(self) -> None:
        ebj = await self.init_ebj_data()
        massage, view = await ebj.ebj_id_message()

        try:
            app_info = await self.bot.application_info()
            if view is None:
                await app_info.owner.send(massage)
            else:
                await app_info.owner.send(content=massage, view=view)
        except discord.Forbidden:
            logging.error('Cannot send DM: User has DMs disabled or blocked the bot.')
        except discord.errors.HTTPException as e:
            logging.error(f'{e} with the following message\n{massage}')

    @commands.command()
    @commands.is_owner()
    async def ebj_id(self, ctx: commands.Context[commands.Bot]) -> None:
        await ctx.send('Please wait for a while')
        ebj = await self.init_ebj_data()
        massage, view = await ebj.ebj_id_message()
        if view is None:
            await ctx.send(massage)
        else:
            await ctx.send(content=massage, view=view)

    @tasks.loop(time=TimeConfig.update_ebj_info_time)
    async def update_ebj_info(self) -> None:
        ebj = await self.init_ebj_data()
        await ebj.check_ebj_info()

    @commands.command()
    @commands.is_owner()
    async def ebj_info(self, ctx: commands.Context[commands.Bot], arg: int | None) -> None:
        await ctx.send('Please wait for a while')
        ebj = await self.init_ebj_data()
        await ebj.check_ebj_info(arg)
        await ctx.send('Finish fetching ebooksjapan price data')


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(Sale(bot))
