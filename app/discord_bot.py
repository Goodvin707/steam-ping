from __future__ import annotations

import logging

import discord
from discord import app_commands

from app.logic import escape_md
from app.service import add_friend, announce_if_needed, poll_once, remove_friend

log = logging.getLogger(__name__)


def build_bot(ctx) -> discord.Client:
    bot = SteamPingBot(ctx)
    ctx.notifier.bot = bot
    if ctx.hub is not None:
        ctx.hub.attach_bot(bot)
    return bot


class SteamPingBot(discord.Client):
    def __init__(self, ctx):
        super().__init__(
            intents=discord.Intents.default(),
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="Steam libraries",
            ),
        )
        self.ctx = ctx
        self.tree = app_commands.CommandTree(self)
        self._synced_guilds: set[int] = set()
        _register(self)

    async def setup_hook(self) -> None:
        try:
            synced = await self.tree.sync()
            log.info(
                "Commands synced globally: %s. On a new server they can take up to an hour to appear.",
                len(synced),
            )
        except discord.HTTPException:
            log.exception("Could not register global commands")
        guild_id = self.ctx.settings.discord_guild_id
        if guild_id:
            await self._sync_guild(int(guild_id))

    async def on_ready(self) -> None:
        log.info("Discord: logged in as %s", self.user)
        self.ctx.discord_error = None
        if self.ctx.hub is not None:
            await self.ctx.hub.adopt_primary(self)
        for guild in self.guilds:
            await self._sync_guild(int(guild.id))
        try:
            await _deliver_ready(self.ctx)
        except Exception:
            log.exception("Did not send the queue after connecting to Discord")

    async def on_guild_join(self, guild: discord.Guild) -> None:
        await self._sync_guild(int(guild.id))
        log.info("Bot joined server %s. Its profile list and snapshots are its own.", guild.id)

    async def _sync_guild(self, guild_id: int) -> None:
        if guild_id in self._synced_guilds:
            return
        guild = discord.Object(id=guild_id)
        self.tree.copy_global_to(guild=guild)
        try:
            synced = await self.tree.sync(guild=guild)
        except discord.HTTPException:
            log.exception("Could not register commands on server %s", guild_id)
            return
        self._synced_guilds.add(guild_id)
        log.info("Commands updated on server %s: %s", guild_id, len(synced))


