import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import discord
import pytest

from app import andaluhbot as ab

BOT_USER = SimpleNamespace(id=1, name="andaluh")


def http_error(cls=discord.HTTPException, status=400):
    return cls(MagicMock(status=status, reason="error"), "error")


def make_webhook(user=BOT_USER, token="token"):
    return SimpleNamespace(user=user, token=token, send=AsyncMock())


def make_interaction(manage_webhooks=True, existing=(), created=None):
    channel = MagicMock(spec=discord.TextChannel, id=10)
    channel.webhooks = AsyncMock(return_value=list(existing))
    channel.create_webhook = AsyncMock(return_value=created or make_webhook())
    interaction = MagicMock(channel=channel)
    interaction.app_permissions.manage_webhooks = manage_webhooks
    interaction.user.display_name = "Lola"
    interaction.response.defer = AsyncMock()
    interaction.response.send_message = AsyncMock()
    interaction.followup.send = AsyncMock()
    return interaction


def run_andaluh(interaction, text="Hola casas", variant=None):
    asyncio.run(ab.andaluh.callback(interaction, text, variant))


def replies(interaction):
    """Public and private replies of the bot, in order."""
    calls = interaction.followup.send.await_args_list
    return [(call.args[0], call.kwargs.get("ephemeral", False)) for call in calls]


@pytest.fixture(autouse=True)
def bot_user(monkeypatch):
    ab.webhooks.clear()
    monkeypatch.setattr(ab.bot._connection, "user", BOT_USER)


def test_transliterates_with_variants():
    assert ab.transliterate("Hola casas") == "Ola caçâ"
    assert ab.transliterate("Hola casas", "z") == "Ola cazâ"


@pytest.mark.parametrize(
    "kept",
    [
        "<:risas_locas:123456789012345678>",
        "<a:risas:123456789012345678>",
        "<@123456789012345678>",
        "<@&123456789012345678>",
        "<#123456789012345678>",
        "<t:1700000000:R>",
        "</casas viejas:123456789012345678>",
        "`git status`",
        "```py\nprint('hasta luego')\n```",
        "https://andaluh.es/?texto=hola&x=casas",
        "@everyone",
    ],
)
def test_keeps_links_and_discord_syntax(kept):
    assert ab.transliterate(f"Hola {kept} casas") == f"Ola {kept} caçâ"


@pytest.mark.parametrize("text", ["tesla " * 700, "a" * 4500, "tesla\n" * 700])
def test_long_texts_are_split_without_losing_anything(text):
    chunks = ab.split_message(text)
    assert len(chunks) > 1
    assert all(0 < len(chunk) <= ab.MAX_MESSAGE for chunk in chunks)
    assert "".join("".join(chunks).split()) == "".join(text.split())


def test_blank_text_has_no_messages():
    assert ab.split_message("  \n ") == []


def test_nobody_can_ping_everyone_or_roles(monkeypatch):
    # A real webhook, to see what is sent to Discord
    execute = AsyncMock()
    adapter = "discord.webhook.async_.AsyncWebhookAdapter.execute_webhook"
    monkeypatch.setattr(adapter, execute)
    webhook = discord.Webhook.from_state(
        {"id": "5", "type": 1, "token": "token"}, state=ab.bot._connection
    )
    asyncio.run(webhook.send("@everyone"))
    payload = execute.await_args.kwargs["payload"]
    assert payload["content"] == "@everyone"
    assert payload["allowed_mentions"]["parse"] == ["users"]


def test_replies_directly_without_the_permission():
    interaction = make_interaction(manage_webhooks=False)
    run_andaluh(interaction)
    interaction.channel.create_webhook.assert_not_awaited()
    assert replies(interaction) == [("Ola caçâ", False)]


def test_posts_as_the_user_and_creates_the_webhook_only_once():
    webhook = make_webhook()
    interaction = make_interaction(created=webhook)
    run_andaluh(interaction)
    run_andaluh(interaction)
    interaction.channel.create_webhook.assert_awaited_once()
    assert webhook.send.await_count == 2
    assert webhook.send.await_args.args == ("Ola caçâ",)
    assert webhook.send.await_args.kwargs["username"] == "Lola"
    assert replies(interaction) == [(ab.DONE, True)] * 2


def test_reuses_its_own_webhook_and_not_those_of_others():
    other = make_webhook(user=SimpleNamespace(id=2, name="other"))
    own = make_webhook()
    interaction = make_interaction(existing=[other, own])
    run_andaluh(interaction)
    interaction.channel.create_webhook.assert_not_awaited()
    other.send.assert_not_awaited()
    own.send.assert_awaited_once()


def test_recreates_a_deleted_webhook():
    deleted, new = make_webhook(), make_webhook()
    deleted.send.side_effect = http_error(discord.NotFound, 404)
    ab.webhooks[10] = deleted
    interaction = make_interaction(created=new)
    run_andaluh(interaction)
    new.send.assert_awaited_once()
    assert replies(interaction) == [(ab.DONE, True)]


def test_gives_up_if_the_new_webhook_does_not_work_either():
    webhook = make_webhook()
    webhook.send.side_effect = http_error(discord.NotFound, 404)
    interaction = make_interaction(created=webhook)
    run_andaluh(interaction)
    assert webhook.send.await_count == 1
    assert replies(interaction) == [(ab.NO_WEBHOOK, True), ("Ola caçâ", False)]


def test_replies_directly_if_the_webhook_fails_halfway():
    webhook = make_webhook()
    webhook.send.side_effect = [None, http_error()]
    interaction = make_interaction(created=webhook)
    run_andaluh(interaction, "a" * 2500)
    # Only what was not sent yet
    assert replies(interaction) == [(ab.NO_WEBHOOK, True), ("a" * 500, False)]


def test_blank_text_is_explained():
    interaction = make_interaction()
    run_andaluh(interaction, "   ")
    interaction.response.send_message.assert_awaited_once_with(
        ab.NO_TEXT, ephemeral=True
    )


@pytest.mark.parametrize(
    "content, answer", [("Hola casas", "Ola caçâ"), ("", ab.NO_TEXT)]
)
def test_message_command_is_private(content, answer):
    interaction = make_interaction()
    message = SimpleNamespace(content=content)
    asyncio.run(ab.andaluh_message.callback(interaction, message))
    interaction.response.send_message.assert_awaited_once_with(answer, ephemeral=True)


@pytest.mark.parametrize("answered", [True, False])
def test_unexpected_errors_are_explained(answered):
    interaction = make_interaction()
    interaction.response.is_done = lambda: answered
    asyncio.run(
        ab.on_command_error(interaction, discord.app_commands.AppCommandError())
    )
    send = interaction.followup.send if answered else interaction.response.send_message
    send.assert_awaited_once_with(ab.FAILED, ephemeral=True)


def test_starts_even_if_the_commands_cannot_be_synced(monkeypatch):
    monkeypatch.setattr(ab.bot.tree, "sync", AsyncMock(side_effect=http_error()))
    asyncio.run(ab.bot.setup_hook())
    ab.bot.tree.sync.assert_awaited_once()


def test_registers_both_commands():
    kinds = discord.AppCommandType.chat_input, discord.AppCommandType.message
    names = [[c.name for c in ab.bot.tree.get_commands(type=kind)] for kind in kinds]
    assert names == [["andaluh"], ["Andalûh EPA"]]


def test_missing_token_is_explained(monkeypatch):
    monkeypatch.setattr(ab, "load_dotenv", lambda: None)
    monkeypatch.delenv("DISCORD_TOKEN", raising=False)
    with pytest.raises(SystemExit, match="DISCORD_TOKEN"):
        ab.main()
