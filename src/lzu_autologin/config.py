from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path

from .dpapi import protect_text, unprotect_text

DEFAULT_WIFI_PROFILES = ["iLZU", "LZU"]


@dataclass(slots=True)
class AppConfig:
    username: str
    password_protected: str
    domain: str = "@study"
    portal_url: str = "http://10.10.0.166"
    ac_id: str = "2"
    enc_ver: str = "srun_bx1"
    n: str = "200"
    type: str = "1"
    wifi_profiles: list[str] = field(default_factory=lambda: list(DEFAULT_WIFI_PROFILES))
    connect_timeout_seconds: int = 20
    portal_wait_seconds: int = 45
    retry_interval_seconds: int = 3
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
        domain: str = "@study",
        portal_url: str = "http://10.10.0.166",
        ac_id: str = "2",
        enc_ver: str = "srun_bx1",
        n: str = "200",
        type: str = "1",
        wifi_profiles: list[str] | None = None,
        connect_timeout_seconds: int = 20,
        portal_wait_seconds: int = 45,
        retry_interval_seconds: int = 3,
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
            logout_existing_session=bool(logout_existing_session),
            force_switch_wifi=bool(force_switch_wifi),
        )


def load_config(path: str | Path) -> AppConfig:
    config_path = Path(path)
    data = json.loads(config_path.read_text(encoding="utf-8"))
    return AppConfig(
        username=data["username"].strip(),
        password_protected=data["password_protected"],
        domain=data.get("domain", "@study"),
        portal_url=data.get("portal_url", "http://10.10.0.166").rstrip("/"),
        ac_id=str(data.get("ac_id", "2")),
        enc_ver=data.get("enc_ver", "srun_bx1"),
        n=str(data.get("n", "200")),
        type=str(data.get("type", "1")),
        wifi_profiles=list(data.get("wifi_profiles", DEFAULT_WIFI_PROFILES)),
        connect_timeout_seconds=int(data.get("connect_timeout_seconds", 20)),
        portal_wait_seconds=int(data.get("portal_wait_seconds", 45)),
        retry_interval_seconds=int(data.get("retry_interval_seconds", 3)),
        logout_existing_session=bool(data.get("logout_existing_session", True)),
        force_switch_wifi=bool(data.get("force_switch_wifi", False)),
    )


def save_config(path: str | Path, config: AppConfig) -> Path:
    config_path = Path(path)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(asdict(config), ensure_ascii=False, indent=2)
    config_path.write_text(f"{content}\n", encoding="utf-8")
    return config_path
