import asyncio
import importlib
import logging
import os
import pkgutil
from types import ModuleType

import discord
import dotenv
from discord.ext import commands

intents = discord.Intents.all()
bot: commands.Bot = commands.Bot(command_prefix='$', intents=intents)

logging.basicConfig(
    level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s', datefmt='%H:%M:%S'
)


@bot.event
async def on_ready() -> None:
    slash = await bot.tree.sync()
    logging.info(f'{bot.user} start running')
    logging.info(f'Loading {len(slash)} slash commends')


@bot.command()
@commands.is_owner()
async def load(ctx: commands.Context[commands.Bot], extension: str) -> None:
    await bot.load_extension(f'cogs.{extension}')
    await ctx.send(f'Loaded {extension} done')


@bot.command()
@commands.is_owner()
async def unload(ctx: commands.Context[commands.Bot], extension: str) -> None:
    await bot.unload_extension(f'cogs.{extension}')
    await ctx.send(f'Unloaded {extension} done')


def reload_package(package: ModuleType) -> None:
    importlib.reload(package)
    for _, module_name, _ in pkgutil.walk_packages(package.__path__, package.__name__ + '.'):
        module = importlib.import_module(module_name)
        importlib.reload(module)


@bot.command()
@commands.is_owner()
async def reload(ctx: commands.Context[commands.Bot], extension: str) -> None:
    import utils

    reload_package(utils)

    if extension == 'all':
        for filename in os.listdir('./cogs'):
            if filename.endswith('.py') and filename != '__init__.py':
                await bot.reload_extension(f'cogs.{filename[:-3]}')
                await ctx.send(f'Reloaded {filename[:-3]} done')
    else:
        await bot.reload_extension(f'cogs.{extension}')
        await ctx.send(f'Reloaded {extension} done')


@bot.command()
@commands.is_owner()
async def sync(ctx: commands.Context[commands.Bot]) -> None:
    slash = await bot.tree.sync()
    await ctx.send(f'Loading {len(slash)} slash commends')


async def load_extensions() -> None:
    for filename in os.listdir('./cogs'):
        if filename.endswith('.py') and filename != '__init__.py':
            await bot.load_extension(f'cogs.{filename[:-3]}')


async def main() -> None:
    dotenv.load_dotenv()
    async with bot:
        await load_extensions()
        await bot.start(os.environ['API_KEY'])


if __name__ == '__main__':
    asyncio.run(main())
