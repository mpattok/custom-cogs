import discord
from discord.ext import commands

class BridgeHelper(commands.Cog):
    def __init__(self, app):
        self.app = app
    @commands.Cog.listener()
    async def on_message(self, msg):
        if msg.webhook_id is not None:
            ctx = await self.app.bot.get_context(msg)
            await self.app.bot.invoke(ctx)
