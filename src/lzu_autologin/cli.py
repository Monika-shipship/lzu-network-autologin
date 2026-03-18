from __future__ import annotations

import argparse
from getpass import getpass
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys

from .config import AppConfig, DEFAULT_WIFI_PROFILES, load_config, save_config
from .portal import PortalClient
from .wifi import WifiManager

DEFAULT_CONFIG_PATH = Path("config/settings.local.json")
DEFAULT_LOG_PATH = Path("logs/lzu-autologin.log")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Auto-login helper for the LZU portal network")
    subparsers = parser.add_subparsers(dest="command", required=True)

    configure = subparsers.add_parser("configure", help="Create or update the local encrypted config")
    configure.add_argument("--config", default=str(DEFAULT_CONFIG_PATH))
    configure.add_argument("--username")
    configure.add_argument("--domain")
    configure.add_argument("--password")
    configure.add_argument("--wifi", nargs="*")
    configure.add_argument("--force-switch-wifi", action="store_true")

    run = subparsers.add_parser("run", help="Connect campus Wi-Fi if needed and log in to the portal")
    run.add_argument("--config", default=str(DEFAULT_CONFIG_PATH))
    run.add_argument("--verbose", action="store_true")
    run.add_argument("--force-switch-wifi", action="store_true")

    status = subparsers.add_parser("status", help="Show the current portal login status")
    status.add_argument("--config", default=str(DEFAULT_CONFIG_PATH))
    status.add_argument("--verbose", action="store_true")

    return parser


def configure_logging(verbose: bool) -> logging.Logger:
    logger = logging.getLogger("lzu_autologin")
    logger.handlers.clear()
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)

    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S")
    console = logging.StreamHandler()
    console.setLevel(logging.DEBUG if verbose else logging.INFO)
    console.setFormatter(formatter)
    logger.addHandler(console)

    DEFAULT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        DEFAULT_LOG_PATH,
        maxBytes=256 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    return logger


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "configure":
        return configure_command(args)
    if args.command == "run":
        return run_command(args)
    if args.command == "status":
        return status_command(args)
    return 1


def configure_command(args: argparse.Namespace) -> int:
    config_path = Path(args.config)
    existing = load_config(config_path) if config_path.exists() else None

    username_default = args.username or (existing.username if existing else "")
    domain_default = args.domain or (existing.domain if existing else "@study")
    wifi_default = args.wifi or (existing.wifi_profiles if existing else list(DEFAULT_WIFI_PROFILES))

    username = args.username or _prompt("Username", username_default)
    if not username:
        print("Username is required.", file=sys.stderr)
        return 1

    domain = args.domain or _prompt("Domain", domain_default)
    wifi_profiles = args.wifi or _prompt_list("Wi-Fi profiles", wifi_default)

    password = args.password
    if password is None:
        prompt = "Password"
        if existing and existing.password_protected:
            prompt = "Password (leave blank to keep current password)"
        password = getpass(f"{prompt}: ")

    if password:
        config = AppConfig.create(
            username=username,
            password=password,
            domain=domain,
            portal_url=existing.portal_url if existing else "http://10.10.0.166",
            ac_id=existing.ac_id if existing else "2",
            enc_ver=existing.enc_ver if existing else "srun_bx1",
            n=existing.n if existing else "200",
            type=existing.type if existing else "1",
            wifi_profiles=wifi_profiles,
            connect_timeout_seconds=existing.connect_timeout_seconds if existing else 20,
            portal_wait_seconds=existing.portal_wait_seconds if existing else 45,
            retry_interval_seconds=existing.retry_interval_seconds if existing else 3,
            logout_existing_session=existing.logout_existing_session if existing else True,
            force_switch_wifi=args.force_switch_wifi or (existing.force_switch_wifi if existing else False),
        )
    elif existing:
        config = AppConfig(
            username=username,
            password_protected=existing.password_protected,
            domain=domain,
            portal_url=existing.portal_url,
            ac_id=existing.ac_id,
            enc_ver=existing.enc_ver,
            n=existing.n,
            type=existing.type,
            wifi_profiles=wifi_profiles,
            connect_timeout_seconds=existing.connect_timeout_seconds,
            portal_wait_seconds=existing.portal_wait_seconds,
            retry_interval_seconds=existing.retry_interval_seconds,
            logout_existing_session=existing.logout_existing_session,
            force_switch_wifi=args.force_switch_wifi or existing.force_switch_wifi,
        )
    else:
        print("Password is required on first setup.", file=sys.stderr)
        return 1

    saved_path = save_config(config_path, config)
    print(f"Saved encrypted config to {saved_path}")
    return 0


def run_command(args: argparse.Namespace) -> int:
    logger = configure_logging(args.verbose)
    config = load_config(Path(args.config))
    logger.debug(
        "Loaded config: username=%s, full_username=%s, domain=%s, wifi_profiles=%s, portal=%s, force_switch_wifi=%s",
        config.base_username,
        config.full_username,
        config.domain,
        config.wifi_profiles,
        config.portal_url,
        config.force_switch_wifi,
    )
    wifi = WifiManager(logger)
    wifi.ensure_connected(
        target_profiles=config.wifi_profiles,
        timeout_seconds=config.connect_timeout_seconds,
        retry_interval_seconds=config.retry_interval_seconds,
        force_switch_wifi=args.force_switch_wifi or config.force_switch_wifi,
    )

    portal = PortalClient(config, logger)
    if not portal.wait_until_reachable():
        logger.info("Portal %s is not reachable; skipping login.", config.portal_url)
        return 0

    result = portal.ensure_login()
    if result.success:
        logger.info("%s", result.message)
        return 0

    logger.error("%s", result.message)
    return 1


def status_command(args: argparse.Namespace) -> int:
    logger = configure_logging(args.verbose)
    config = load_config(Path(args.config))
    portal = PortalClient(config, logger)

    if not portal.is_reachable():
        logger.info("Portal %s is not reachable.", config.portal_url)
        return 0

    status = portal.get_status(portal.resolve_local_ip())
    if not status.online:
        logger.info("Not online.")
        return 0

    logger.info("Online as %s on %s", status.username, status.ip)
    return 0


def _prompt(label: str, default: str) -> str:
    suffix = f" [{default}]" if default else ""
    value = input(f"{label}{suffix}: ").strip()
    return value or default


def _prompt_list(label: str, default: list[str]) -> list[str]:
    joined = ",".join(default)
    value = input(f"{label} [{joined}]: ").strip()
    raw = value or joined
    return [part.strip() for part in raw.split(",") if part.strip()]
