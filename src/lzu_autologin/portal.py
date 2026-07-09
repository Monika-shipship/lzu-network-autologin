from __future__ import annotations

from dataclasses import dataclass
import base64
import hashlib
import hmac
import json
import logging
import platform
import random
import re
import socket
import time
from urllib.parse import urlencode, urljoin, urlparse
from urllib.request import build_opener, ProxyHandler, Request

from .config import AppConfig

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36"
)
STANDARD_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
CUSTOM_ALPHABET = "LVoJPiCN2R8G90yg+hmFHuacZ1OWMnrsSTXkYpUq/3dlbfKwv6xztjI7DeBE45QA"
CUSTOM_B64_TRANS = str.maketrans(STANDARD_ALPHABET, CUSTOM_ALPHABET)


@dataclass(slots=True)
class LoginArtifacts:
    info_json: str
    info: str
    hmd5: str
    chksum: str


@dataclass(slots=True)
class Challenge:
    token: str
    ip: str | None
    raw: dict


@dataclass(slots=True)
class OnlineStatus:
    online: bool
    username: str | None
    ip: str | None
    raw: dict

    @property
    def domain(self) -> str | None:
        value = self.raw.get("domain")
        return str(value) if value else None

    @property
    def billing_name(self) -> str | None:
        value = self.raw.get("billing_name")
        return str(value) if value else None

    @property
    def products_name(self) -> str | None:
        value = self.raw.get("products_name")
        return str(value) if value else None

    @property
    def online_device_total(self) -> str | None:
        value = self.raw.get("online_device_total")
        return str(value) if value not in (None, "") else None


@dataclass(slots=True)
class LoginResult:
    success: bool
    message: str
    ip: str | None
    raw: dict


def explain_login_error(raw: dict, fallback: str) -> str:
    ecode = str(raw.get("ecode", "")).strip().upper()
    if ecode == "E2531":
        return (
            "E2531: 用户不存在。当前账号格式没有被门户识别。"
            "这通常表示邮箱账号或域名后缀填错了，而不是密码错误。"
            "请先确认浏览器手动登录时实际使用的是哪个账号格式。"
        )
    return fallback


def explain_login_success(raw: dict, fallback: str) -> str:
    success_hint = str(raw.get("suc_msg", "")).strip().lower()
    if success_hint == "login_ok":
        return "登录成功。"
    return fallback


def _sencode(text: str, include_length: bool) -> list[int]:
    words: list[int] = []
    for index in range(0, len(text), 4):
        word = ord(text[index])
        if index + 1 < len(text):
            word |= ord(text[index + 1]) << 8
        if index + 2 < len(text):
            word |= ord(text[index + 2]) << 16
        if index + 3 < len(text):
            word |= ord(text[index + 3]) << 24
        words.append(word)
    if include_length:
        words.append(len(text))
    return words


def _lencode(words: list[int], trim: bool) -> bytes:
    data = bytearray()
    length = (len(words) - 1) * 4

    if trim:
        size = words[-1]
        if size < length - 3 or size > length:
            raise ValueError("Invalid xEncode length marker")
        length = size

    for word in words:
        data.extend(
            (
                word & 0xFF,
                (word >> 8) & 0xFF,
                (word >> 16) & 0xFF,
                (word >> 24) & 0xFF,
            )
        )

    return bytes(data[:length] if trim else data)


def xencode(text: str, key: str) -> bytes:
    if not text:
        return b""

    data = _sencode(text, True)
    secret = _sencode(key, False)
    while len(secret) < 4:
        secret.append(0)

    n = len(data) - 1
    z = data[n]
    delta = 0x9E3779B9
    rounds = 6 + 52 // (n + 1)
    total = 0

    while rounds > 0:
        total = (total + delta) & 0xFFFFFFFF
        e = (total >> 2) & 3

        for p in range(n):
            y = data[p + 1]
            m = ((z >> 5) ^ (y << 2)) + (((y >> 3) ^ (z << 4)) ^ (total ^ y))
            m += secret[(p & 3) ^ e] ^ z
            data[p] = (data[p] + m) & 0xFFFFFFFF
            z = data[p]

        y = data[0]
        m = ((z >> 5) ^ (y << 2)) + (((y >> 3) ^ (z << 4)) ^ (total ^ y))
        m += secret[(n & 3) ^ e] ^ z
        data[n] = (data[n] + m) & 0xFFFFFFFF
        z = data[n]
        rounds -= 1

    return _lencode(data, trim=False)


