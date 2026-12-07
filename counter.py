from discord.ext import commands

from app import App, Auth, command


class Counter(commands.Cog):
    def __init__(self, app: App):
        self.app: App = app

    async def get_count(self, init=0):
        async with self.app.config as config:
            return config.get_or('count', init).value(int)

    async def incr(self, delta=1, init=0):
        async with self.app.config as config:
            config['count'] = int(
                str(config.get_or('count', init).value(int))) + delta
        return self.app.config['count'].value(int)

    @command(help='Get the lily counter')
    async def lils(self, ctx) -> None:
        await ctx.send(await self.get_count())

    @command(help='Increment the lily counter', auth=Auth.TRUSTED)
    async def lilsplus(self, ctx) -> None:
        await ctx.send(str(await self.incr()))

    @command(help='Decrement the lily counter', auth=Auth.TRUSTED)
    async def lilsminus(self, ctx) -> None:
        await ctx.send(str(await self.incr(-1)))
