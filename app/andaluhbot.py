#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# vim: ts=4
###
# Copyleft 2020 Andalugeeks
###

import logging
import os
import re

import discord
from andaluh import epa
from discord import Embed, Intents, Interaction, TextChannel, app_commands
from discord.ext import commands
from dotenv import load_dotenv

log = logging.getLogger("andaluhbot")

MAX_MESSAGE = 2000  # Discord's limit of characters per message

# Discord syntax that has to reach the chat untouched. Links, @mentions and
# #hashtags are already skipped by andaluh-py.
DISCORD_SYNTAX = re.compile(
    r"(```.*?```"  # Code blocks
    r"|``.+?``|`[^`\n]+`"  # Inline code
    r"|<a?:\w+:\d+>"  # Custom emojis
    r"|<t:-?\d+(?::[a-zA-Z])?>"  # Timestamps
    r"|<(?:@[!&]?|#)\d+>"  # Users, roles and channels
    r"|</[^<>\n]+:\d+>)",  # Slash commands
    re.DOTALL,
)

HELP = """
Guenâ! Çoy un bot trâccrîttôh Andalûh EPA. Dîppongo de lô çigientê comandô. Pruébalô:

``/andaluh`` Trâccribe Câtteyano -> Andalûh (EPA) uçando grafía integraora 'ç' o una de çûh bariantê de zezeo, seseo o heheo.
``Andalûh EPA`` Clic derexo en un mençahe > Aplicaçionê: trâccribe eçe mençahe y çolo lo bêh tú.

Çi quierê çabêh mâh çobre Andalûh y EPA:

👉 Nuêttra páhina web https://andaluh.es
👉 Trâccrîttôh online https://andaluh.es/transcriptor
👉 Teclao Andalûh EPA https://andaluh.es/teclado-andaluz
"""
DONE = "Tradûççión finiquitá!"
NO_WEBHOOK = "No e podío êccribîh con tu nombre, açí que rêppondo yo:"
NO_TEXT = "Eçe mençahe no tiene têtto que trâccribîh."
FAILED = "Argo a fayao. Prueba otra bêh dentro de un rato."
EMBED_COLOR = 0x5DBB41

# Discord bot instance. Nobody can use it to ping @everyone or a role.
bot = commands.Bot(
    command_prefix=commands.when_mentioned,
    help_command=None,
    intents=Intents.default(),
    allowed_mentions=discord.AllowedMentions(everyone=False, roles=False),
)
webhooks: dict[int, discord.Webhook] = {}  # By channel id


def transliterate(text: str, vaf: str = "ç") -> str:
    """Transliterate to Andalûh EPA, keeping links and Discord syntax."""
    parts = DISCORD_SYNTAX.split(text)
    # The pattern has one group, so the odd parts are the Discord syntax
    parts[::2] = [epa(part, vaf=vaf, escape_links=True) for part in parts[::2]]
    return "".join(parts)


def split_message(text: str) -> list[str]:
    """Split a text that is too long for one message, between words if possible."""
    chunks = []
    while len(text) > MAX_MESSAGE:
        cut = max(text.rfind(sep, 1, MAX_MESSAGE + 1) for sep in "\n ")
        if cut == -1:
            cut = MAX_MESSAGE
        chunks.append(text[:cut])
        text = text[cut:].lstrip()
    chunks.append(text)
    return [chunk for chunk in chunks if chunk.strip()]


@bot.event
async def setup_hook():
    try:
        await bot.tree.sync()
    except discord.HTTPException:
        log.exception("Could not sync the application commands")


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")


@bot.command(help="Sync bot tree")
@commands.is_owner()
async def sync(ctx: commands.Context):
    await bot.tree.sync()
    await ctx.send("Synced application commands")


@bot.command(help="Bot help")
async def help(ctx: commands.Context):
    await ctx.send(embed=Embed(description=HELP, color=EMBED_COLOR))


# Andaluh slash command
@bot.tree.command(description="Type in Spanish to get Andalûh EPA transliteration")
@app_commands.describe(
    text="Text to transliterate", variant="Transliterate using one of the variants"
)
@app_commands.choices(
    variant=[
        app_commands.Choice(name="Zezeo", value="z"),
        app_commands.Choice(name="Seseo", value="s"),
        app_commands.Choice(name="Heheo", value="h"),
    ]
)
async def andaluh(
    interaction: Interaction,
    text: app_commands.Range[str, 1, MAX_MESSAGE],
    variant: app_commands.Choice[str] = None,
):
    chunks = split_message(transliterate(text, variant.value if variant else "ç"))
    if not chunks:
        await interaction.response.send_message(NO_TEXT, ephemeral=True)
        return

    use_webhook = (
        isinstance(interaction.channel, TextChannel)
        and interaction.app_permissions.manage_webhooks
    )
    await interaction.response.defer(ephemeral=use_webhook)

    if use_webhook:
        chunks = await send_as_user(interaction, chunks)
        # This answers the deferred response, so only the user sees it
        await interaction.followup.send(NO_WEBHOOK if chunks else DONE, ephemeral=True)
    for chunk in chunks:
        await interaction.followup.send(chunk)


# Message command: right click on a message > Apps
@bot.tree.context_menu(name="Andalûh EPA")
async def andaluh_message(interaction: Interaction, message: discord.Message):
    chunks = split_message(transliterate(message.content)) or [NO_TEXT]
    await interaction.response.send_message(chunks[0], ephemeral=True)
    for chunk in chunks[1:]:
        await interaction.followup.send(chunk, ephemeral=True)


@bot.tree.error
async def on_command_error(
    interaction: Interaction, error: app_commands.AppCommandError
):
    log.error("Application command failed", exc_info=error)
    try:
        if interaction.response.is_done():
            await interaction.followup.send(FAILED, ephemeral=True)
        else:
            await interaction.response.send_message(FAILED, ephemeral=True)
    except discord.HTTPException:
        log.warning("Could not tell the user that the command failed")


async def get_webhook(channel: TextChannel) -> discord.Webhook:
    """Return the bot's webhook in a channel. It is created only once."""
    if channel.id not in webhooks:
        for webhook in await channel.webhooks():
            if webhook.token and webhook.user == bot.user:
                break
        else:
            webhook = await channel.create_webhook(name=bot.user.name)
        webhooks[channel.id] = webhook
    return webhooks[channel.id]


async def send_as_user(interaction: Interaction, chunks: list[str]) -> list[str]:
    """Send with the name and avatar of the user. Return what could not be sent."""
    channel, user = interaction.channel, interaction.user
    pending = list(chunks)
    try:
        while pending:
            cached = channel.id in webhooks
            webhook = await get_webhook(channel)
            try:
                await webhook.send(
                    pending[0],
                    username=user.display_name,
                    avatar_url=user.display_avatar.url,
                )
            except discord.NotFound:
                # Somebody deleted the webhook: forget it and create another one
                webhooks.pop(channel.id, None)
                if not cached:
                    raise
            else:
                pending.pop(0)
    except discord.HTTPException as error:
        log.warning("Could not use the webhook: %s %s", error.status, error.code)
    return pending


def main():
    load_dotenv()
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise SystemExit("DISCORD_TOKEN is not set. See README.md")
    bot.run(token, root_logger=True)


if __name__ == "__main__":
    # Discord secret token storage management
    # More info: https://realpython.com/how-to-make-a-discord-bot-python/
    main()
