"""Choosing which Shinylive assets version to use.

A version input is one of:

* an exact version, such as `"0.11.0"`
* a series, such as `"0.11.*"` (the highest 0.11.x)
* `"latest"` or `"*"` (the newest release)

For a series or `"latest"`, GitHub is checked for new releases at most once a day
(once an hour after a failed check).

This matches the R package (posit-dev/r-shinylive#218). Both packages use the same
cache folder and the same `versions.json` file, so they choose the same version.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
import warnings
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal, NamedTuple, Optional, cast

from ._version import (
    SHINYLIVE_ASSETS_VERSION_DEFAULT,
    SHINYLIVE_ASSETS_VERSION_FALLBACK,
)

VERSIONS_CHECK_HOURS = 24
VERSIONS_RETRY_HOURS = 1
VERSIONS_TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
ASSETS_RELEASES_API_URL = "https://api.github.com/repos/posit-dev/shinylive/releases"
GITHUB_TIMEOUT_SECONDS = 3


class VersionSpec(NamedTuple):
    kind: Literal["exact", "pattern", "latest"]
    value: str
    prefix: tuple[int, ...]


def parse_assets_version(x: str) -> VersionSpec:
    if x in ("latest", "*"):
        return VersionSpec("latest", x, ())
    if re.fullmatch(r"[0-9]+(\.[0-9]+)*", x):
        return VersionSpec("exact", x, _parts(x))
    if re.fullmatch(r"[0-9]+(\.[0-9]+)*\.\*", x):
        return VersionSpec("pattern", x, _parts(x[:-2]))
    raise ValueError(
        f"Invalid Shinylive assets version: {x!r}. Use an exact version "
        '("0.11.0"), a series ("0.11.*"), or "latest" (or "*").'
    )


def _parts(x: str) -> tuple[int, ...]:
    return tuple(int(p) for p in x.split("."))


def _is_version(x: str) -> bool:
    return re.fullmatch(r"[0-9]+(\.[0-9]+)*", x) is not None


def assets_version_matches(version: str, spec: VersionSpec) -> bool:
    if not _is_version(version):
        return False
    parts = _parts(version)
    if spec.kind == "latest":
        return True
    if spec.kind == "exact":
        return parts == spec.prefix
    n = len(spec.prefix)
    return len(parts) > n and parts[:n] == spec.prefix


def max_version(versions: list[str]) -> str:
    return max(versions, key=_parts)


# versions.json -------------------------------------------------------------------
#
# Saved in the assets cache folder, and shared with the R package:
# {
#   "checked_at": "2026-11-20T17:03:00Z",
#   "versions": ["0.11.0", "0.10.17"],
#   "error": "<reason>"            # only when the last check failed
# }
#
# Older versions also wrote a "latest" field. It is ignored when read.


@dataclass
class VersionsInfo:
    checked_at: datetime
    versions: list[str] = field(default_factory=list[str])
    error: Optional[str] = None


def versions_json_path(dir: str | Path) -> Path:
    return Path(dir) / "versions.json"


def read_versions_json(dir: str | Path) -> VersionsInfo | None:
    # Return `None` for a missing or broken file, so the next check rewrites it
    try:
        with open(versions_json_path(dir), "r", encoding="utf-8") as f:
            data: dict[str, Any] = json.load(f)
        checked_at = datetime.strptime(
            data["checked_at"], VERSIONS_TIME_FORMAT
        ).replace(tzinfo=timezone.utc)
        raw: Any = data.get("versions")
        versions = cast("list[Any]", raw) if isinstance(raw, list) else []
        error = data.get("error")
        return VersionsInfo(
            checked_at=checked_at,
            versions=[v for v in versions if isinstance(v, str)],
            error=error if isinstance(error, str) else None,
        )
    except Exception:
        return None


def write_versions_json(info: VersionsInfo, dir: str | Path) -> None:
    dir = Path(dir)
    dir.mkdir(parents=True, exist_ok=True)
    data: dict[str, object] = {
        "checked_at": info.checked_at.strftime(VERSIONS_TIME_FORMAT),
        "versions": info.versions,
    }
    if info.error is not None:
        data["error"] = info.error
    # Write to a temp file and rename, so other processes never read a half-written
    # file. The "versions-" prefix lets `assets cleanup` remove leftovers.
    fd, tmp = tempfile.mkstemp(prefix="versions-", suffix=".json", dir=dir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(tmp, versions_json_path(dir))
    finally:
        Path(tmp).unlink(missing_ok=True)


def versions_check_due(info: VersionsInfo | None, now: datetime) -> bool:
    if info is None:
        return True
    hours = (now - info.checked_at).total_seconds() / 3600
    if hours < 0:
        # The clock changed
        return True
    wait = VERSIONS_CHECK_HOURS if info.error is None else VERSIONS_RETRY_HOURS
    return hours >= wait


def check_versions_info(
    info: VersionsInfo | None, *, now: Optional[datetime] = None
) -> VersionsInfo | None:
    """Fetch the full release list from GitHub when a check is due, and return the
    new versions info, or `info` itself when no check is due. A failed check records
    `error` but keeps the old versions. Nothing is saved; see
    `save_versions_json()`."""
    now = now or datetime.now(timezone.utc)
    if not versions_check_due(info, now):
        return info
    try:
        return VersionsInfo(checked_at=now, versions=fetch_assets_versions())
    except Exception as e:
        return VersionsInfo(
            checked_at=now,
            versions=info.versions if info else [],
            error=str(e) or type(e).__name__,
        )


def save_versions_json(info: VersionsInfo, dir: str | Path) -> None:
    """Save `versions.json`, ignoring a read-only cache (such as in a Docker image),
    which must not stop the export. Later commands then read the old file. Since it
    too only names downloaded versions, they still choose a downloaded version."""
    try:
        write_versions_json(info, dir)
    except OSError:
        pass


def drop_versions_newer_than(
    info: VersionsInfo, spec: VersionSpec, chosen: str, error: str, now: datetime
) -> VersionsInfo:
    """Return `info` without the releases matching `spec` that are newer than
    `chosen`, as after they failed to download. Since `error` is set, the next
    check is in `VERSIONS_RETRY_HOURS`."""
    return VersionsInfo(
        checked_at=now,
        versions=[
            v
            for v in info.versions
            if not (assets_version_matches(v, spec) and _parts(v) > _parts(chosen))
        ],
        error=error,
    )


def _get_github_json(url: str, token: Optional[str]) -> Any:
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    # Each step (connecting, and each read) may take at most this long, so an
    # unreachable GitHub fails fast instead of holding up the command.
    with urllib.request.urlopen(req, timeout=GITHUB_TIMEOUT_SECONDS) as resp:
        return json.load(resp)


def fetch_assets_versions() -> list[str]:
    """Return all published (not draft, not prerelease) release versions."""
    token = os.environ.get("GITHUB_PAT") or os.environ.get("GITHUB_TOKEN")
    versions: list[str] = []
    page = 1
    while True:
        url = f"{ASSETS_RELEASES_API_URL}?per_page=100&page={page}"
        try:
            releases = _get_github_json(url, token)
        except urllib.error.HTTPError as e:
            # An expired or wrong token fails, but public releases need no token
            if e.code != 401 or not token:
                raise
            token = None
            releases = _get_github_json(url, token)
        for r in releases:
            if r.get("draft") or r.get("prerelease"):
                continue
            version = re.sub("^v", "", str(r.get("tag_name", "")))
            if _is_version(version):
                versions.append(version)
        if len(releases) < 100:
            return versions
        page += 1


# Resolving a version ---------------------------------------------------------------

_memo: dict[tuple[str, str, bool, bool], str] = {}
# Versions already warned about, plus `_EMPTY_ENV` once its warning is shown
_warned: set[str] = set()
_EMPTY_ENV = "SHINYLIVE_ASSETS_VERSION="
# The version used by this process, once chosen. See `assets_version()`.
_session_version: Optional[str] = None


def _reset() -> None:
    global _session_version
    _memo.clear()
    _warned.clear()
    _session_version = None


def assets_version_input(version: Optional[str] = None) -> str:
    """Return the version input to use: a non-`None` value wins, then the
    `SHINYLIVE_ASSETS_VERSION` environment variable, then the package default.
    An empty environment variable warns (once per process) and uses the default."""
    if version is not None:
        return version
    env = os.environ.get("SHINYLIVE_ASSETS_VERSION")
    if env is None:
        return SHINYLIVE_ASSETS_VERSION_DEFAULT
    if env == "":
        # Probably set by mistake. This runs many times in one export, so warn once.
        if _EMPTY_ENV not in _warned:
            _warned.add(_EMPTY_ENV)
            _warn(
                "SHINYLIVE_ASSETS_VERSION is set to an empty string. Using the "
                f"default {SHINYLIVE_ASSETS_VERSION_DEFAULT!r} series. Unset it, "
                "or set it to a version."
            )
        return SHINYLIVE_ASSETS_VERSION_DEFAULT
    try:
        parse_assets_version(env)
    except ValueError as e:
        raise ValueError(
            f"Bad SHINYLIVE_ASSETS_VERSION environment variable. {e}"
        ) from None
    return env


def assets_version() -> str:
    """Return the exact assets version used by this process.

    The first call resolves the version (which may use the network or download the
    assets). Later calls return the same version, so one command uses one version.
    """
    global _session_version
    if _session_version is None:
        _session_version = resolve_assets_version(assets_version_input())
    return _session_version


def set_assets_version(version: str) -> None:
    """Set the exact assets version that `assets_version()` returns."""
    global _session_version
    if version != _session_version:
        from ._deps import clear_pyodide_caches

        # The cached Pyodide package data belongs to the old version
        clear_pyodide_caches()
    _session_version = version


def local_assets_versions(dir: str | Path) -> list[str]:
    """Versions of the downloaded assets in `dir`, newest first."""
    dir = Path(dir)
    if not dir.is_dir():
        return []
    versions = [
        p.name.removeprefix("shinylive-")
        for p in dir.iterdir()
        if p.name.startswith("shinylive-") and p.is_dir()
    ]
    return sorted([v for v in versions if _is_version(v)], key=_parts, reverse=True)


def resolve_assets_version(
    version: str,
    dir: Optional[str | Path] = None,
    *,
    now: Optional[datetime] = None,
    download: bool = True,
    check: bool = True,
    warn: bool = True,
) -> str:
    """Return an exact assets version for an exact version, a series, or `"latest"`.

    When `download=True`, the chosen version is downloaded if needed. For a series or
    `"latest"`, if that fails, the highest downloaded match is used instead. When
    `check=False`, only the saved `versions.json` is read (no network), and it is
    never written. Otherwise, a new check is saved only when the chosen version is
    downloaded; if it fails to download, the newer matching releases are left out of
    the saved list. When `warn=False`, an exact version outside the default series
    does not warn.
    """
    from ._assets import shinylive_cache_dir

    spec = parse_assets_version(version)
    dir = Path(dir) if dir is not None else Path(shinylive_cache_dir())
    if spec.kind == "exact":
        return _resolve_exact(spec.value, dir, download=download, warn=warn)

    key = (spec.value, str(dir), download, check)
    if key in _memo:
        return _memo[key]

    info = read_versions_json(dir)
    saved_info = info
    if check:
        info = check_versions_info(info, now=now)
    local = local_assets_versions(dir)
    chosen = _choose_version(spec, info, local, check=check)
    if download and chosen not in local:
        wanted = chosen
        chosen, error = _download_or_fall_back(spec, chosen, dir, local)
        if error is not None and check and info is not None:
            info = drop_versions_newer_than(
                info,
                spec,
                chosen,
                error=f"Can't download Shinylive assets v{wanted}: {error}",
                now=now or datetime.now(timezone.utc),
            )

    # Save only once the chosen version is downloaded. Later commands that only read
    # `versions.json` (like the Quarto ones, here or in the R package) then choose
    # this downloaded version, and never one they would have to download.
    if (
        check
        and info is not None
        and info is not saved_info
        and chosen in local_assets_versions(dir)
    ):
        save_versions_json(info, dir)

    _memo[key] = chosen
    return chosen


def _resolve_exact(version: str, dir: Path, *, download: bool, warn: bool) -> str:
    from ._assets import download_shinylive

    if warn:
        _warn_outside_default(version)
    if download and version not in local_assets_versions(dir):
        try:
            download_shinylive(destdir=dir, version=version)
        except Exception as e:
            raise RuntimeError(
                f"Can't download Shinylive assets v{version}. Check that this "
                "version exists and that you are online."
            ) from e
    return version


def _choose_version(
    spec: VersionSpec, info: VersionsInfo | None, local: list[str], *, check: bool
) -> str:
    """Return the highest known or downloaded match, else the fallback version (for
    a series that holds it)."""
    released = info.versions if info else []
    known = list(dict.fromkeys(released + local))
    matches = [v for v in known if assets_version_matches(v, spec)]
    fallback = _fallback_for(spec)
    if len(matches) == 0:
        if fallback is None:
            failed = (
                f" The last check for releases failed: {info.error}."
                if check and info is not None and info.error is not None
                else ""
            )
            raise RuntimeError(
                f"No Shinylive assets version matches {spec.value!r}. "
                f"Known versions: {', '.join(known) or '(none)'}.{failed} "
                "Pass an exact version instead, such as "
                f"{SHINYLIVE_ASSETS_VERSION_FALLBACK!r}."
            )
        matches = [fallback]
    chosen = max_version(matches)

    # The last check (or the download after it) failed, so the result may be old.
    # Every process warns until the next check, as each of them may use an old
    # version.
    if check and info is not None and info.error is not None:
        retry_at = info.checked_at + timedelta(hours=VERSIONS_RETRY_HOURS)
        _warn(
            f"The check for new Shinylive assets releases at "
            f"{info.checked_at.strftime(VERSIONS_TIME_FORMAT)} failed: {info.error}. "
            f"Using v{chosen}, which may not be the newest {spec.value!r} release. "
            f"GitHub is checked again after {retry_at.strftime(VERSIONS_TIME_FORMAT)}. "
            "Set GITHUB_PAT if GitHub is limiting requests, or pass an exact version."
        )
    return chosen


def _fallback_for(spec: VersionSpec) -> Optional[str]:
    """The fallback version, used when nothing else matches, but only for a series
    that holds it. `"latest"` never uses it: with no known release, it is an error."""
    fallback = SHINYLIVE_ASSETS_VERSION_FALLBACK
    if spec.kind == "pattern" and assets_version_matches(fallback, spec):
        return fallback
    return None


def _download_or_fall_back(
    spec: VersionSpec, chosen: str, dir: Path, local: list[str]
) -> tuple[str, Optional[Exception]]:
    """Download `chosen`. If that fails, use the highest downloaded match, or download
    the fallback version when nothing matching is downloaded. Also return the error
    of the failed download of `chosen`, if any."""
    from ._assets import download_shinylive

    try:
        download_shinylive(destdir=dir, version=chosen)
        return chosen, None
    except Exception as e:
        error = e

    local_matches = [v for v in local if assets_version_matches(v, spec)]
    fallback = _fallback_for(spec)
    fallback_note = ""
    if len(local_matches) == 0 and fallback is not None and chosen != fallback:
        try:
            download_shinylive(destdir=dir, version=fallback)
            local_matches = [fallback]
        except Exception as e:
            fallback_note = f" The fallback v{fallback} also failed: {e}."
    if len(local_matches) == 0:
        raise RuntimeError(
            f"Can't download Shinylive assets v{chosen}.{fallback_note} Shinylive assets "
            "must be downloaded once while online. Or pass the exact version "
            "of downloaded assets."
        ) from error
    used = max_version(local_matches)
    _warn(
        f"Can't download Shinylive assets v{chosen}. Using downloaded "
        f"v{used} instead. ({error})"
    )
    return used, error


def _warn_outside_default(version: str) -> None:
    default = parse_assets_version(SHINYLIVE_ASSETS_VERSION_DEFAULT)
    if assets_version_matches(version, default) or version in _warned:
        return
    _warned.add(version)
    _warn(
        f"Shinylive assets v{version} are outside the default "
        f"{SHINYLIVE_ASSETS_VERSION_DEFAULT!r} series for this version of shinylive. "
        "Unexpected behavior may occur."
    )


class ShinyliveWarning(UserWarning):
    """A warning from shinylive. The command line prints only its message."""


def _warn(message: str) -> None:
    """Warn, pointing at the first caller outside the shinylive package."""
    package_dir = str(Path(__file__).parent) + os.sep  # not `shinylive_extra/`
    frame = sys._getframe(1)
    stacklevel = 2
    while frame.f_back is not None and frame.f_code.co_filename.startswith(package_dir):
        frame = frame.f_back
        stacklevel += 1
    warnings.warn(message, ShinyliveWarning, stacklevel=stacklevel)
