from __future__ import annotations

import argparse
from getpass import getpass
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import re
import sys
import time

from .config import (
    AppConfig,
    DEFAULT_AC_ID,
    DEFAULT_CONNECT_TIMEOUT_SECONDS,
    DEFAULT_DOMAIN,
    DEFAULT_ENC_VER,
    DEFAULT_LOGIN_ATTEMPTS,
    DEFAULT_N,
    DEFAULT_PORTAL_URL,
    DEFAULT_PORTAL_WAIT_SECONDS,
    DEFAULT_RETRY_INTERVAL_SECONDS,
    DEFAULT_TYPE,
    DEFAULT_WIFI_PROFILES,
    load_config,
    save_config,
)
from .paths import default_config_path, default_log_path
from .portal import PortalClient
from .tasks import build_task_action, install_scheduled_task, is_running_as_admin, remove_scheduled_task
from .wifi import WifiManager

DEFAULT_TASK_NAME = "LZU Auto Login"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Auto-login helper for the LZU portal network")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("menu", help="Open the interactive beginner menu")

    configure = subparsers.add_parser("configure", help="Create or update the local encrypted config")
    configure.add_argument("--config")
    configure.add_argument("--username")
    configure.add_argument("--domain")
    configure.add_argument("--password")
    configure.add_argument("--wifi", nargs="*")
    configure.add_argument("--force-switch-wifi", action="store_true")

    run = subparsers.add_parser("run", help="Connect campus Wi-Fi if needed and log in to the portal")
    run.add_argument("--config")
    run.add_argument("--verbose", action="store_true")
    run.add_argument("--force-switch-wifi", action="store_true")

    status = subparsers.add_parser("status", help="Show the current portal login status")
    status.add_argument("--config")
    status.add_argument("--verbose", action="store_true")

    install_task = subparsers.add_parser("install-task", help="Install a Windows logon task for auto-login")
    install_task.add_argument("--config")
    install_task.add_argument("--task-name", default=DEFAULT_TASK_NAME)
    install_task.add_argument("--run-now", action="store_true")

    remove_task = subparsers.add_parser("remove-task", help="Remove the Windows logon task")
    remove_task.add_argument("--task-name", default=DEFAULT_TASK_NAME)

    return parser


