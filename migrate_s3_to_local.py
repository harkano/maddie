#!/usr/bin/env python3
"""
Migrate Maddie Bot data from AWS S3 to local JSON storage (`./adventures/`).

What this script handles automatically:
1. Downloads character and settings JSONs from `s3://<BUCKET>/adventures/` into `./adventures/`.
2. Downloads playbook templates from `s3://<BUCKET>/playbooks/` into `./adventures/playbooks/`
   (required by `create_character` / `/create` in local `storage.py`).
3. Skips logs and non-JSON trash files.
4. Preserves S3 `x-amz-meta-replicate` metadata as `"replicate_key": "<target_channel_id>"`
   inside local replica JSON files, while ignoring self-referential replicate pointers
   left behind by the legacy S3 uploader.
5. Re-encodes legacy `latin-1` S3 objects cleanly as UTF-8 JSON for `storage.py`.

Usage:
    python migrate_s3_to_local.py              # uses BUCKET / ACCESS_KEY / SECRET_KEY from .env
    python migrate_s3_to_local.py --dry-run    # preview without writing files
    python migrate_s3_to_local.py --bucket my-bucket --dest ./adventures
"""

import argparse
import json
import logging
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path

import boto3
from dotenv import load_dotenv

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger("migrate_s3_to_local")


def build_s3_client():
    access_key = os.getenv("ACCESS_KEY") or os.getenv("AWS_ACCESS_KEY_ID")
    secret_key = os.getenv("SECRET_KEY") or os.getenv("AWS_SECRET_ACCESS_KEY")
    if access_key and secret_key:
        return boto3.client(
            "s3",
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
        )
    # Fall back to default boto3 credential chain (~/.aws/credentials, IAM role, etc.)
    return boto3.client("s3")


def decode_json_bytes(raw_bytes: bytes):
    """Decode S3 object bytes as JSON (UTF-8 first, falling back to legacy latin-1)."""
    for encoding in ("utf-8", "latin-1"):
        try:
            text = raw_bytes.decode(encoding)
            return json.loads(text)
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
    raise ValueError("Unable to decode S3 object as UTF-8 or latin-1 JSON")


def should_skip_key(key: str) -> bool:
    if key.endswith("/"):
        return True
    lowered = key.lower()
    if lowered.endswith(".log") or "/logs/" in lowered or lowered.startswith("logs/"):
        return True
    if not lowered.endswith(".json"):
        return True
    return False


def list_json_keys(s3_client, bucket: str, prefix: str, modified_after=None):
    paginator = s3_client.get_paginator("list_objects_v2")
    keys = []
    skipped = 0
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if should_skip_key(key):
                skipped += 1
                continue
            if modified_after is not None:
                last_mod = obj.get("LastModified")
                if last_mod is not None and last_mod < modified_after:
                    continue
            keys.append(key)
    return keys, skipped


def migrate_object(s3_client, bucket: str, key: str, dest_dir: Path, strip_prefix: str, target_subdir: str, dry_run: bool, skip_existing: bool):
    rel_key = key[len(strip_prefix):] if key.startswith(strip_prefix) else key
    rel_key = rel_key.lstrip("/")
    if not rel_key:
        return {"status": "skipped", "key": key}

    if target_subdir:
        out_path = dest_dir / target_subdir / rel_key
    else:
        out_path = dest_dir / rel_key

    if skip_existing and out_path.exists():
        return {"status": "exists", "key": key, "path": str(out_path)}

    response = s3_client.get_object(Bucket=bucket, Key=key)
    raw_bytes = response["Body"].read()
    metadata = response.get("Metadata", {}) or {}
    replicate_id = str(metadata.get("replicate", "")).strip()

    # Determine current channel ID for adventure files (<channel_id>/<user_id>.json)
    parts = rel_key.split("/")
    current_channel = parts[0] if (not target_subdir and len(parts) >= 2) else None

    replica_info = None
    cleaned_self_replica = False

    try:
        data = decode_json_bytes(raw_bytes)
    except ValueError:
        # If a replica stub in S3 was empty/non-JSON, still preserve the pointer
        if replicate_id and current_channel and replicate_id != current_channel:
            data = {}
        else:
            raise

    if isinstance(data, dict):
        if replicate_id and current_channel:
            if replicate_id != current_channel:
                data["replicate_key"] = replicate_id
                replica_info = f"{rel_key} -> {replicate_id}/{parts[1]}"
            else:
                # Self-referential metadata from legacy s3_utils.upload_to_s3
                data.pop("replicate_key", None)
                cleaned_self_replica = True

    if not dry_run:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)

    return {
        "status": "ok",
        "key": key,
        "path": str(out_path),
        "replica": replica_info,
        "cleaned_self_replica": cleaned_self_replica,
    }


