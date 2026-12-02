import json
import logging
import os
import sqlite3
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

logger = logging.getLogger("discord")

BASE_DIR = os.path.dirname(os.path.realpath(__file__))
DEFAULT_DB_PATH = os.getenv("MADDIE_STATS_DB", os.path.join(BASE_DIR, "maddie_stats.db"))
DEFAULT_ADVENTURES_DIR = os.path.join(BASE_DIR, "adventures")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def _connect(db_path=None):
    path = db_path or DEFAULT_DB_PATH
    conn = sqlite3.connect(path, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path=None):
    """Initialize SQLite schema for Maddie Bot telemetry."""
    with _connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS guilds (
                guild_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                member_count INTEGER DEFAULT 0,
                joined_at TEXT,
                last_seen TEXT NOT NULL,
                active INTEGER DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS channels (
                channel_id TEXT PRIMARY KEY,
                guild_id TEXT,
                guild_name TEXT,
                name TEXT NOT NULL,
                last_seen TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS command_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                command_type TEXT NOT NULL,
                command_name TEXT NOT NULL,
                guild_id TEXT,
                guild_name TEXT,
                channel_id TEXT,
                channel_name TEXT,
                user_id TEXT,
                user_name TEXT,
                details TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_events_timestamp ON command_events(timestamp);
            CREATE INDEX IF NOT EXISTS idx_events_type ON command_events(command_type);
            CREATE INDEX IF NOT EXISTS idx_events_name ON command_events(command_name);
            CREATE INDEX IF NOT EXISTS idx_events_guild ON command_events(guild_id);

            CREATE TABLE IF NOT EXISTS bot_status (
                key TEXT PRIMARY KEY,
                value TEXT
            );

            CREATE TABLE IF NOT EXISTS character_activity (
                channel_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                interactions INTEGER DEFAULT 0,
                first_interaction_at TEXT,
                last_interaction_at TEXT,
                PRIMARY KEY (channel_id, user_id)
            );
            """
        )
        # Backfill character_activity once from existing command_events if empty
        existing_act = conn.execute("SELECT COUNT(*) FROM character_activity").fetchone()[0]
        if existing_act == 0:
            conn.execute(
                """
                INSERT INTO character_activity (channel_id, user_id, interactions, first_interaction_at, last_interaction_at)
                SELECT channel_id, user_id, COUNT(*), MIN(timestamp), MAX(timestamp)
                FROM command_events
                WHERE channel_id IS NOT NULL AND user_id IS NOT NULL
                GROUP BY channel_id, user_id
                """
            )


def update_bot_status(status_dict: dict, db_path=None):
    try:
        init_db(db_path)
        with _connect(db_path) as conn:
            conn.executemany(
                "INSERT INTO bot_status (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                [(str(k), str(v)) for k, v in status_dict.items()],
            )
    except Exception as exc:
        logger.error(f"stats_db.update_bot_status error: {exc}")


def sync_guilds_and_channels(guilds, db_path=None):
    """Sync all currently connected Discord guilds and their text channels."""
    try:
        init_db(db_path)
        now = _utc_now_iso()
        active_ids = []
        guild_rows = []
        channel_rows = []

        for g in guilds:
            gid = str(g.id)
            active_ids.append(gid)
            joined_at = None
            me = getattr(g, "me", None)
            if me and getattr(me, "joined_at", None):
                joined_at = me.joined_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            guild_rows.append((gid, g.name, getattr(g, "member_count", 0) or 0, joined_at, now))

            seen_channels = set()
            for ch in getattr(g, "channels", None) or getattr(g, "text_channels", None) or []:
                ch_id = str(ch.id)
                if ch_id not in seen_channels:
                    seen_channels.add(ch_id)
                    channel_rows.append((ch_id, gid, g.name, ch.name, now))
            for th in getattr(g, "threads", None) or []:
                th_id = str(th.id)
                if th_id not in seen_channels:
                    seen_channels.add(th_id)
                    channel_rows.append((th_id, gid, g.name, th.name, now))

        with _connect(db_path) as conn:
            conn.execute("UPDATE guilds SET active = 0")
            conn.executemany(
                """
                INSERT INTO guilds (guild_id, name, member_count, joined_at, last_seen, active)
                VALUES (?, ?, ?, ?, ?, 1)
                ON CONFLICT(guild_id) DO UPDATE SET
                    name = excluded.name,
                    member_count = excluded.member_count,
                    joined_at = COALESCE(excluded.joined_at, guilds.joined_at),
                    last_seen = excluded.last_seen,
                    active = 1
                """,
                guild_rows,
            )
            if channel_rows:
                conn.executemany(
                    """
                    INSERT INTO channels (channel_id, guild_id, guild_name, name, last_seen)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(channel_id) DO UPDATE SET
                        guild_id = excluded.guild_id,
                        guild_name = excluded.guild_name,
                        name = excluded.name,
                        last_seen = excluded.last_seen
                    """,
                    channel_rows,
                )
            # Backfill guild_id on legacy imported events matching connected server names
            conn.execute(
                """
                UPDATE command_events
                SET guild_id = (
                    SELECT g.guild_id FROM guilds g
                    WHERE g.name = command_events.guild_name
                    ORDER BY g.active DESC
                    LIMIT 1
                )
                WHERE guild_id IS NULL AND guild_name IS NOT NULL
                """
            )
        return len(guild_rows), len(channel_rows)
    except Exception as exc:
        logger.error(f"stats_db.sync_guilds_and_channels error: {exc}")
        return 0, 0


def upsert_guild(guild, db_path=None):
    try:
        init_db(db_path)
        now = _utc_now_iso()
        gid = str(guild.id)
        joined_at = None
        me = getattr(guild, "me", None)
        if me and getattr(me, "joined_at", None):
            joined_at = me.joined_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with _connect(db_path) as conn:
            conn.execute(
                """
                INSERT INTO guilds (guild_id, name, member_count, joined_at, last_seen, active)
                VALUES (?, ?, ?, ?, ?, 1)
                ON CONFLICT(guild_id) DO UPDATE SET
                    name = excluded.name,
                    member_count = excluded.member_count,
                    joined_at = COALESCE(excluded.joined_at, guilds.joined_at),
                    last_seen = excluded.last_seen,
                    active = 1
                """,
                (gid, guild.name, getattr(guild, "member_count", 0) or 0, joined_at, now),
            )
    except Exception as exc:
        logger.error(f"stats_db.upsert_guild error: {exc}")


def mark_guild_removed(guild_id, db_path=None):
    try:
        init_db(db_path)
        with _connect(db_path) as conn:
            conn.execute("UPDATE guilds SET active = 0 WHERE guild_id = ?", (str(guild_id),))
    except Exception as exc:
        logger.error(f"stats_db.mark_guild_removed error: {exc}")


def log_command_event(
    command_type: str,
    command_name: str,
    guild_id=None,
    guild_name=None,
    channel_id=None,
    channel_name=None,
    user_id=None,
    user_name=None,
    details=None,
    db_path=None,
):
    """Record a unified slash, prefix (!), component, or modal command event."""
    try:
        init_db(db_path)
        now = _utc_now_iso()
        details_str = None
        if details is not None:
            if isinstance(details, str):
                details_str = details[:500]
            else:
                details_str = json.dumps(details, ensure_ascii=False)[:500]

        gid = str(guild_id) if guild_id is not None else None
        cid = str(channel_id) if channel_id is not None else None
        uid = str(user_id) if user_id is not None else None

        with _connect(db_path) as conn:
            conn.execute(
                """
                INSERT INTO command_events (
                    timestamp, command_type, command_name,
                    guild_id, guild_name, channel_id, channel_name,
                    user_id, user_name, details
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    command_type,
                    command_name,
                    gid,
                    guild_name or ("Direct Message" if gid is None else None),
                    cid,
                    channel_name,
                    uid,
                    user_name,
                    details_str,
                ),
            )
            if cid and channel_name:
                conn.execute(
                    """
                    INSERT INTO channels (channel_id, guild_id, guild_name, name, last_seen)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(channel_id) DO UPDATE SET
                        guild_id = COALESCE(excluded.guild_id, channels.guild_id),
                        guild_name = COALESCE(excluded.guild_name, channels.guild_name),
                        name = excluded.name,
                        last_seen = excluded.last_seen
                    """,
                    (cid, gid, guild_name, channel_name, now),
                )
            if cid and uid:
                conn.execute(
                    """
                    INSERT INTO character_activity (
                        channel_id, user_id, interactions, first_interaction_at, last_interaction_at
                    ) VALUES (?, ?, 1, ?, ?)
                    ON CONFLICT(channel_id, user_id) DO UPDATE SET
                        interactions = character_activity.interactions + 1,
                        last_interaction_at = excluded.last_interaction_at
                    """,
                    (cid, uid, now, now),
                )
    except Exception as exc:
        logger.error(f"stats_db.log_command_event error: {exc}")


# --- Read / Analytics Queries (for dashboard & external scripts) ---


def _scan_local_characters(adventures_dir=None, channel_lookup=None, activity_lookup=None):
    """Scan local ./adventures/ directory for character sheets."""
    adv_dir = adventures_dir or DEFAULT_ADVENTURES_DIR
    channel_lookup = channel_lookup or {}
    activity_lookup = activity_lookup or {}
    characters = []
    playbook_counts = Counter()
    guild_char_counts = Counter()
    active_channels = 0

    if not os.path.exists(adv_dir):
        return {
            "characters": [],
            "playbook_counts": {},
            "guild_char_counts": {},
            "active_channels": 0,
        }

    for entry in os.listdir(adv_dir):
        if entry == "playbooks":
            continue
        channel_path = os.path.join(adv_dir, entry)
        if not os.path.isdir(channel_path):
            continue

        channel_has_chars = False
        ch_meta = channel_lookup.get(entry, {})
        guild_id = ch_meta.get("guild_id")
        guild_name = ch_meta.get("guild_name") or "Unknown Server"
        channel_name = ch_meta.get("name") or f"Channel {entry}"

        for filename in os.listdir(channel_path):
            if not filename.endswith(".json") or filename == "settings.json":
                continue
            file_path = os.path.join(channel_path, filename)
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    char_info = json.load(f)
            except Exception:
                continue

            if not isinstance(char_info, dict):
                continue

            channel_has_chars = True
            user_id = filename[:-5]
            is_replica = bool(char_info.get("replicate_key")) and "characterName" not in char_info

            mtime = datetime.fromtimestamp(os.path.getmtime(file_path), tz=timezone.utc).strftime("%Y-%m-%d %H:%M")
            act = activity_lookup.get((entry, user_id), {})
            interactions = act.get("interactions", 0)
            last_interaction_at = act.get("last_interaction_at") or ""

            if is_replica:
                target_channel = str(char_info.get("replicate_key"))
                characters.append(
                    {
                        "guild_id": guild_id,
                        "guild_name": guild_name,
                        "channel_id": entry,
                        "channel_name": channel_name,
                        "user_id": user_id,
                        "player_name": "Replica",
                        "character_name": f"Replica -> {target_channel}",
                        "playbook": "Replica",
                        "interactions": interactions,
                        "last_interaction_at": last_interaction_at,
                        "potential": 0,
                        "pending_advancements": 0,
                        "conditions_marked": 0,
                        "last_updated": mtime,
                        "is_replica": True,
                    }
                )
                continue

            playbook = str(char_info.get("playbook", "Unknown")).capitalize()
            playbook_counts[playbook] += 1
            if guild_id:
                guild_char_counts[guild_id] += 1

            conditions = char_info.get("conditions", {})
            conditions_marked = sum(1 for v in conditions.values() if v) if isinstance(conditions, dict) else 0

            characters.append(
                {
                    "guild_id": guild_id,
                    "guild_name": guild_name,
                    "channel_id": entry,
                    "channel_name": channel_name,
                    "user_id": user_id,
                    "player_name": char_info.get("playerName") or f"User {user_id}",
                    "character_name": char_info.get("characterName") or "Unknown",
                    "playbook": playbook,
                    "interactions": interactions,
                    "last_interaction_at": last_interaction_at,
                    "potential": char_info.get("potential", 0),
                    "pending_advancements": char_info.get("pendingAdvancements", 0),
                    "conditions_marked": conditions_marked,
                    "last_updated": mtime,
                    "is_replica": False,
                }
            )

        if channel_has_chars:
            active_channels += 1

    return {
        "characters": characters,
        "playbook_counts": dict(playbook_counts.most_common()),
        "guild_char_counts": dict(guild_char_counts),
        "active_channels": active_channels,
    }


def _get_channel_lookup(conn) -> dict:
    rows = conn.execute("SELECT channel_id, guild_id, guild_name, name FROM channels").fetchall()
    return {
        row["channel_id"]: {
            "guild_id": row["guild_id"],
            "guild_name": row["guild_name"],
            "name": row["name"],
        }
        for row in rows
    }


def _get_character_activity_lookup(conn) -> dict:
    rows = conn.execute(
        "SELECT channel_id, user_id, interactions, last_interaction_at FROM character_activity"
    ).fetchall()
    return {
        (row["channel_id"], row["user_id"]): {
            "interactions": row["interactions"],
            "last_interaction_at": row["last_interaction_at"] or "",
        }
        for row in rows
    }


def get_overview_stats(adventures_dir=None, db_path=None) -> dict:
    init_db(db_path)
    now = datetime.now(timezone.utc)
    day_ago = (now - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    week_ago = (now - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")

    with _connect(db_path) as conn:
        status_rows = conn.execute("SELECT key, value FROM bot_status").fetchall()
        bot_status = {r["key"]: r["value"] for r in status_rows}

        active_guilds = conn.execute("SELECT COUNT(*) FROM guilds WHERE active = 1").fetchone()[0]
        total_members = conn.execute("SELECT COALESCE(SUM(member_count), 0) FROM guilds WHERE active = 1").fetchone()[0]

        total_commands = conn.execute("SELECT COUNT(*) FROM command_events").fetchone()[0]
        commands_24h = conn.execute(
            "SELECT COUNT(*) FROM command_events WHERE timestamp >= ?", (day_ago,)
        ).fetchone()[0]
        commands_7d = conn.execute(
            "SELECT COUNT(*) FROM command_events WHERE timestamp >= ?", (week_ago,)
        ).fetchone()[0]
        active_guilds_7d = conn.execute(
            "SELECT COUNT(DISTINCT guild_id) FROM command_events WHERE timestamp >= ? AND guild_id IS NOT NULL",
            (week_ago,),
        ).fetchone()[0]
        active_users_7d = conn.execute(
            "SELECT COUNT(DISTINCT user_id) FROM command_events WHERE timestamp >= ? AND user_id IS NOT NULL",
            (week_ago,),
        ).fetchone()[0]

        type_rows = conn.execute(
            "SELECT command_type, COUNT(*) AS cnt FROM command_events GROUP BY command_type"
        ).fetchall()
        by_type = {r["command_type"]: r["cnt"] for r in type_rows}

        channel_lookup = _get_channel_lookup(conn)

    char_data = _scan_local_characters(adventures_dir, channel_lookup)

    # Determine whether heartbeat is fresh (< 3 minutes old)
    is_online = False
    last_hb = bot_status.get("last_heartbeat")
    if last_hb:
        try:
            hb_dt = datetime.strptime(last_hb, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            is_online = (now - hb_dt).total_seconds() < 180
        except ValueError:
            pass

    return {
        "bot_status": {
            **bot_status,
            "online": is_online,
        },
        "kpis": {
            "active_guilds": active_guilds,
            "total_members": total_members,
            "active_guilds_7d": active_guilds_7d,
            "active_users_7d": active_users_7d,
            "total_characters": len(char_data["characters"]),
            "active_channels": char_data["active_channels"],
            "total_commands": total_commands,
            "commands_24h": commands_24h,
            "commands_7d": commands_7d,
        },
        "command_types": {
            "slash": by_type.get("slash", 0),
            "prefix": by_type.get("prefix", 0),
            "component": by_type.get("component", 0),
            "modal": by_type.get("modal", 0),
        },
        "playbooks": char_data["playbook_counts"],
    }


def get_guilds_stats(adventures_dir=None, db_path=None) -> list:
    init_db(db_path)
    with _connect(db_path) as conn:
        channel_lookup = _get_channel_lookup(conn)
        rows = conn.execute(
            """
            SELECT
                g.guild_id,
                g.name,
                g.member_count,
                g.joined_at,
                g.last_seen,
                g.active,
                COUNT(e.id) AS total_commands,
                MAX(e.timestamp) AS last_command_at
            FROM guilds g
            LEFT JOIN command_events e ON g.guild_id = e.guild_id
            GROUP BY g.guild_id
            ORDER BY g.active DESC, total_commands DESC, g.member_count DESC
            """
        ).fetchall()

    char_data = _scan_local_characters(adventures_dir, channel_lookup)
    guild_chars = char_data["guild_char_counts"]

    return [
        {
            "guild_id": r["guild_id"],
            "name": r["name"],
            "member_count": r["member_count"],
            "characters": guild_chars.get(r["guild_id"], 0),
            "total_commands": r["total_commands"],
            "last_command_at": r["last_command_at"] or "",
            "joined_at": r["joined_at"] or "",
            "active": bool(r["active"]),
        }
        for r in rows
    ]


def get_command_stats(days: int = 30, recent_limit: int = 50, db_path=None) -> dict:
    init_db(db_path)
    now = datetime.now(timezone.utc)
    use_monthly = days == 0 or days > 90
    substr_len = 7 if use_monthly else 10
    cutoff = None if days == 0 else (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")

    with _connect(db_path) as conn:
        if cutoff is None:
            daily_rows = conn.execute(
                f"""
                SELECT substr(timestamp, 1, {substr_len}) AS bucket, command_type, COUNT(*) AS cnt
                FROM command_events
                GROUP BY bucket, command_type
                ORDER BY bucket ASC
                """
            ).fetchall()
            top_rows = conn.execute(
                """
                SELECT command_name, command_type, COUNT(*) AS cnt
                FROM command_events
                GROUP BY command_name, command_type
                ORDER BY cnt DESC
                LIMIT 20
                """
            ).fetchall()
        else:
            daily_rows = conn.execute(
                f"""
                SELECT substr(timestamp, 1, {substr_len}) AS bucket, command_type, COUNT(*) AS cnt
                FROM command_events
                WHERE timestamp >= ?
                GROUP BY bucket, command_type
                ORDER BY bucket ASC
                """,
                (cutoff,),
            ).fetchall()
            top_rows = conn.execute(
                """
                SELECT command_name, command_type, COUNT(*) AS cnt
                FROM command_events
                WHERE timestamp >= ?
                GROUP BY command_name, command_type
                ORDER BY cnt DESC
                LIMIT 20
                """,
                (cutoff,),
            ).fetchall()

        recent_rows = conn.execute(
            """
            SELECT id, timestamp, command_type, command_name,
                   guild_name, channel_name, user_name, details
            FROM command_events
            ORDER BY timestamp DESC, id DESC
            LIMIT ?
            """,
            (recent_limit,),
        ).fetchall()

    # Build time-series buckets (continuous days for <=90d, months for 1y/all-time)
    daily_map = {}
    if not use_monthly:
        for offset in range(days - 1, -1, -1):
            day_str = (now - timedelta(days=offset)).strftime("%Y-%m-%d")
            daily_map[day_str] = {"slash": 0, "prefix": 0, "component": 0, "modal": 0}
        for r in daily_rows:
            bucket = r["bucket"]
            ctype = r["command_type"]
            if bucket in daily_map and ctype in daily_map[bucket]:
                daily_map[bucket][ctype] = r["cnt"]
    else:
        for r in daily_rows:
            bucket = r["bucket"]
            ctype = r["command_type"]
            if bucket not in daily_map:
                daily_map[bucket] = {"slash": 0, "prefix": 0, "component": 0, "modal": 0}
            if ctype in daily_map[bucket]:
                daily_map[bucket][ctype] = r["cnt"]

    dates = list(daily_map.keys())
    return {
        "days": days,
        "granularity": "monthly" if use_monthly else "daily",
        "daily": {
            "dates": dates,
            "slash": [daily_map[d]["slash"] for d in dates],
            "prefix": [daily_map[d]["prefix"] for d in dates],
            "component": [daily_map[d]["component"] for d in dates],
            "modal": [daily_map[d]["modal"] for d in dates],
        },
        "top_commands": [
            {
                "command_name": r["command_name"],
                "command_type": r["command_type"],
                "count": r["cnt"],
            }
            for r in top_rows
        ],
        "recent": [
            {
                "id": r["id"],
                "timestamp": r["timestamp"],
                "command_type": r["command_type"],
                "command_name": r["command_name"],
                "guild_name": r["guild_name"] or "Direct Message",
                "channel_name": r["channel_name"] or "",
                "user_name": r["user_name"] or "",
                "details": r["details"] or "",
            }
            for r in recent_rows
        ],
    }


def get_characters_stats(adventures_dir=None, db_path=None) -> dict:
    init_db(db_path)
    with _connect(db_path) as conn:
        channel_lookup = _get_channel_lookup(conn)
        activity_lookup = _get_character_activity_lookup(conn)
    data = _scan_local_characters(adventures_dir, channel_lookup, activity_lookup)
    return {
        "total_characters": len(data["characters"]),
        "active_channels": data["active_channels"],
        "playbooks": data["playbook_counts"],
        "characters": data["characters"],
    }