def configure_logging(verbose: bool) -> logging.Logger:
    logger = logging.getLogger("lzu_autologin")
    logger.handlers.clear()
    logger.propagate = False
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)

    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S")
    console = logging.StreamHandler()
    console.setLevel(logging.DEBUG if verbose else logging.INFO)
    console.setFormatter(formatter)
    logger.addHandler(console)

    log_path = default_log_path()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    file_handler = RotatingFileHandler(
        log_path,
        maxBytes=256 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    return logger


def main(argv: list[str] | None = None) -> int:
    raw_args = list(argv if argv is not None else sys.argv[1:])
    if not raw_args:
        raw_args = ["menu"]

    args = build_parser().parse_args(raw_args)

    if args.command == "menu":
        return menu_command()
    if args.command == "configure":
        return configure_command(args)
    if args.command == "run":
        return run_command(args)
    if args.command == "status":
        return status_command(args)
    if args.command == "install-task":
        return install_task_command(args)
    if args.command == "remove-task":
        return remove_task_command(args)
    return 1


def menu_command() -> int:
    while True:
        _print_menu()
        try:
            choice = input("请输入选项编号: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n已退出。")
            return 0

        if choice == "1":
            _first_time_setup_flow()
            continue
        if choice == "2":
            _configure_only_flow()
            continue
        if choice == "3":
            _run_once_flow()
            continue
        if choice == "4":
            _status_flow()
            continue
        if choice == "5":
            _remove_task_flow()
            continue
        if choice == "6":
            _show_paths()
            _pause()
            continue
        if choice == "0":
            print("已退出。")
            return 0

        print("无效选项，请输入 0 到 6 之间的数字。")
        _pause()


def configure_command(args: argparse.Namespace) -> int:
    config_path = resolve_config_path(args.config)
    existing = load_config(config_path) if config_path.exists() else None
    interactive = any(value is None for value in (args.username, args.domain, args.password, args.wifi))

    if interactive:
        _print_configure_tips(existing is not None)

    username_default = args.username or (existing.username if existing else "")
    domain_default = args.domain or (existing.domain if existing else DEFAULT_DOMAIN)
    wifi_default = args.wifi or (existing.wifi_profiles if existing else list(DEFAULT_WIFI_PROFILES))

    username = args.username or _prompt("邮箱账号（例如 xiaoming2025）", username_default)
    if not username:
        print("账号不能为空。", file=sys.stderr)
        return 1

    domain = args.domain or _prompt("域名后缀（默认 @study，一般不要改）", domain_default)
    wifi_profiles = args.wifi or _prompt_list("优先连接的校园网名称（默认 iLZU,LZU，一般不用改）", wifi_default)

    password = args.password
    if password is None:
        if existing and existing.password_protected:
            password = getpass("密码（直接回车可保留当前密码；输入时不会显示内容）: ")
        else:
            password = getpass("密码（输入时不会显示内容，属于正常现象）: ")

    if password:
        config = AppConfig.create(
            username=username,
            password=password,
            domain=domain,
            portal_url=existing.portal_url if existing else DEFAULT_PORTAL_URL,
            ac_id=existing.ac_id if existing else DEFAULT_AC_ID,
            enc_ver=existing.enc_ver if existing else DEFAULT_ENC_VER,
            n=existing.n if existing else DEFAULT_N,
            type=existing.type if existing else DEFAULT_TYPE,
            wifi_profiles=wifi_profiles,
            connect_timeout_seconds=existing.connect_timeout_seconds if existing else DEFAULT_CONNECT_TIMEOUT_SECONDS,
            portal_wait_seconds=existing.portal_wait_seconds if existing else DEFAULT_PORTAL_WAIT_SECONDS,
            retry_interval_seconds=existing.retry_interval_seconds if existing else DEFAULT_RETRY_INTERVAL_SECONDS,
            login_attempts=existing.login_attempts if existing else DEFAULT_LOGIN_ATTEMPTS,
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
            login_attempts=existing.login_attempts,
            logout_existing_session=existing.logout_existing_session,
            force_switch_wifi=args.force_switch_wifi or existing.force_switch_wifi,
        )
    else:
        print("首次设置时必须输入密码。", file=sys.stderr)
        return 1

    saved_path = save_config(config_path, config)
    print(f"配置已保存到: {saved_path}")
    print("密码已使用 Windows DPAPI 加密保存，不会以明文写进配置文件。")
    return 0


def run_command(args: argparse.Namespace) -> int:
    config_path = resolve_config_path(args.config)
    if not config_path.exists():
        print("还没有找到配置文件，请先执行“首次设置”或 configure。", file=sys.stderr)
        return 1

    logger = configure_logging(args.verbose)
    logger.info("日志文件: %s", default_log_path())
    logger.debug("Config file: %s", config_path)
    config = load_config(config_path)
    logger.debug(
        (
            "Loaded config: username=%s, full_username=%s, domain=%s, ac_id=%s, "
            "wifi_profiles=%s, portal=%s, portal_wait=%ss, retry_interval=%ss, "
            "login_attempts=%s, force_switch_wifi=%s"
        ),
        config.base_username,
        config.full_username,
        config.domain,
        config.ac_id,
        config.wifi_profiles,
        config.portal_url,
        config.portal_wait_seconds,
        config.retry_interval_seconds,
        config.login_attempts,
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
        logger.info("校园网门户 %s 当前不可达，先跳过登录。", config.portal_url)
        return 0

    result = None
    for attempt in range(1, config.login_attempts + 1):
        if config.login_attempts > 1:
            logger.info("开始第 %s/%s 次门户登录检查。", attempt, config.login_attempts)
        result = portal.ensure_login()
        if result.success:
            break
        logger.warning("第 %s/%s 次门户登录未成功：%s", attempt, config.login_attempts, result.message)
        if attempt < config.login_attempts:
            time.sleep(config.retry_interval_seconds)

    if result is None:
        logger.error("没有执行门户登录检查。")
        return 1

    if result.success:
        logger.info("%s", result.message)
        logger.info("如需再次确认，请打开 %s 查看是否已经在线。", config.portal_url)
        return 0

    logger.error("%s", result.message)
    return 1


def status_command(args: argparse.Namespace) -> int:
    config_path = resolve_config_path(args.config)
    if not config_path.exists():
        print("还没有找到配置文件，请先执行“首次设置”或 configure。", file=sys.stderr)
        return 1

    logger = configure_logging(args.verbose)
    logger.info("日志文件: %s", default_log_path())
    logger.debug("Config file: %s", config_path)
    config = load_config(config_path)
    portal = PortalClient(config, logger)

    if not portal.is_reachable():
        logger.info("校园网门户 %s 当前不可达。", config.portal_url)
        return 0

    status = portal.get_status()
    if not status.online:
        logger.info("当前未在线。")
        return 0

    logger.info("当前在线状态：%s", portal.describe_status(status))
    logger.info("如需再次确认，请打开 %s 查看当前在线状态。", config.portal_url)
    return 0


def install_task_command(args: argparse.Namespace) -> int:
    if not is_running_as_admin():
        print(
            "当前不是管理员模式，无法安装开机自动登录任务。"
            "请先退出程序，然后右键使用“管理员身份运行”后再试。",
            file=sys.stderr,
        )
        return 1

    config_path = resolve_config_path(args.config)
    if not config_path.exists():
        print("还没有找到配置文件，请先执行“首次设置”或 configure。", file=sys.stderr)
        return 1

    action = build_task_action(config_path)
    try:
        install_scheduled_task(args.task_name, action, run_now=args.run_now)
    except RuntimeError as exc:
        print(format_task_error("install", exc), file=sys.stderr)
        return 1

    print(f"开机自动登录任务已安装，任务名: {args.task_name}")
    return 0


def remove_task_command(args: argparse.Namespace) -> int:
    if not is_running_as_admin():
        print(
            "当前不是管理员模式，无法删除开机自动登录任务。"
            "请先退出程序，然后右键使用“管理员身份运行”后再试。",
            file=sys.stderr,
        )
        return 1

    try:
        remove_scheduled_task(args.task_name)
    except RuntimeError as exc:
        print(format_task_error("remove", exc), file=sys.stderr)
        return 1

    print(f"开机自动登录任务已删除，任务名: {args.task_name}")
    return 0


def resolve_config_path(config_value: str | None) -> Path:
    if config_value:
        return Path(config_value)
    return default_config_path()


def format_task_error(action: str, error: RuntimeError) -> str:
    message = re.sub(r"\s+", " ", str(error)).strip()
    if "Access is denied" in message or "0x80070005" in message or "PermissionDenied" in message:
        verb = "安装" if action == "install" else "删除"
        return (
            f"无法{verb}开机自动登录任务，因为 Windows 拒绝了访问。"
            "请使用“管理员身份运行”的 PowerShell 或终端后重试。"
        )
    if action == "install":
        return f"安装开机自动登录任务失败: {message}"
    return f"删除开机自动登录任务失败: {message}"


def _print_menu() -> None:
    config_path = default_config_path()
    config_status = "已设置" if config_path.exists() else "未设置"
    print()
    print("=" * 38)
    print("兰州大学校园网自动登录工具")
    print("=" * 38)
    print(f"配置文件: {config_path} ({config_status})")
    print(f"日志文件: {default_log_path()}")
    print()
    print("1. 首次设置（推荐）：保存账号密码、安装开机自动登录、立即执行一次")
    print("2. 修改账号密码或校园网名称")
    print("3. 立即执行一次自动登录（显示详细日志）")
    print("4. 查看当前在线状态（显示详细日志）")
    print("5. 删除开机自动登录任务")
    print("6. 查看配置文件和日志文件位置")
    print("0. 退出")
    print()


def _print_configure_tips(existing: bool) -> None:
    print()
    _print_notice(
        "重要提示",
        [
            "域名后缀默认是 @study，一般不要改。",
            "密码通常就是邮箱/个人工作台密码。",
        ],
        color="yellow",
    )
    print("设置说明：")
    if existing:
        print("- 当前已经存在配置，你可以修改账号、Wi-Fi 名称，或者更新密码。")
        print("- 如果密码不想改，密码那一项直接回车即可保留原密码。")
    else:
        print("- 这里填写的是学校邮箱账号，例如 `xiaoming2025`。")
        print("- 默认域名后缀 `@study` 一般不用改，直接回车即可。")
        print("- 默认 Wi-Fi 名称是 `iLZU,LZU`，通常直接回车即可。")
    print("- 密码通常就是邮箱/个人工作台密码。")
    print("- 输入密码时屏幕不会显示任何字符，这是正常现象，输完按回车就行。")
    print("- 配置文件只保存在你本机，密码会使用当前 Windows 用户加密。")
    print()


def _first_time_setup_flow() -> None:
    print()
    if not is_running_as_admin():
        _print_notice(
            "管理员权限提醒",
            [
                "你当前不是管理员模式。",
                "如果继续使用“首次设置”，后面的“安装开机自动登录任务”大概率会失败。",
                "建议先退出程序，然后右键使用“管理员身份运行”后再回来选择 1。",
                "如果你现在只想先保存邮箱账号和密码，也可以继续。",
            ],
            color="red",
        )
        if not _confirm("是否仍继续当前流程", default=False):
            print("已返回主菜单。")
            _pause()
            return

    print("开始首次设置。")
    configure_code = configure_command(_configure_args())
    if configure_code != 0:
        _pause()
        return

    print()
    print("下面尝试安装开机自动登录任务。")
    install_code = install_task_command(_install_task_args())
    if install_code == 0:
        print("开机自动登录任务安装成功。")
    else:
        print("开机自动登录任务暂未安装成功。你之后可以再用管理员终端重试。")

    print()
    if _confirm("是否现在立即执行一次自动登录", default=True):
        run_command(_run_args(verbose=True))

    print()
    print("设置流程已结束。")
    print(f"配置文件位置: {default_config_path()}")
    print(f"日志文件位置: {default_log_path()}")
    _pause()


def _configure_only_flow() -> None:
    print()
    print("开始修改配置。")
    configure_command(_configure_args())
    print(f"配置文件位置: {default_config_path()}")
    _pause()


def _run_once_flow() -> None:
    print()
    run_command(_run_args(verbose=True))
    print(f"详细日志已写入: {default_log_path()}")
    _pause()


def _status_flow() -> None:
    print()
    status_command(_status_args(verbose=True))
    print(f"详细日志已写入: {default_log_path()}")
    _pause()


def _remove_task_flow() -> None:
    print()
    if not _confirm("确认要删除开机自动登录任务吗", default=False):
        print("已取消。")
        _pause()
        return

    remove_task_command(_remove_task_args())
    _pause()


def _show_paths() -> None:
    print()
    print("本机文件位置：")
    print(f"- 配置文件: {default_config_path()}")
    print(f"- 日志文件: {default_log_path()}")
    print("- 配置文件里保存的是加密后的密码，不会明文显示。")
    print("- 请不要把配置文件、日志、抓包文件发到公开仓库或公开群聊。")


def _print_notice(title: str, lines: list[str], *, color: str) -> None:
    border = _style("=" * 18, color)
    print(border)
    print(_style(title, color))
    print(border)
    for line in lines:
        print(_style(f"! {line}", color))
    print()


def _style(text: str, color: str) -> str:
    if not sys.stdout.isatty() or os.environ.get("NO_COLOR"):
        return text
    codes = {
        "red": "91",
        "yellow": "93",
        "green": "92",
        "cyan": "96",
    }
    code = codes.get(color)
    if not code:
        return text
    return f"\033[{code}m{text}\033[0m"


def _configure_args() -> argparse.Namespace:
    return argparse.Namespace(
        config=None,
        username=None,
        domain=None,
        password=None,
        wifi=None,
        force_switch_wifi=False,
    )


def _run_args(*, verbose: bool) -> argparse.Namespace:
    return argparse.Namespace(
        config=None,
        verbose=verbose,
        force_switch_wifi=False,
    )


def _status_args(*, verbose: bool) -> argparse.Namespace:
    return argparse.Namespace(
        config=None,
        verbose=verbose,
    )


def _install_task_args() -> argparse.Namespace:
    return argparse.Namespace(
        config=None,
        task_name=DEFAULT_TASK_NAME,
        run_now=False,
    )


def _remove_task_args() -> argparse.Namespace:
    return argparse.Namespace(
        task_name=DEFAULT_TASK_NAME,
    )


def _confirm(prompt: str, *, default: bool) -> bool:
    suffix = "[Y/n]" if default else "[y/N]"
    try:
        raw = input(f"{prompt} {suffix}: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        return False

    if not raw:
        return default
    return raw in {"y", "yes"}


def _pause() -> None:
    try:
        input("按回车键继续...")
    except (EOFError, KeyboardInterrupt):
        pass


def _prompt(label: str, default: str) -> str:
    suffix = f" [{default}]" if default else ""
    value = input(f"{label}{suffix}: ").strip()
    return value or default


def _prompt_list(label: str, default: list[str]) -> list[str]:
    joined = ",".join(default)
    value = input(f"{label} [{joined}]: ").strip()
    raw = value or joined
    return [part.strip() for part in raw.split(",") if part.strip()]
