import subprocess
from pathlib import Path

import pytest

import download_sdk

WHEEL = "corporate_ai_sdk-0.2.0-py3-none-any.whl"
PIN = f'[tool.uv.sources]\ncorporate-ai-sdk = {{ path = "wheels/{WHEEL}" }}\n'


class FakeRun:
    def __init__(self, returncode: int) -> None:
        self.returncode = returncode
        self.commands: list[list[str]] = []

    def __call__(
        self, command: list[str], **_: object
    ) -> subprocess.CompletedProcess[bytes]:
        self.commands.append(command)
        return subprocess.CompletedProcess(command, self.returncode)


@pytest.fixture
def root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    (tmp_path / "pyproject.toml").write_text(PIN, encoding="utf-8")
    monkeypatch.setattr(download_sdk, "ROOT", tmp_path)
    use_aws(monkeypatch, "/stand-in/aws")
    return tmp_path


def use_aws(monkeypatch: pytest.MonkeyPatch, aws: str | None) -> None:
    def which(name: str) -> str | None:
        return aws if name == "aws" else None

    monkeypatch.setattr(download_sdk.shutil, "which", which)


def use_run(monkeypatch: pytest.MonkeyPatch, returncode: int) -> FakeRun:
    fake = FakeRun(returncode)
    monkeypatch.setattr(download_sdk.subprocess, "run", fake)
    return fake


def test_reads_the_pinned_wheel_and_version() -> None:
    assert download_sdk.pinned_wheel(PIN) == (WHEEL, "0.2.0")


@pytest.mark.parametrize(
    "pyproject",
    [
        "[project]\nname = 'x'\n",
        '[tool.uv.sources]\ncorporate-ai-sdk = { path = "../corporate-ai-sdk" }\n',
        '[tool.uv.sources]\ncorporate-ai-sdk = { path = "wheels/other-1.0.whl" }\n',
    ],
)
def test_rejects_a_missing_or_foreign_pin(pyproject: str) -> None:
    with pytest.raises(
        download_sdk.PinError,
        match=r"^No corporate-ai-sdk wheel is pinned in pyproject\.toml\.$",
    ):
        download_sdk.pinned_wheel(pyproject)


def test_downloads_the_pin_from_the_release_repository(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run = use_run(monkeypatch, 0)

    assert download_sdk.main([]) == 0

    assert run.commands == [
        [
            "/stand-in/aws",
            "codeartifact",
            "get-package-version-asset",
            "--region",
            "us-east-2",
            "--domain",
            "corporate-ai",
            "--repository",
            "corporate-ai-sdk-release",
            "--format",
            "pypi",
            "--package",
            "corporate-ai-sdk",
            "--package-version",
            "0.2.0",
            "--asset",
            WHEEL,
            str(root / "wheels" / WHEEL),
        ]
    ]
    assert (root / "wheels").is_dir()
    assert capsys.readouterr().out == f"Downloaded wheels/{WHEEL}\n"


def test_downloads_a_dev_pin_from_the_dev_repository(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    dev = "corporate_ai_sdk-0.2.1.dev44-py3-none-any.whl"
    (root / "pyproject.toml").write_text(PIN.replace(WHEEL, dev), encoding="utf-8")
    run = use_run(monkeypatch, 0)

    assert download_sdk.main([]) == 0

    command = run.commands[0]
    assert command[command.index("--repository") + 1] == "corporate-ai-sdk-dev"
    assert command[command.index("--package-version") + 1] == "0.2.1.dev44"
    assert command[command.index("--asset") + 1] == dev
    assert capsys.readouterr().out == f"Downloaded wheels/{dev}\n"


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("0.2.0", "corporate-ai-sdk-release"),
        ("1.10.3", "corporate-ai-sdk-release"),
        ("0.2.1.dev44", "corporate-ai-sdk-dev"),
        ("1.0.0.dev0", "corporate-ai-sdk-dev"),
    ],
)
def test_picks_the_repository_from_the_version(version: str, expected: str) -> None:
    assert download_sdk.repository(version) == expected


def test_passes_the_profile_to_the_aws_cli(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    run = use_run(monkeypatch, 0)

    assert download_sdk.main(["--profile", "stand-in"]) == 0

    assert run.commands[0][-2:] == ["--profile", "stand-in"]


def test_returns_the_aws_cli_exit_code(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    use_run(monkeypatch, 254)

    assert download_sdk.main([]) == 254

    assert capsys.readouterr().out == ""


def test_reports_a_missing_aws_cli(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    run = use_run(monkeypatch, 0)
    use_aws(monkeypatch, None)

    assert download_sdk.main([]) == 1

    assert run.commands == []
    assert capsys.readouterr().err == (
        "AWS CLI not found. Install AWS CLI 2.32 or later.\n"
    )