def _register(bot: SteamPingBot) -> None:
    tree = bot.tree

    @tree.command(name="watch", description="Watch a friend's Steam library")
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_guild=True)
    @app_commands.describe(steam="Profile link, vanity, or SteamID64")
    async def watch(interaction: discord.Interaction, steam: str) -> None:
        await interaction.response.defer(ephemeral=True)
        scope = await _scope(bot, interaction)
        try:
            friend = await add_friend(scope, steam)
        except Exception as exc:
            await interaction.followup.send(f"Did not add: {exc}", ephemeral=True)
            return
        report = await _safe_poll(scope)
        await interaction.followup.send(
            (
                f"Watching **{friend['persona_name']}**. "
                "Checks continue on their own: a message goes out when a new game appears.\n"
                f"{report}"
            ),
            ephemeral=True,
        )

    @tree.command(name="unwatch", description="Stop watching a profile")
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_guild=True)
    @app_commands.describe(steam="Name from the list, link, or SteamID64")
    async def unwatch(interaction: discord.Interaction, steam: str) -> None:
        await interaction.response.defer(ephemeral=True)
        scope = await _scope(bot, interaction)
        try:
            name = await remove_friend(scope, steam)
        except Exception as exc:
            await interaction.followup.send(f"Did not remove: {exc}", ephemeral=True)
            return
        await interaction.followup.send(f"No longer watching **{name}**.", ephemeral=True)

    @tree.command(name="list", description="Show who the bot is watching")
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_guild=True)
    async def list_friends(interaction: discord.Interaction) -> None:
        scope = await _scope(bot, interaction)
        friends = await scope.db.list_friends()
        if not friends:
            await interaction.response.send_message(
                "This server's list is empty. Add a friend with /watch.",
                ephemeral=True,
            )
            return
        lines = []
        for friend in friends[:25]:
            mark = "example" if friend["is_demo"] else ("watching" if friend["baseline_done"] else "not checked yet")
            error = f" - {friend['last_error']}" if friend["last_error"] else ""
            lines.append(f"• **{friend['persona_name']}** ({mark}){error}")
        extra = len(friends) - len(lines)
        if extra > 0:
            lines.append(f"• and {extra} more")
        await interaction.response.send_message("\n".join(lines), ephemeral=True)

    @tree.command(name="channel", description="Post notifications in this channel")
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_guild=True)
    async def channel(interaction: discord.Interaction) -> None:
        current = interaction.channel
        if current is None or interaction.guild is None or not hasattr(current, "send"):
            await interaction.response.send_message("Run this command in a text channel on the server.", ephemeral=True)
            return
        me = interaction.guild.me
        if me is None:
            await interaction.response.send_message("I cannot see my role on the server.", ephemeral=True)
            return
        perms = current.permissions_for(me)
        if not perms.send_messages or not perms.embed_links:
            await interaction.response.send_message(
                "In this channel I need permission to send messages and embed links.",
                ephemeral=True,
            )
            return
        scope = await _scope(bot, interaction)
        await scope.db.set_setting("notify_channel_id", str(current.id))
        note = await announce_if_needed(scope)
        follow = note or "New games for this server will arrive here on their own."
        await interaction.response.send_message(
            f"I will post here on my own: {current.mention}. {follow}",
            ephemeral=True,
        )
        await scope.notifier.deliver_pending()

    @tree.command(name="check", description="Check libraries right now")
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_guild=True)
    async def check(interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)
        scope = await _scope(bot, interaction)
        text = await _safe_poll(scope)
        await interaction.followup.send(text, ephemeral=True)

    @tree.command(name="status", description="Bot state and the last check")
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_guild=True)
    async def status(interaction: discord.Interaction) -> None:
        scope = await _scope(bot, interaction)
        friends = await scope.db.list_friends()
        live = sum(1 for friend in friends if not friend["is_demo"])
        channel_id = await scope.notifier._channel_id()
        where = await scope.notifier.destination()
        destination = {
            "discord": f"channel <#{channel_id}>",
            "webhook": "webhook",
            "panel": "this server's channel is not set",
        }[where]
        steam = "key is set" if scope.settings.steam_enabled else "no key"
        server = escape_md(interaction.guild.name) if interaction.guild is not None else "this server"
        await interaction.response.send_message(
            (
                f"Server \"{server}\": its own list and its own snapshots.\n"
                f"Steam: {steam}. Live profiles here: {live}.\n"
                f"Where I post: {destination}.\n"
                f"Interval: {scope.settings.poll_interval_seconds} s."
            ),
            ephemeral=True,
        )

    @tree.command(name="test", description="Send a test message to the notification channel")
    @app_commands.guild_only()
    @app_commands.default_permissions(manage_guild=True)
    async def test(interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)
        scope = await _scope(bot, interaction)
        text = await scope.notifier.send_test()
        await interaction.followup.send(text, ephemeral=True)


async def _scope(bot: SteamPingBot, interaction: discord.Interaction):
    guild = interaction.guild
    if guild is None:
        return bot.ctx
    return await bot.ctx.scope_for(guild.id)


async def _safe_poll(scope) -> str:
    try:
        report = await poll_once(scope)
    except Exception:
        log.exception("Check from the command failed")
        return "The check failed. Details are in the process log."
    return report.message(steam_enabled=scope.settings.steam_enabled)


async def _deliver_ready(ctx) -> None:
    scopes = [ctx]
    if ctx.hub is not None:
        scopes = await ctx.hub.scopes(ctx)
    for scope in scopes:
        await announce_if_needed(scope)
        await scope.notifier.deliver_pending()


async def run_bot(bot: discord.Client, token: str, ctx) -> None:
    try:
        await bot.start(token)
    except discord.LoginFailure:
        ctx.discord_error = "Discord rejected the token. Check DISCORD_TOKEN."
        log.error(ctx.discord_error)
    except Exception:
        ctx.discord_error = "The connection to Discord dropped."
        log.exception(ctx.discord_error)
