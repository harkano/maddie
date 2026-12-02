# bot.py
import os
import discord
import json
import logging
from datetime import datetime, timezone

from dotenv import load_dotenv
from moves import get_moves
from parse import mad_parse
from command_handler import plain_command_handler, embed_command_handler
from config_interactions import get_dicedisplay
from discord.ext import commands, tasks
import stats_db

# --- Configure Logging ---
logger = logging.getLogger('discord')
logger.setLevel(logging.INFO)
handler = logging.FileHandler(filename='discord.log', encoding='utf-8', mode='a')
handler.setFormatter(logging.Formatter('%(asctime)s:%(levelname)s:%(name)s: %(message)s'))
logger.addHandler(handler)

load_dotenv()
TOKEN = os.getenv('DISCORD_TOKEN')

# Enable intents for discord.py 2.0+
# Note: Verified bots (100+ servers) cannot request privileged message_content
# unless explicitly approved in the Discord Developer Portal. Slash commands,
# buttons, DMs, and @mention messages work without it.
intents = discord.Intents.default()
intents.message_content = os.getenv('ENABLE_MESSAGE_CONTENT', '').lower() == 'true'

# We use commands.Bot now, which inherits from discord.Client,
# so we can use bot.tree.command (Slash commands) seamlessly alongside ! commands.
bot = commands.Bot(command_prefix="!", intents=intents)

_commands_loaded = False
_started_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@tasks.loop(seconds=60)
async def _stats_heartbeat():
    stats_db.update_bot_status({
        "last_heartbeat": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "latency_ms": round(bot.latency * 1000) if bot.latency else 0,
        "guild_count": len(bot.guilds),
    })


@bot.event
async def on_ready():
    global _commands_loaded
    stats_db.init_db()
    guild_count, channel_count = stats_db.sync_guilds_and_channels(bot.guilds)
    logger.info(f'{bot.user} connected to {guild_count} server(s) ({channel_count} channel(s) cached).')

    synced_count = 0
    if not _commands_loaded:
        # Register the cog module dynamically
        try:
            # Load maddie_slash correctly
            import maddie_slash
            if hasattr(maddie_slash, 'setup'):
                await maddie_slash.setup(bot)

            import generated_commands
            if hasattr(generated_commands, 'setup'):
                generated_commands.setup(bot)

            synced = await bot.tree.sync()
            synced_count = len(synced)
            _commands_loaded = True
            logger.info(f"Synced {synced_count} slash command(s)")
        except Exception as e:
            logger.error(f"Failed to setup or sync slash commands: {e}")

    status_payload = {
        "bot_name": str(bot.user),
        "started_at": _started_at,
        "last_heartbeat": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "latency_ms": round(bot.latency * 1000) if bot.latency else 0,
        "guild_count": guild_count,
    }
    if synced_count:
        status_payload["slash_command_count"] = synced_count
    stats_db.update_bot_status(status_payload)

    if not _stats_heartbeat.is_running():
        _stats_heartbeat.start()


@bot.event
async def on_guild_join(guild):
    stats_db.upsert_guild(guild)
    stats_db.update_bot_status({"guild_count": len(bot.guilds)})
    logger.info(f"Joined server: {guild.name} ({guild.id})")


@bot.event
async def on_guild_remove(guild):
    stats_db.mark_guild_removed(guild.id)
    stats_db.update_bot_status({"guild_count": len(bot.guilds)})
    logger.info(f"Removed from server: {guild.name} ({guild.id})")


