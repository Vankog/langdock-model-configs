import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path
from zipfile import ZipFile

import pytest

SOURCE = Path(__file__).resolve().parents[1]
HAS_CHECKOUT = (SOURCE / ".git").exists()
COMMAND = "langdock-model-configs"
Invoke = Callable[[str], subprocess.CompletedProcess[str]]


@pytest.fixture(scope="session", params=["checkout", "ZIP"] if HAS_CHECKOUT else ["ZIP"])
def source(request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory) -> Path:
    if request.param == "checkout" or not HAS_CHECKOUT:
        return SOURCE

    # Use the working contents of tracked files, not a possibly older HEAD.
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=SOURCE)
    work = tmp_path_factory.mktemp("source distribution")
    archive = work / "source.zip"
    with ZipFile(archive, "w") as zipped:
        for encoded in tracked.split(b"\0"):
            if encoded and (file := SOURCE / os.fsdecode(encoded)).is_file():
                zipped.write(file, file.relative_to(SOURCE))
    with ZipFile(archive) as zipped:
        zipped.extractall(work / "extracted")
    return work / "extracted"


@pytest.fixture(scope="session")
def invoke(source: Path, tmp_path_factory: pytest.TempPathFactory) -> Invoke:
    outside = tmp_path_factory.mktemp("caller")
    uv = shutil.which("uv")
    assert uv is not None, "Install uv to run the documented commands"

    # Keep OS and uv storage locations, not credentials or installed CLI tools.
    keep = {
        "APPDATA", "HOME", "LOCALAPPDATA", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR",
        "USERPROFILE", "UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR", "XDG_CACHE_HOME",
        "XDG_DATA_HOME",
    }
    env = {key: value for key, value in os.environ.items() if key in keep}
    env.update(PATH="", UV_PROJECT_ENVIRONMENT=str(outside / "venv"), UV_PYTHON=sys.executable)

    def run(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [uv, *args], cwd=outside, env=env, capture_output=True, text=True, check=False,
        )

    setup = run("sync", "--offline", "--locked", "--no-dev", "--project", str(source))
    assert setup.returncode == 0, setup.stderr

    def command(option: str) -> subprocess.CompletedProcess[str]:
        return run("run", "--offline", "--frozen", "--no-dev", "--project", str(source), COMMAND, option)

    return command


def test_help_identifies_the_command_and_its_purpose(invoke: Invoke) -> None:
    help_text = invoke("--help")
    assert help_text.returncode == 0, help_text.stderr
    assert COMMAND in help_text.stdout
    assert "VS Code" in help_text.stdout


def test_version_identifies_the_installed_distribution(invoke: Invoke) -> None:
    result = invoke("--version")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == f"{COMMAND} {version(COMMAND)}"
