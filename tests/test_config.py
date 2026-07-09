from pathlib import Path
import tempfile
import unittest

from lzu_autologin.config import AppConfig, load_config, save_config


class ConfigTests(unittest.TestCase):
    def test_current_defaults_match_lzu_portal(self) -> None:
        config = AppConfig.create(username="student", password="Passw0rd!")
        self.assertEqual(config.domain, "@study")
        self.assertEqual(config.ac_id, "1")
        self.assertEqual(config.login_attempts, 5)

    def test_full_username_appends_domain(self) -> None:
        config = AppConfig.create(username="student", password="Passw0rd!", domain="@study")
        self.assertEqual(config.full_username, "student@study")
        self.assertEqual(config.base_username, "student")

    def test_round_trip_save_and_load(self) -> None:
        config = AppConfig.create(
            username="student",
            password="Passw0rd!",
            domain="@study",
            wifi_profiles=["iLZU", "LZU"],
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "settings.local.json"
            save_config(path, config)
            loaded = load_config(path)

        self.assertEqual(loaded.username, "student")
        self.assertEqual(loaded.full_username, "student@study")
        self.assertEqual(loaded.password, "Passw0rd!")
        self.assertEqual(loaded.wifi_profiles, ["iLZU", "LZU"])
        self.assertEqual(loaded.ac_id, "1")
        self.assertEqual(loaded.login_attempts, 5)

    def test_load_legacy_config_gets_current_runtime_defaults(self) -> None:
        config = AppConfig.create(
            username="student",
            password="Passw0rd!",
            domain="@study",
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "settings.local.json"
            save_config(path, config)
            raw = path.read_text(encoding="utf-8")
            raw = raw.replace('  "ac_id": "1",\n', "")
            raw = raw.replace('  "login_attempts": 5,\n', "")
            path.write_text(raw, encoding="utf-8")
            loaded = load_config(path)

        self.assertEqual(loaded.ac_id, "1")
        self.assertEqual(loaded.login_attempts, 5)
