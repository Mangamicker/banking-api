# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Downloads the SDK version pinned in pyproject.toml from the private registry.

A dev version, such as 0.2.1.dev44, comes from the dev repository and any other
from the release repository. Signs the request with an AWS session through the
AWS CLI. Run it before
`uv sync`, once per new pin, on any operating system:

    uv run scripts/download_sdk.py --profile aws-tech-learn

The header above makes `uv run` start it on its own, without installing the
project, whose install needs the file this script downloads.
"""

import argparse
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = "corporate-ai-sdk"
WHEEL_PATH = re.compile(
    r"wheels/(?P<wheel>corporate_ai_sdk-(?P<version>[^-/]+)-py3-none-any\.whl)"
)
DEV_VERSION = re.compile(r".+\.dev\d+")


class PinError(Exception):
    """pyproject.toml does not pin an SDK wheel under wheels/."""


def pinned_wheel(pyproject: str) -> tuple[str, str]:
    """Returns the pinned wheel's file name and version."""
    config = tomllib.loads(pyproject)
    try:
        path = config["tool"]["uv"]["sources"][PACKAGE]["path"]
    except KeyError:
        path = None
    match = WHEEL_PATH.fullmatch(path) if isinstance(path, str) else None
    if match is None:
        raise PinError(f"No {PACKAGE} wheel is pinned in pyproject.toml.")
    return match["wheel"], match["version"]


def repository(version: str) -> str:
    if DEV_VERSION.fullmatch(version):
        return "corporate-ai-sdk-dev"
    return "corporate-ai-sdk-release"


def download_command(
    aws: str, wheel: str, version: str, target: Path, profile: str | None
) -> list[str]:
    command = [
        aws,
        "codeartifact",
        "get-package-version-asset",
        "--region",
        "us-east-2",
        "--domain",
        "corporate-ai",
        "--repository",
        repository(version),
        "--format",
        "pypi",
        "--package",
        PACKAGE,
        "--package-version",
        version,
        "--asset",
        wheel,
        str(target),
    ]
    if profile is not None:
        command += ["--profile", profile]
    return command


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Download the SDK version pinned in pyproject.toml into wheels/."
    )
    parser.add_argument(
        "--profile",
        help="AWS CLI profile to sign in with. Without it, the AWS CLI's default.",
    )
    profile: str | None = parser.parse_args(argv).profile

    try:
        wheel, version = pinned_wheel(
            (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        )
    except PinError as error:
        print(error, file=sys.stderr)
        return 1

    aws = shutil.which("aws")
    if aws is None:
        print("AWS CLI not found. Install AWS CLI 2.32 or later.", file=sys.stderr)
        return 1

    wheels = ROOT / "wheels"
    wheels.mkdir(exist_ok=True)
    result = subprocess.run(
        download_command(aws, wheel, version, wheels / wheel, profile),
        stdout=subprocess.DEVNULL,
        check=False,
    )
    if result.returncode != 0:
        return result.returncode
    print(f"Downloaded wheels/{wheel}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
