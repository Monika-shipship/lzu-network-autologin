from __future__ import annotations

import ctypes
import base64
from dataclasses import dataclass
from pathlib import Path
import re
import subprocess

from .paths import packaged_executable_path, repo_root

TASK_DESCRIPTION = "Connect campus Wi-Fi and log in to the LZU portal automatically."


@dataclass(slots=True)
class TaskAction:
    execute: str
    arguments: list[str]

    @property
    def argument_string(self) -> str:
        return subprocess.list2cmdline(self.arguments)

    @property
    def command_line(self) -> str:
        return subprocess.list2cmdline([self.execute, *self.arguments])


def is_running_as_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def build_task_action(config_path: Path) -> TaskAction:
    dist_executable = packaged_executable_path()
    if dist_executable.exists():
        return TaskAction(
            execute=str(dist_executable),
            arguments=["run", "--config", str(config_path)],
        )

    runner_script = repo_root() / "scripts" / "run-autologin.ps1"
    return TaskAction(
        execute="powershell.exe",
        arguments=[
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(runner_script),
            "-ConfigPath",
            str(config_path),
        ],
    )


def install_scheduled_task(task_name: str, action: TaskAction, *, run_now: bool = False) -> None:
    escaped_task_name = _escape_powershell(task_name)
    escaped_execute = _escape_powershell(action.execute)
    escaped_arguments = _escape_powershell(action.argument_string)
    escaped_description = _escape_powershell(TASK_DESCRIPTION)
    start_command = "Start-ScheduledTask -TaskName $taskName" if run_now else ""
    script = f"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$taskName = '{escaped_task_name}'
$userId = "$env:USERDOMAIN\\$env:USERNAME"
$action = New-ScheduledTaskAction -Execute '{escaped_execute}' -Argument '{escaped_arguments}'
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -StartWhenAvailable
$principal = New-ScheduledTaskPrincipal -UserId $userId -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Description '{escaped_description}' -Force | Out-Null
{start_command}
"""
    _run_windows_powershell(script)


def remove_scheduled_task(task_name: str) -> None:
    escaped_task_name = _escape_powershell(task_name)
    script = f"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$taskName = '{escaped_task_name}'
if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) {{
  Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
}}
"""
    _run_windows_powershell(script)


def _run_windows_powershell(script: str) -> None:
    encoded = base64.b64encode(script.encode("utf-16le")).decode("ascii")
    completed = subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-OutputFormat",
            "Text",
            "-EncodedCommand",
            encoded,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if completed.returncode == 0:
        return

    detail = completed.stderr.strip() or completed.stdout.strip() or "Unknown PowerShell error"
    detail = _clean_powershell_error(detail)
    raise RuntimeError(detail)


def _escape_powershell(text: str) -> str:
    return text.replace("'", "''")


def _clean_powershell_error(text: str) -> str:
    cleaned = text.replace("_x000D__x000A_", "\n").replace("_x000D_", "\n")
    cleaned = re.sub(r"^#<\s*CLIXML\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"</?Objs[^>]*>", "", cleaned)
    cleaned = re.sub(r"</?Obj[^>]*>", "", cleaned)
    cleaned = re.sub(r"</?S[^>]*>", "", cleaned)
    cleaned = re.sub(r"</?TN[^>]*>", "", cleaned)
    cleaned = re.sub(r"</?MS[^>]*>", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or text.strip()
