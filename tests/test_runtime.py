from pathlib import Path
import unittest
from unittest.mock import patch

from lzu_autologin.paths import default_config_path, default_log_path
from lzu_autologin.tasks import build_task_action


class RuntimeTests(unittest.TestCase):
    def test_default_paths_fall_back_to_appdata_when_legacy_is_missing(self) -> None:
        app_root = Path(r"C:\Users\Test\AppData\Local\LZU Auto Login")
        with patch("lzu_autologin.paths.is_frozen", return_value=False), patch(
            "lzu_autologin.paths.legacy_config_path", return_value=Path(r"D:\repo\config\settings.local.json")
        ), patch("pathlib.Path.exists", return_value=False), patch(
            "lzu_autologin.paths.app_data_root", return_value=app_root
        ):
            self.assertEqual(default_config_path(), app_root / "config" / "settings.local.json")
            self.assertEqual(default_log_path(), app_root / "logs" / "lzu-autologin.log")

    def test_build_task_action_prefers_packaged_executable(self) -> None:
        config_path = Path(r"C:\Users\Test\AppData\Local\LZU Auto Login\config\settings.local.json")
        exe_path = Path(r"D:\repo\dist\lzu-autologin.exe")
        with patch("lzu_autologin.tasks.packaged_executable_path", return_value=exe_path), patch(
            "pathlib.Path.exists", return_value=True
        ):
            action = build_task_action(config_path)

        self.assertEqual(action.execute, str(exe_path))
        self.assertEqual(action.arguments, ["run", "--config", str(config_path)])

    def test_build_task_action_falls_back_to_powershell_runner(self) -> None:
        config_path = Path(r"C:\Users\Test\AppData\Local\LZU Auto Login\config\settings.local.json")
        runner_root = Path(r"D:\repo")
        with patch("lzu_autologin.tasks.packaged_executable_path", return_value=runner_root / "dist" / "lzu-autologin.exe"), patch(
            "pathlib.Path.exists", return_value=False
        ), patch("lzu_autologin.tasks.repo_root", return_value=runner_root):
            action = build_task_action(config_path)

        self.assertEqual(action.execute, "powershell.exe")
        self.assertEqual(
            action.arguments,
            [
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(runner_root / "scripts" / "run-autologin.ps1"),
                "-ConfigPath",
                str(config_path),
            ],
        )
