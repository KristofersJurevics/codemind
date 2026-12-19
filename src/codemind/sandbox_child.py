"""Untrusted patch and test entrypoint. Runs only inside the no-network child container."""

import json
import os
import subprocess
import tempfile
from pathlib import Path


def _emit(status: str, exit_code: int, stdout: str = "", stderr: str = "", error: str = ""):
    print(
        json.dumps(
            {
                "status": status,
                "exit_code": exit_code,
                "stdout": stdout[-65536:],
                "stderr": stderr[-65536:],
                "error": error,
            }
        )
    )


def main() -> int:
    workspace = Path("/workspace")
    patch_file = workspace / "__codemind_internal__" / "patch.diff"
    if not patch_file.is_file():
        _emit("failed", 2, error="Patch input was not present")
        return 2

    initialized = subprocess.run(
        ["git", "init", "--quiet", str(workspace)], capture_output=True, text=True, timeout=10
    )
    if initialized.returncode:
        _emit(
            "failed",
            initialized.returncode,
            stderr=initialized.stderr,
            error="Could not prepare workspace",
        )
        return initialized.returncode
    applied = subprocess.run(
        ["git", "-C", str(workspace), "apply", "--check", str(patch_file)],
        capture_output=True,
        text=True,
        timeout=20,
    )
    if applied.returncode:
        _emit(
            "failed",
            applied.returncode,
            stderr=applied.stderr,
            error="Patch does not apply to its base commit",
        )
        return applied.returncode
    applied = subprocess.run(
        ["git", "-C", str(workspace), "apply", str(patch_file)],
        capture_output=True,
        text=True,
        timeout=20,
    )
    if applied.returncode:
        _emit("failed", applied.returncode, stderr=applied.stderr, error="Patch application failed")
        return applied.returncode

    try:
        command = json.loads(os.environ["CODEMIND_TEST_COMMAND"])
        timeout_seconds = int(os.environ["CODEMIND_TEST_TIMEOUT"])
    except (KeyError, ValueError, json.JSONDecodeError):
        _emit("failed", 2, error="Invalid test command configuration")
        return 2
    if (
        not isinstance(command, list)
        or not command
        or command[0] not in {"python", "python3", "pytest"}
    ):
        _emit("failed", 2, error="Unsupported test command")
        return 2

    env = {
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "HOME": "/tmp",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONPYCACHEPREFIX": "/tmp/pycache",
    }
    try:
        with tempfile.TemporaryFile() as stdout_file, tempfile.TemporaryFile() as stderr_file:
            completed = subprocess.run(
                command,
                cwd=workspace,
                env=env,
                stdout=stdout_file,
                stderr=stderr_file,
                timeout=timeout_seconds,
                check=False,
            )
            if stdout_file.tell() > 65536:
                stdout_file.seek(-65536, os.SEEK_END)
            else:
                stdout_file.seek(0)
            if stderr_file.tell() > 65536:
                stderr_file.seek(-65536, os.SEEK_END)
            else:
                stderr_file.seek(0)
            stdout = stdout_file.read(65536).decode("utf-8", errors="replace")
            stderr = stderr_file.read(65536).decode("utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        _emit("timed_out", 124, error=f"Test command exceeded {timeout_seconds} seconds")
        return 124
    except OSError as exc:
        _emit("failed", 127, error=f"Could not start test command: {exc.__class__.__name__}")
        return 127

    status = "passed" if completed.returncode == 0 else "failed"
    _emit(status, completed.returncode, stdout, stderr)
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