def run_migration(
    bucket: str,
    dest_dir: Path,
    include_playbooks: bool,
    dry_run: bool,
    skip_existing: bool,
    workers: int,
    since_hours: float = None,
):
    s3_client = build_s3_client()

    modified_after = None
    if since_hours is not None:
        modified_after = datetime.now(timezone.utc) - timedelta(hours=since_hours)
        logger.info(f"Incremental mode: only syncing S3 objects modified since {modified_after.strftime('%Y-%m-%d %H:%M:%S UTC')} (last {since_hours:g}h).")

    logger.info(f"Scanning s3://{bucket}/adventures/ ...")
    adv_keys, adv_skipped = list_json_keys(s3_client, bucket, "adventures/", modified_after=modified_after)
    logger.info(f"Found {len(adv_keys)} matching JSON files under adventures/ (skipped {adv_skipped} non-JSON/log entries).")

    pb_keys = []
    pb_skipped = 0
    if include_playbooks:
        logger.info(f"Scanning s3://{bucket}/playbooks/ ...")
        pb_keys, pb_skipped = list_json_keys(s3_client, bucket, "playbooks/", modified_after=modified_after)
        logger.info(f"Found {len(pb_keys)} matching JSON files under playbooks/ (skipped {pb_skipped} non-JSON/log entries).")

    tasks = []
    for k in adv_keys:
        tasks.append((k, "adventures/", ""))
    for k in pb_keys:
        tasks.append((k, "playbooks/", "playbooks"))

    if not tasks:
        logger.warning("No files found to migrate.")
        return 0

    if dry_run:
        logger.info(f"[DRY RUN] Inspecting {len(tasks)} objects (no local files will be written)...")
    else:
        logger.info(f"Downloading {len(tasks)} objects to {dest_dir} using {workers} workers...")

    ok_count = 0
    exists_count = 0
    error_count = 0
    replicas = []
    cleaned_self_replicas = 0

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(
                migrate_object,
                s3_client,
                bucket,
                key,
                dest_dir,
                strip_prefix,
                target_subdir,
                dry_run,
                skip_existing,
            ): key
            for key, strip_prefix, target_subdir in tasks
        }

        for idx, future in enumerate(as_completed(futures), 1):
            key = futures[future]
            try:
                result = future.result()
                status = result["status"]
                if status == "ok":
                    ok_count += 1
                    if len(tasks) <= 50:
                        logger.info(f"  Synced: {key}")
                    if result.get("replica"):
                        replicas.append(result["replica"])
                    if result.get("cleaned_self_replica"):
                        cleaned_self_replicas += 1
                elif status == "exists":
                    exists_count += 1
            except Exception as exc:
                error_count += 1
                logger.error(f"Failed migrating {key}: {exc}")

            if idx % 100 == 0 or idx == len(tasks):
                logger.info(f"Progress: {idx}/{len(tasks)} processed...")

    logger.info("=" * 60)
    logger.info("Migration complete!" if not dry_run else "Dry run complete!")
    logger.info(f"  Migrated:               {ok_count}")
    if exists_count:
        logger.info(f"  Skipped (already here): {exists_count}")
    logger.info(f"  Cross-channel replicas: {len(replicas)}")
    logger.info(f"  Self-replicas cleaned:  {cleaned_self_replicas}")
    logger.info(f"  Errors:                 {error_count}")
    if replicas:
        logger.info("  Replica pointers preserved:")
        for r in sorted(replicas):
            logger.info(f"    - {r}")
    logger.info("=" * 60)

    if include_playbooks and not pb_keys and modified_after is None:
        logger.warning(
            "No playbooks/ prefix found in S3. Make sure playbook templates exist in "
            f"{dest_dir / 'playbooks'} (you can copy them from ./playbook_templates if needed)."
        )

    return 1 if error_count else 0


def main():
    load_dotenv()
    default_dest = Path(__file__).resolve().parent / "adventures"

    parser = argparse.ArgumentParser(
        description="Migrate Maddie Bot JSON files and S3 replicate metadata to local ./adventures/ storage."
    )
    parser.add_argument(
        "--bucket",
        default=os.getenv("BUCKET"),
        help="S3 bucket name (defaults to BUCKET in .env)",
    )
    parser.add_argument(
        "--dest",
        type=Path,
        default=default_dest,
        help=f"Destination adventures directory (default: {default_dest})",
    )
    parser.add_argument(
        "--skip-playbooks",
        action="store_true",
        help="Skip syncing s3://<bucket>/playbooks/ into <dest>/playbooks/",
    )
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="Do not overwrite files that already exist locally",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Scan S3 and report what would be migrated without writing local files",
    )
    parser.add_argument(
        "--since-hours",
        type=float,
        default=None,
        help="Only download S3 objects modified within the last N hours (e.g., --since-hours 4)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=8,
        help="Number of concurrent S3 download threads (default: 8)",
    )
    args = parser.parse_args()

    if not args.bucket:
        logger.error("No S3 bucket specified. Set BUCKET in .env or pass --bucket <name>.")
        sys.exit(1)

    exit_code = run_migration(
        bucket=args.bucket,
        dest_dir=args.dest,
        include_playbooks=not args.skip_playbooks,
        dry_run=args.dry_run,
        skip_existing=args.skip_existing,
        workers=max(1, args.workers),
        since_hours=args.since_hours,
    )
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
