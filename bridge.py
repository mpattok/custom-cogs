import discord
from discord.ext import commands

from app import App


class BridgeHelper(commands.Cog):
    def __init__(self, app: App):
        self.app: App = app

    @commands.Cog.listener()
    async def on_message(self, msg) -> None:
        if msg.webhook_id is not None:
            ctx = await self.app.bot.get_context(msg)
            await self.app.bot.invoke(ctx)