@bot.event
async def on_interaction(interaction: discord.Interaction):
    data = interaction.data or {}
    guild_id = interaction.guild.id if interaction.guild else None
    guild_name = interaction.guild.name if interaction.guild else "Direct Message"
    channel_id = interaction.channel.id if interaction.channel else interaction.channel_id
    channel_name = getattr(interaction.channel, "name", None) or ("DM" if guild_id is None else None)
    user_id = interaction.user.id if interaction.user else None
    user_name = interaction.user.display_name if interaction.user else None

    if interaction.type == discord.InteractionType.application_command:
        cmd_name = f"/{data.get('name', 'unknown')}"
        options = data.get("options")
        stats_db.log_command_event(
            command_type="slash",
            command_name=cmd_name,
            guild_id=guild_id,
            guild_name=guild_name,
            channel_id=channel_id,
            channel_name=channel_name,
            user_id=user_id,
            user_name=user_name,
            details=options,
        )
    elif interaction.type == discord.InteractionType.component:
        cmd_name = data.get("custom_id", "component")
        values = data.get("values")
        stats_db.log_command_event(
            command_type="component",
            command_name=cmd_name,
            guild_id=guild_id,
            guild_name=guild_name,
            channel_id=channel_id,
            channel_name=channel_name,
            user_id=user_id,
            user_name=user_name,
            details=values,
        )
    elif interaction.type == discord.InteractionType.modal_submit:
        cmd_name = data.get("custom_id", "modal")
        stats_db.log_command_event(
            command_type="modal",
            command_name=cmd_name,
            guild_id=guild_id,
            guild_name=guild_name,
            channel_id=channel_id,
            channel_name=channel_name,
            user_id=user_id,
            user_name=user_name,
        )


def _record_prefix_command(message):
    parts = message.content.strip().split(None, 1)
    cmd_name = parts[0].lower() if parts else "!"
    args_text = parts[1] if len(parts) > 1 else None
    guild_id = message.guild.id if message.guild else None
    guild_name = message.guild.name if message.guild else "Direct Message"
    channel_id = message.channel.id if message.channel else None
    channel_name = getattr(message.channel, "name", None) or ("DM" if guild_id is None else None)
    stats_db.log_command_event(
        command_type="prefix",
        command_name=cmd_name,
        guild_id=guild_id,
        guild_name=guild_name,
        channel_id=channel_id,
        channel_name=channel_name,
        user_id=message.author.id if message.author else None,
        user_name=message.author.display_name if message.author else None,
        details=args_text,
    )


def msg_log_line(message):
    if message.guild is not None:
        return message.guild.name + "|" + message.channel.name + "|" + message.author.name + "|" + message.content
    else:
        return "[Direct Message]" + "|" + message.author.name + "|" + message.content

#Listen for messages
@bot.event
async def on_message(message):
    if message.author == bot.user:
        return

    # Since we are using commands.Bot, we MUST process commands
    # so that the discord.py library can handle events if we ever use `@bot.command`
    await bot.process_commands(message)

    # handle help and all of the playbook interactions
    if message.content.startswith("!"):
        response = plain_command_handler(message)

        if response:
            _record_prefix_command(message)
            logger.info(msg_log_line(message))
            # The plain_command_handler might return a string or sometimes dict depending on execution
            if isinstance(response, str):
                await message.channel.send(response)
            else:
                await message.channel.send(content=str(response))
            return

        response = embed_command_handler(message)

        if response:
            _record_prefix_command(message)
            logger.info(msg_log_line(message))
            if isinstance(response, discord.Embed):
                await message.channel.send(embed=response)
            else:
                await message.channel.send(content=str(response))
            return

    #answer a call for help
    if message.content.startswith("!help"):
        _record_prefix_command(message)
        logger.info(msg_log_line(message))
        with open("help", "r", encoding="utf-8") as help_file:
            response = help_file.read()

        await message.author.send(response)
        await message.channel.send("I have sent help to your PMs.")
        return

    #list moves#
    if message.content.startswith("!"):
        move_list = get_moves(message)
        if move_list:
            _record_prefix_command(message)
            if isinstance(move_list, str):
                await message.channel.send(move_list)
        #remember generic ! should always be last in the tree#
        else:
            response = mad_parse(message)
            if response:
                _record_prefix_command(message)
                logger.info(msg_log_line(message))
                (embed_response, addendum) = response

                if addendum is not None:
                    await message.channel.send(content=addendum, embed=embed_response)
                else:
                    await message.channel.send(embed=embed_response)
            else:
                logger.info('no match found for ' + message.content)

bot.run(TOKEN)
