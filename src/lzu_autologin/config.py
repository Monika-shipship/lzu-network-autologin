from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path

from .dpapi import protect_text, unprotect_text

DEFAULT_WIFI_PROFILES = ["iLZU", "LZU"]
DEFAULT_DOMAIN = "@study"
DEFAULT_PORTAL_URL = "http://10.10.0.166"
DEFAULT_AC_ID = "1"
DEFAULT_ENC_VER = "srun_bx1"
DEFAULT_N = "200"
DEFAULT_TYPE = "1"
DEFAULT_CONNECT_TIMEOUT_SECONDS = 20
DEFAULT_PORTAL_WAIT_SECONDS = 45
DEFAULT_RETRY_INTERVAL_SECONDS = 3
DEFAULT_LOGIN_ATTEMPTS = 5


@dataclass(slots=True)
class AppConfig:
    username: str
    password_protected: str
    domain: str = DEFAULT_DOMAIN
    portal_url: str = DEFAULT_PORTAL_URL
    ac_id: str = DEFAULT_AC_ID
    enc_ver: str = DEFAULT_ENC_VER
    n: str = DEFAULT_N
    type: str = DEFAULT_TYPE
    wifi_profiles: list[str] = field(default_factory=lambda: list(DEFAULT_WIFI_PROFILES))
    connect_timeout_seconds: int = DEFAULT_CONNECT_TIMEOUT_SECONDS
    portal_wait_seconds: int = DEFAULT_PORTAL_WAIT_SECONDS
    retry_interval_seconds: int = DEFAULT_RETRY_INTERVAL_SECONDS
    login_attempts: int = DEFAULT_LOGIN_ATTEMPTS
    logout_existing_session: bool = True
    force_switch_wifi: bool = False

    @property
    def full_username(self) -> str:
        raw = self.username.strip()
        if "@" in raw:
            return raw
        domain = self.domain.strip()
        if domain and not domain.startswith("@"):
            domain = f"@{domain}"
        return f"{raw}{domain}"

    @property
    def base_username(self) -> str:
        raw = self.username.strip()
        return raw.split("@", 1)[0]

    @property
    def password(self) -> str:
        return unprotect_text(self.password_protected)

    @classmethod
    def create(
        cls,
        *,
        username: str,
        password: str,
        domain: str = DEFAULT_DOMAIN,
        portal_url: str = DEFAULT_PORTAL_URL,
        ac_id: str = DEFAULT_AC_ID,
        enc_ver: str = DEFAULT_ENC_VER,
        n: str = DEFAULT_N,
        type: str = DEFAULT_TYPE,
        wifi_profiles: list[str] | None = None,
        connect_timeout_seconds: int = DEFAULT_CONNECT_TIMEOUT_SECONDS,
        portal_wait_seconds: int = DEFAULT_PORTAL_WAIT_SECONDS,
        retry_interval_seconds: int = DEFAULT_RETRY_INTERVAL_SECONDS,
        login_attempts: int = DEFAULT_LOGIN_ATTEMPTS,
        logout_existing_session: bool = True,
        force_switch_wifi: bool = False,
    ) -> "AppConfig":
        return cls(
            username=username.strip(),
            password_protected=protect_text(password),
            domain=domain.strip(),
            portal_url=portal_url.rstrip("/"),
            ac_id=str(ac_id),
            enc_ver=enc_ver,
            n=str(n),
            type=str(type),
            wifi_profiles=list(wifi_profiles or DEFAULT_WIFI_PROFILES),
            connect_timeout_seconds=int(connect_timeout_seconds),
            portal_wait_seconds=int(portal_wait_seconds),
            retry_interval_seconds=int(retry_interval_seconds),
            login_attempts=max(1, int(login_attempts)),
            logout_existing_session=bool(logout_existing_session),
            force_switch_wifi=bool(force_switch_wifi),
        )


def load_config(path: str | Path) -> AppConfig:
    config_path = Path(path)
    data = json.loads(config_path.read_text(encoding="utf-8"))
    return AppConfig(
        username=data["username"].strip(),
        password_protected=data["password_protected"],
        domain=data.get("domain", DEFAULT_DOMAIN),
        portal_url=data.get("portal_url", DEFAULT_PORTAL_URL).rstrip("/"),
        ac_id=str(data.get("ac_id", DEFAULT_AC_ID)),
        enc_ver=data.get("enc_ver", DEFAULT_ENC_VER),
        n=str(data.get("n", DEFAULT_N)),
        type=str(data.get("type", DEFAULT_TYPE)),
        wifi_profiles=list(data.get("wifi_profiles", DEFAULT_WIFI_PROFILES)),
        connect_timeout_seconds=int(data.get("connect_timeout_seconds", DEFAULT_CONNECT_TIMEOUT_SECONDS)),
        portal_wait_seconds=int(data.get("portal_wait_seconds", DEFAULT_PORTAL_WAIT_SECONDS)),
        retry_interval_seconds=int(data.get("retry_interval_seconds", DEFAULT_RETRY_INTERVAL_SECONDS)),
        login_attempts=max(1, int(data.get("login_attempts", DEFAULT_LOGIN_ATTEMPTS))),
        logout_existing_session=bool(data.get("logout_existing_session", True)),
        force_switch_wifi=bool(data.get("force_switch_wifi", False)),
    )


def save_config(path: str | Path, config: AppConfig) -> Path:
    config_path = Path(path)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(asdict(config), ensure_ascii=False, indent=2)
    config_path.write_text(f"{content}\n", encoding="utf-8")
    return config_path
