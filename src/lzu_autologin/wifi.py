from __future__ import annotations

from dataclasses import dataclass
import logging
import re
import subprocess
import time


@dataclass(slots=True)
class WifiState:
    interface_name: str | None
    state: str | None
    ssid: str | None


class WifiManager:
    def __init__(self, logger: logging.Logger) -> None:
        self.logger = logger

    def _run_netsh(self, *args: str, check: bool = True) -> str:
        completed = subprocess.run(
            ["netsh", *args],
            check=check,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return completed.stdout

    def current_state(self) -> WifiState:
        text = self._run_netsh("wlan", "show", "interfaces")
        interface_name = self._match_value(text, r"^\s*Name\s*:\s*(.+)$")
        state = self._match_value(text, r"^\s*State\s*:\s*(.+)$")
        ssid = None
        for line in text.splitlines():
            if re.match(r"^\s*BSSID\s*:", line):
                continue
            match = re.match(r"^\s*SSID\s*:\s*(.+)$", line)
            if match:
                candidate = match.group(1).strip()
                ssid = candidate if candidate else None
                break
        return WifiState(interface_name=interface_name, state=state, ssid=ssid)

    def visible_ssids(self) -> set[str]:
        text = self._run_netsh("wlan", "show", "networks", "mode=bssid")
        found = set()
        for line in text.splitlines():
            match = re.match(r"^\s*SSID\s+\d+\s*:\s*(.+)$", line)
            if match:
                ssid = match.group(1).strip()
                if ssid:
                    found.add(ssid)
        return found

    def saved_profiles(self) -> set[str]:
        text = self._run_netsh("wlan", "show", "profiles")
        profiles = set()
        for line in text.splitlines():
            if "Profile" not in line or ":" not in line:
                continue
            profiles.add(line.split(":", 1)[1].strip())
        return profiles

    def connect(self, profile_name: str, interface_name: str | None = None) -> None:
        args = ["wlan", "connect", f"name={profile_name}"]
        if interface_name:
            args.append(f"interface={interface_name}")
        self._run_netsh(*args, check=False)

    def ensure_connected(
        self,
        *,
        target_profiles: list[str],
        timeout_seconds: int,
        retry_interval_seconds: int,
        force_switch_wifi: bool,
    ) -> WifiState:
        state = self.current_state()
        self.logger.debug(
            "Current Wi-Fi state: interface=%s, state=%s, ssid=%s",
            state.interface_name,
            state.state,
            state.ssid,
        )
        if state.ssid in target_profiles and (state.state or "").lower() == "connected":
            self.logger.info("Already connected to target Wi-Fi: %s", state.ssid)
            return state

        visible = self.visible_ssids()
        saved = self.saved_profiles()
        candidates = [profile for profile in target_profiles if profile in visible and profile in saved]
        self.logger.debug("Visible SSIDs: %s", sorted(visible))
        self.logger.debug("Saved Wi-Fi profiles: %s", sorted(saved))
        self.logger.debug("Target Wi-Fi candidates: %s", candidates)

        if state.ssid and state.ssid not in target_profiles and not force_switch_wifi:
            self.logger.info(
                "Connected to non-target Wi-Fi %s and force switch is disabled; keeping current connection.",
                state.ssid,
            )
            return state

        if not candidates:
            self.logger.info("No target campus Wi-Fi is currently visible.")
            return state

        profile = candidates[0]
        self.logger.info("Trying to connect to campus Wi-Fi profile %s", profile)
        self.connect(profile, state.interface_name)

        deadline = time.time() + timeout_seconds
        while time.time() < deadline:
            current = self.current_state()
            if current.ssid == profile and (current.state or "").lower() == "connected":
                self.logger.info("Connected to %s", profile)
                return current
            time.sleep(retry_interval_seconds)

        self.logger.warning("Timed out while connecting to %s", profile)
        return self.current_state()

    @staticmethod
    def _match_value(text: str, pattern: str) -> str | None:
        match = re.search(pattern, text, flags=re.MULTILINE)
        if not match:
            return None
        value = match.group(1).strip()
        return value or None