def custom_base64_encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii").translate(CUSTOM_B64_TRANS)


def build_login_artifacts(
    *,
    username: str,
    password: str,
    ip: str,
    token: str,
    ac_id: str,
    enc_ver: str,
    n: str,
    type_: str,
) -> LoginArtifacts:
    info_json = json.dumps(
        {
            "username": username,
            "password": password,
            "ip": ip,
            "acid": ac_id,
            "enc_ver": enc_ver,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    info = "{SRBX1}" + custom_base64_encode(xencode(info_json, token))
    hmd5 = hmac.new(token.encode("utf-8"), password.encode("utf-8"), hashlib.md5).hexdigest()
    chksum_source = "".join(
        (
            token + username,
            token + hmd5,
            token + ac_id,
            token + ip,
            token + n,
            token + type_,
            token + info,
        )
    )
    chksum = hashlib.sha1(chksum_source.encode("utf-8")).hexdigest()
    return LoginArtifacts(info_json=info_json, info=info, hmd5=hmd5, chksum=chksum)


class PortalClient:
    def __init__(self, config: AppConfig, logger: logging.Logger) -> None:
        self.config = config
        self.logger = logger
        self.opener = build_opener(ProxyHandler({}))

    @property
    def base_url(self) -> str:
        return self.config.portal_url.rstrip("/")

    @property
    def host(self) -> str:
        parsed = urlparse(self.base_url)
        return parsed.hostname or "10.10.0.166"

    @property
    def port(self) -> int:
        parsed = urlparse(self.base_url)
        if parsed.port:
            return parsed.port
        if parsed.scheme == "https":
            return 443
        return 80

    def is_reachable(self, timeout: int = 3) -> bool:
        try:
            with socket.create_connection((self.host, self.port), timeout=timeout):
                self.logger.debug("Portal %s:%s is reachable.", self.host, self.port)
                return True
        except OSError as exc:
            self.logger.debug("Portal %s:%s is not reachable yet: %s", self.host, self.port, exc)
            return False

    def wait_until_reachable(self) -> bool:
        deadline = time.time() + self.config.portal_wait_seconds
        while time.time() < deadline:
            if self.is_reachable(timeout=2):
                return True
            time.sleep(self.config.retry_interval_seconds)
        return False

    def resolve_local_ip(self) -> str:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(3)
            sock.connect((self.host, self.port))
            return sock.getsockname()[0]

    def _make_callback(self) -> str:
        suffix = random.randint(10**12, (10**13) - 1)
        return f"jQuery11240{suffix}_{int(time.time() * 1000)}"

    def _request_jsonp(self, path: str, params: dict[str, str]) -> dict:
        url = urljoin(f"{self.base_url}/", path.lstrip("/"))
        query = urlencode(params)
        request = Request(
            f"{url}?{query}",
            headers={"User-Agent": USER_AGENT},
        )
        with self.opener.open(request, timeout=10) as response:
            body = response.read().decode("utf-8", errors="replace").strip()

        callback = params.get("callback", "")
        if callback:
            match = re.match(rf"^{re.escape(callback)}\((.*)\)$", body)
            if match:
                body = match.group(1)
        return json.loads(body)

    def get_status(self, ip: str | None = None) -> OnlineStatus:
        callback = self._make_callback()
        params = {
            "callback": callback,
            "_": str(int(time.time() * 1000)),
        }
        if ip:
            params["ip"] = ip

        raw = self._request_jsonp("/cgi-bin/rad_user_info", params)
        self.logger.debug("rad_user_info response: %s", raw)
        return OnlineStatus(
            online=raw.get("error") == "ok",
            username=raw.get("user_name") or raw.get("username"),
            ip=raw.get("online_ip") or raw.get("ip") or ip,
            raw=raw,
        )

    def get_challenge(self, username: str, ip: str | None = None) -> Challenge:
        callback = self._make_callback()
        params = {
            "callback": callback,
            "username": username,
            "ac_id": self.config.ac_id,
            "_": str(int(time.time() * 1000)),
        }
        if ip:
            params["ip"] = ip

        raw = self._request_jsonp(
            "/cgi-bin/get_challenge",
            params,
        )
        self.logger.debug("get_challenge response: %s", raw)
        token = raw.get("challenge")
        if not token:
            raise RuntimeError(f"Challenge request failed: {raw}")
        portal_ip = raw.get("client_ip") or raw.get("online_ip") or raw.get("ip") or ip
        portal_ip = str(portal_ip) if portal_ip else None
        self.logger.debug("Challenge token acquired, prefix=%s, portal_ip=%s", str(token)[:8], portal_ip)
        return Challenge(token=str(token), ip=portal_ip, raw=raw)

    def logout(self, username: str, ip: str) -> dict:
        callback = self._make_callback()
        raw = self._request_jsonp(
            "/cgi-bin/srun_portal",
            {
                "callback": callback,
                "action": "logout",
                "username": username,
                "ip": ip,
                "ac_id": self.config.ac_id,
                "_": str(int(time.time() * 1000)),
            },
        )
        self.logger.debug("logout response: %s", raw)
        return raw

    def ensure_login(self) -> LoginResult:
        status = self.get_status()
        self.logger.info("门户当前状态：%s", self.describe_status(status))
        current_username = (status.username or "").split("@", 1)[0]
        if status.online and current_username == self.config.base_username:
            return LoginResult(
                success=True,
                message=f"当前已经在线：{self.describe_status(status)}",
                ip=status.ip,
                raw=status.raw,
            )

        if status.online and not self.config.logout_existing_session:
            return LoginResult(
                success=False,
                message=(
                    f"当前已有其他账号在线：{status.username}。"
                    "如果要替换它，请启用 logout_existing_session。"
                ),
                ip=status.ip,
                raw=status.raw,
            )

        if status.online and self.config.logout_existing_session:
            existing_username = status.username or self.config.base_username
            self.logger.info("检测到当前设备已有在线状态：%s，先尝试下线后再重新登录。", self.describe_status(status))
            logout_ip = status.ip or self.resolve_local_ip()
            self.logout(existing_username, logout_ip)
            time.sleep(1)

        challenge = self.get_challenge(self.config.full_username, status.ip)
        ip = challenge.ip or status.ip or self.resolve_local_ip()
        self.logger.debug("Using portal client IP for login: %s", ip)
        artifacts = build_login_artifacts(
            username=self.config.full_username,
            password=self.config.password,
            ip=ip,
            token=challenge.token,
            ac_id=self.config.ac_id,
            enc_ver=self.config.enc_ver,
            n=self.config.n,
            type_=self.config.type,
        )
        self.logger.debug(
            "Prepared login artifacts: username=%s, ip=%s, hmd5=%s, chksum=%s, info_prefix=%s",
            self.config.full_username,
            ip,
            artifacts.hmd5,
            artifacts.chksum,
            artifacts.info[:32],
        )

        os_name = platform.system() or "Windows"
        os_version = platform.release() or "10"
        raw = self._request_jsonp(
            "/cgi-bin/srun_portal",
            {
                "callback": self._make_callback(),
                "action": "login",
                "username": self.config.full_username,
                "password": "{MD5}" + artifacts.hmd5,
                "os": f"{os_name} {os_version}".strip(),
                "name": os_name,
                "nas_ip": "",
                "double_stack": "0",
                "chksum": artifacts.chksum,
                "info": artifacts.info,
                "ac_id": self.config.ac_id,
                "ip": ip,
                "n": self.config.n,
                "type": self.config.type,
                "captchaVal": "",
                "ap_id": "",
                "ap_ip": "",
                "mac": "",
                "_": str(int(time.time() * 1000)),
            },
        )
        self.logger.debug("login response: %s", raw)

        success = raw.get("error") == "ok"
        message = raw.get("suc_msg") or raw.get("error_msg") or raw.get("error") or "Unknown response"
        if success:
            message = explain_login_success(raw, message)
        else:
            message = explain_login_error(raw, message)
            try:
                latest_status = self.get_status(ip)
                self.logger.debug("post-login rad_user_info response: %s", latest_status.raw)
            except Exception as exc:
                self.logger.debug("post-login status check failed: %s", exc)
        return LoginResult(success=success, message=message, ip=ip, raw=raw)

    @staticmethod
    def describe_status(status: OnlineStatus) -> str:
        if not status.online:
            return "未在线"

        parts = []
        if status.username:
            parts.append(f"账号={status.username}")
        if status.domain:
            parts.append(f"domain={status.domain}")
        if status.ip:
            parts.append(f"IP={status.ip}")
        if status.billing_name:
            parts.append(f"计费={status.billing_name}")
        if status.products_name:
            parts.append(f"套餐={status.products_name}")
        if status.online_device_total:
            parts.append(f"在线设备={status.online_device_total}")
        return "，".join(parts) if parts else "已在线"
