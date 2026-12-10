from __future__ import annotations

import collections
import json
import sys
import warnings
from pathlib import Path
from typing import Any, Callable, Literal, MutableMapping, Optional

import click

from . import _assets, _deps, _export
from ._assets_version import (
    ShinyliveWarning,
    assets_version_input,
    parse_assets_version,
    resolve_assets_version,
    set_assets_version,
)
from ._url import ShinyliveApp, detect_app_language, url_decode
from ._utils import print_as_json
from ._version import (
    SHINYLIVE_ASSETS_VERSION_DEFAULT,
    SHINYLIVE_ASSETS_VERSION_FALLBACK,
    SHINYLIVE_PACKAGE_VERSION,
)


# Make sure commands are listed in the order they are added in the code.
class OrderedGroup(click.Group):
    def __init__(
        self,
        name: Optional[str] = None,
        commands: Optional[MutableMapping[str, click.Command]] = None,
        invoke_without_command: bool = False,
        no_args_is_help: bool | None = None,
        subcommand_metavar: str | None = None,
        chain: bool = False,
        result_callback: Callable[..., Any] | None = None,
        **kwargs: object,
    ):
        super(OrderedGroup, self).__init__(
            name,
            commands,
            invoke_without_command=invoke_without_command,
            no_args_is_help=no_args_is_help,
            subcommand_metavar=subcommand_metavar,
            chain=chain,
            result_callback=result_callback,
            **kwargs,
        )
        #: the registered subcommands by their exported names.
        self.commands = commands or collections.OrderedDict()

    def list_commands(self, ctx: click.Context) -> list[str]:
        return list(self.commands.keys())


version_txt = f"""
    \b
    shinylive Python package version: {SHINYLIVE_PACKAGE_VERSION}
    shinylive web assets series:      {SHINYLIVE_ASSETS_VERSION_DEFAULT}
"""

# CLI structure:
# * shinylive
#     * --version
#     * export APPDIR DESTDIR
#         * Options: --subdir, --full-shinylive, --template-params, --template-dir,
#           --assets-version, --verbose
#     * assets
#         * info
#             * Options: --dir
#         * download
#             * Options: --version, --dir, --url, --status/--no-status
#         * cleanup
#             * Options: --keep, --dir
#         * remove VERSION
#             * Options: --dir
#         * install-from-local BUILD
#             * Options: --version, --dir
#         * link-from-local BUILD
#             * Options: --version, --dir
#         * version
#     * extension
#         * info
#         * base-htmldeps
#             * Options: --sw-dir (required)
#         * language-resources
#         * app-resources
#             * Options: --json-file / stdin (required)
#     * url
#         * encode APP [FILES]...
#             * Options: --mode, --language, --view, --json, --no-header
#         * decode [URL]
#             * Options: --dir, --json


ASSETS_VERSION_HELP = f"""Shinylive assets version: an exact version
("{SHINYLIVE_ASSETS_VERSION_FALLBACK}"), a series ("{SHINYLIVE_ASSETS_VERSION_DEFAULT}",
the newest matching release), or "latest" (or "*", the newest release). For a series
or "latest", GitHub is checked for new releases at most once a day (once an hour after
a failed check). If the check fails, the newest known match (in the saved list or
already downloaded) is used with a warning. If nothing matches, it is an error, except
that the default series falls back to "{SHINYLIVE_ASSETS_VERSION_FALLBACK}". To avoid the check, use an exact version, such as "{SHINYLIVE_ASSETS_VERSION_FALLBACK}". Defaults to the SHINYLIVE_ASSETS_VERSION environment variable if set, and otherwise
"{SHINYLIVE_ASSETS_VERSION_DEFAULT}"."""


def check_assets_version(
    ctx: click.Context, param: click.Parameter, value: str | tuple[str, ...] | None
) -> str | tuple[str, ...] | None:
    """Click callback: reject a version input that is not an exact version, a series,
    or "latest" (or "*")."""
    values: tuple[str, ...] = (
        value if isinstance(value, tuple) else (() if value is None else (value,))
    )
    for v in values:
        try:
            parse_assets_version(v)
        except ValueError as e:
            raise click.BadParameter(str(e)) from e
    return value


def check_exact_assets_version(
    ctx: click.Context, param: click.Parameter, value: str | None
) -> str | None:
    """Click callback: reject a version input that is not an exact version."""
    check_assets_version(ctx, param, value)
    if value is not None and parse_assets_version(value).kind != "exact":
        raise click.BadParameter(
            f"Use an exact version, such as {SHINYLIVE_ASSETS_VERSION_FALLBACK!r}, "
            f"not {value!r}."
        )
    return value


def check_env_assets_version() -> None:
    """Give a usage error, not a traceback, for a bad SHINYLIVE_ASSETS_VERSION."""
    try:
        assets_version_input()
    except ValueError as e:
        raise click.UsageError(str(e)) from e


# #############################################################################
# ## Main
# #############################################################################


@click.group(
    invoke_without_command=True,
    no_args_is_help=True,
    help=version_txt,
    cls=OrderedGroup,
)
# > Add a --version option which immediately prints the version number and exits the
# > program.
@click.version_option(SHINYLIVE_PACKAGE_VERSION, message="%(version)s")
@click.pass_context
def main(ctx: click.Context) -> None:
    # A shinylive warning points at the first caller outside shinylive, which on
    # the command line is click. That place means nothing to the user, so print
    # only the message for shinylive warnings until the command ends. Other
    # warnings keep their place, so they can still be traced.
    format_warning = warnings.formatwarning

    def format_cli_warning(
        message: Warning | str,
        category: type[Warning],
        filename: str,
        lineno: int,
        line: Optional[str] = None,
    ) -> str:
        if issubclass(category, ShinyliveWarning):
            return f"{category.__name__}: {message}\n"
        return format_warning(message, category, filename, lineno, line)

    warnings.formatwarning = format_cli_warning
    ctx.call_on_close(lambda: setattr(warnings, "formatwarning", format_warning))


# #############################################################################
# ## Export
# #############################################################################


@main.command(
    short_help="Turn a Shiny app into a bundle that can be deployed to a static web host.",
    help="""
Turn a Shiny app into a bundle that can be deployed to a static web host.

APPDIR is the directory containing the Shiny application.

DESTDIR is the destination directory where the output files will be written to. This
directory can be deployed as a static web site.

APPDIR and DESTDIR must be separate folders: DESTDIR must not be APPDIR or hold it.

This command will not include folders named venv/, .venv/, or __pycache__/, or any
files or folders that start with '.'

After writing the output files, you can serve them locally with the following command:

    python3 -m http.server --directory DESTDIR --bind localhost 8008
""",
    no_args_is_help=True,
)
@click.argument("appdir", type=str)
@click.argument("destdir", type=str)
@click.option(
    "--subdir",
    type=str,
    default=None,
    help="Subdir in which to put the app.",
    show_default=True,
)
@click.option(
    "--full-shinylive",
    is_flag=True,
    default=False,
    help="Include the full Shinylive assets, including all Pyodide packages. Without this flag, only the packages needed to run the application are included.",
    show_default=True,
)
@click.option(
    "--template-params",
    default=None,
    help='A JSON string or a path to a JSON file containing template parameters to pass to the export template. E.g. \'{"title": "My App"}\'',
)
@click.option(
    "--template-dir",
    default=None,
    help="Path to the directory containing the mustache templates for the exported shinylive files.",
)
@click.option(
    "--assets-version",
    type=str,
    default=None,
    help=ASSETS_VERSION_HELP,
    callback=check_assets_version,
)
@click.option(
    "--verbose",
    is_flag=True,
    default=False,
    help="Print debugging information when copying files.",
    show_default=True,
)
def export(
    appdir: str,
    destdir: str,
    subdir: str | None,
    verbose: bool,
    full_shinylive: bool,
    template_dir: str | None,
    template_params: str | None,
    assets_version: str | None,
) -> None:
    if assets_version is None:
        check_env_assets_version()
    template_params_dict = None
    if template_params is not None:
        try:
            is_file = Path(template_params).is_file()
        except OSError:
            # Python < 3.14 raises for a JSON string longer than a file name can be
            is_file = False
        if is_file:
            with open(template_params, "r", encoding="utf-8") as f:
                template_params_dict = json.load(f)
        else:
            template_params_dict = json.loads(template_params)

    _export.export(
        appdir,
        destdir,
        subdir=subdir,
        verbose=verbose,
        full_shinylive=full_shinylive,
        template_dir=template_dir,
        template_params=template_params_dict,
        assets_version=assets_version,
    )


# #############################################################################
# ## Assets
# #############################################################################


@main.group(
    short_help="Manage local copy of Shinylive web assets.",
    help=f"""Manage local copy of Shinylive web assets
    {version_txt}
""",
    no_args_is_help=True,
    cls=OrderedGroup,
)
def assets() -> None:
    check_env_assets_version()


def upgrade_dir(dir: str | Path | None) -> Path:
    if dir is None:
        dir = _assets.shinylive_cache_dir()
    dir = Path(dir)
    return dir


@assets.command(
    name="info",
    help="Print information about the local assets.",
)
@click.option(
    "--dir",
    type=str,
    default=None,
    help="Directory where shinylive assets are stored (if not using the default).",
)
def assets_info(
    dir: Optional[str | Path],
) -> None:
    _assets.print_shinylive_local_info(destdir=upgrade_dir(dir))


@assets.command(help="""Download specific assets from the remote server.""")
@click.option(
    "--version",
    type=str,
    default=None,
    help=ASSETS_VERSION_HELP,
    callback=check_assets_version,
)
@click.option(
    "--dir",
    type=str,
    default=None,
    help="Directory to store shinylive assets (if not using the default).",
)
@click.option(
    "--url",
    type=str,
    default=None,
    help="A direct link to an assets tarball (such as a mirror) to download instead of the GitHub release. If used, --version is ignored; the folder made is the top-level folder of the tarball.",
)
@click.option(
    "--status/--no-status",
    is_flag=True,
    default=True,
    help="Enable/disable status output during download.",
)
def download(
    version: Optional[str],
    dir: Optional[str | Path],
    url: Optional[str],
    status: bool,
) -> None:
    _assets.download_shinylive(
        destdir=upgrade_dir(dir), version=version, url=url, status=status
    )


cleanup_help = "Remove all versions of local assets except the ones to keep."


@assets.command(
    short_help=cleanup_help,
    help=f"""{cleanup_help} Also removes temp files left by interrupted downloads.""",
)
@click.option(
    "--keep",
    type=str,
    multiple=True,
    callback=check_assets_version,
    help=f"""Version to keep: an exact version ("{SHINYLIVE_ASSETS_VERSION_FALLBACK}"),
    a series ("{SHINYLIVE_ASSETS_VERSION_DEFAULT}"), or "latest" (or "*"). For a series,
    only the newest downloaded match is kept. Can be used more than once. Defaults to
    "{SHINYLIVE_ASSETS_VERSION_DEFAULT}", plus the SHINYLIVE_ASSETS_VERSION environment
    variable if set.""",
)
@click.option(
    "--dir",
    type=str,
    default=None,
    help="Directory where shinylive assets are stored (if not using the default).",
)
def cleanup(
    keep: tuple[str, ...],
    dir: Optional[str | Path],
) -> None:
    _assets.cleanup_shinylive_assets(shinylive_dir=upgrade_dir(dir), keep=list(keep))


@assets.command(
    short_help="Remove a specific version of local copies of assets.",
    help=f"""Remove a specific version (`VERSION`) of local copies of assets.

    For example, `VERSION` might be `{SHINYLIVE_ASSETS_VERSION_FALLBACK}`.
    """,
    no_args_is_help=True,
)
@click.argument(
    "version",
    type=str,
    required=True,
)
@click.option(
    "--dir",
    type=str,
    default=None,
    help="Directory where shinylive assets are stored (if not using the default).",
)
def remove(
    version: str,
    dir: Optional[str | Path],
) -> None:
    if version is None:
        raise click.UsageError("Must specify --version")
    dir = upgrade_dir(dir)
    _assets.remove_shinylive_assets(shinylive_dir=dir, version=version)


@assets.command(
    short_help="Install shinylive assets from a local shinylive build directory.",
    help="""Install shinylive assets from a local shinylive build directory (`BUILD`).

    For example, `BUILD` might be the `./build` directory of a local shinylive repository.
    """,
    no_args_is_help=True,
)
@click.option(
    "--version",
    type=str,
    default=None,
    help="Version to name the copied assets after. Defaults to the version in the `package.json` of the shinylive repository that holds BUILD.",
    callback=check_exact_assets_version,
)
@click.option(
    "--dir",
    type=str,
    default=None,
    help="Directory to store shinylive assets (if not using the default).",
)
@click.argument(
    "BUILD",
    type=str,
    required=True,
)
def install_from_local(
    build: str,
    version: Optional[str],
    dir: Optional[str | Path],
) -> None:
    dir = upgrade_dir(dir)
    version = _assets.local_build_target_version(build, version)
    print(f"Copying shinylive-{version} from {build} to {dir}")
    _assets.copy_shinylive_local(source_dir=build, destdir=dir, version=version)
    print_use_local_build_hint(version)


link_from_local_help = (
    "Create a symlink to shinylive assets from a local shinylive build directory."
)


@assets.command(
    short_help="Create a symlink to shinylive assets from a local shinylive build directory.",
    help="""Create a symlink to shinylive assets from a local shinylive build directory (`BUILD`).

    For example, `BUILD` might be the `./build` directory of a local shinylive repository.
    """,
    no_args_is_help=True,
)
@click.option(
    "--version",
    type=str,
    default=None,
    help="Version to name the linked assets after. Defaults to the version in the `package.json` of the shinylive repository that holds BUILD.",
    callback=check_exact_assets_version,
)
@click.option(
    "--dir",
    type=str,
    default=None,
    help="Directory to store shinylive assets (if not using the default).",
)
@click.argument(
    "build",
    type=str,
    required=True,
)
def link_from_local(
    build: str,
    version: Optional[str],
    dir: Optional[str | Path],
) -> None:
    if build is None:
        raise click.UsageError("Must specify BUILD")
    dir = upgrade_dir(dir)
    version = _assets.local_build_target_version(build, version)
    print(f"Creating symlink for shinylive-{version} from {build} to {dir}")
    _assets.link_shinylive_local(source_dir=build, destdir=dir, version=version)
    print_use_local_build_hint(version)


def print_use_local_build_hint(version: str) -> None:
    # A series moves to newer releases, which would stop using the local build
    print(
        f"To use this build, set SHINYLIVE_ASSETS_VERSION={version}. Otherwise a newer "
        "release in the default series is used once it is out."
    )


@assets.command(
    help="""Print the exact version of the Shinylive assets to use. This is the newest
    release in the default series (or in SHINYLIVE_ASSETS_VERSION, if set). GitHub is
    checked for new releases at most once a day.""",
)
def version() -> None:
    print(resolve_assets_version(assets_version_input(), download=False))


# #############################################################################
# ## Extension
# #############################################################################


@main.group(
    invoke_without_command=True,
    no_args_is_help=True,
    short_help="Integrate with the Quarto shinylive extension.",
    help=f"""Integrate with the Quarto shinylive extension.

    All values are returned as JSON to stdout.
    {version_txt}
""",
    cls=OrderedGroup,
)
def extension() -> None:
    check_env_assets_version()


@extension.command(
    name="info",
    short_help="Return python package version, web assets version, and script locations.",
    help="""Return python package version, web assets version, and script locations.

    \b
    Returns:
        version: The version of the shinylive Python package.
        assets_version: The version of the supported shinylive web assets.
        scripts:
            codeblock-to-json: The path to a codeblock-to-json.js file, to be executed by Deno.
""",
)
def extension_info() -> None:
    # Only `info` checks GitHub (and saves `versions.json`). It also downloads, so the
    # `codeblock-to-json` script it reports exists.
    version = resolve_assets_version(assets_version_input())
    print_as_json(
        {
            "version": SHINYLIVE_PACKAGE_VERSION,
            "assets_version": version,
            "scripts": {
                "codeblock-to-json": _assets.codeblock_to_json_file(version),
            },
        }
    )
    return


def use_quarto_assets_version() -> None:
    """Set the assets version for the commands after `extension info`.

    Quarto runs `extension info` first for each document, and only `info` checks
    GitHub. The later commands, each in its own process, only read the `versions.json`
    that `info` just saved. So one render uses one version, and the R package
    (which shares `versions.json`) chooses the same one.
    """
    set_assets_version(resolve_assets_version(assets_version_input(), check=False))


base_htmldeps_help = (
    "Return the HTML dependencies for language agnostic shinylive assets."
)


@extension.command(
    short_help=base_htmldeps_help,
    help=base_htmldeps_help,
)
@click.option(
    "--sw-dir",
    type=str,
    default=None,
    help="Directory where shinylive-sw.js is located, relative to the output directory.",
)
def base_htmldeps(
    sw_dir: Optional[str] = None,
) -> None:
    use_quarto_assets_version()
    print_as_json(
        _deps.shinylive_base_deps_htmldep(sw_dir=sw_dir, asset_type=("base",))
    )
    return


language_resources_help = "Return HTML dependency resources for python, specifically the pyodide and pyright support."


@extension.command(
    short_help=language_resources_help,
    help=language_resources_help,
)
def language_resources() -> None:
    use_quarto_assets_version()
    print_as_json(_deps.shinylive_python_resources())
    return


app_resources_help = "Return HTML dependency resources specific to a shiny app."


@extension.command(
    short_help=app_resources_help,
    help=app_resources_help,
)
@click.option(
    "--json-file",
    type=str,
    default=None,
    help="Path to a JSON file containing the app's contents. If not specified, the JSON will be read from stdin. The JSON should be an array of objects with the following keys: 'name', 'content', 'type'.",
    show_default=True,
)
def app_resources(
    json_file: Optional[str] = None,
) -> None:
    use_quarto_assets_version()
    json_content: str | None = None
    if json_file is None:
        json_content = sys.stdin.read()

    print_as_json(_deps.shinylive_app_resources(json_file, json_content))
    return


def defunct_help(cmd: str) -> str:
    return f"""The shinylive CLI command `{cmd}` is defunct.

You are using a newer version of the Python shinylive package ({SHINYLIVE_PACKAGE_VERSION}) with an older
version of the Quarto shinylive extension, and these versions are not compatible.

Please update your Quarto shinylive extension by running this command in the top level
of your Quarto project:

    quarto add quarto-ext/shinylive
"""


# #############################################################################
# ## shinylive.io url
# #############################################################################


@main.group(
    short_help="Create or decode a shinylive.io URL.",
    help="Create or decode a shinylive.io URL.",
    no_args_is_help=True,
    cls=OrderedGroup,
)
def url() -> None:
    pass


@url.command(
    short_help="Create a shinylive.io URL from local files.",
    help="""
Create a shinylive.io URL for a Shiny app from local files.

APP is the path to the primary Shiny app file.

FILES are additional supporting files or directories for the app. They are named by
their path relative to APP's folder (or by file name when APP is `-`). A directory
outside APP's folder (or any directory when APP is `-`) keeps its name, so `www` adds
`www/style.css`.

On macOS, you can copy the URL to the clipboard with:

    shinylive url encode app.py | pbcopy
""",
)
@click.option(
    "-m",
    "--mode",
    type=click.Choice(["editor", "app"]),
    required=True,
    default="editor",
    help="The shinylive mode: include the editor or show only the app.",
)
@click.option(
    "-l",
    "--language",
    type=click.Choice(["python", "py", "R", "r"]),
    required=False,
    default=None,
    help="The primary language used to run the app, by default inferred from the app file.",
)
@click.option(
    "-v", "--view", is_flag=True, default=False, help="Open the link in a browser."
)
@click.option(
    "--json", is_flag=True, default=False, help="Print the bundle as JSON to stdout."
)
@click.option(
    "--no-header", is_flag=True, default=False, help="Hide the Shinylive header."
)
@click.argument("app", type=str, nargs=1, required=True, default="-")
@click.argument("files", type=str, nargs=-1, required=False)
def encode(
    app: str,
    files: Optional[tuple[str, ...]] = None,
    mode: Literal["editor", "app"] = "editor",
    language: Optional[str] = None,
    json: bool = False,
    no_header: bool = False,
    view: bool = False,
) -> None:
    if app == "-":
        app_in = sys.stdin.read()
    else:
        app_in = app

    if language is not None:
        if language in ["py", "python"]:
            lang = "py"
        elif language in ["r", "R"]:
            lang = "r"
        else:
            raise click.UsageError(
                f"Invalid language '{language}', must be one of 'py', 'python', 'r', 'R'."
            )
    else:
        lang = detect_app_language(app_in)

    if app == "-":
        sl_app = ShinyliveApp.from_text(
            app_in, files=files, language=lang, mode=mode, header=not no_header
        )
    else:
        sl_app = ShinyliveApp.from_local(
            app_in, files=files, language=lang, mode=mode, header=not no_header
        )

    if json:
        print(sl_app.to_json(indent=None))
        if not view:
            return

    if not json:
        print(sl_app.to_url())

    if view:
        sl_app.view()


@url.command(
    short_help="Decode a shinylive.io URL.",
    help="""
Decode a shinylive.io URL.

URL is the shinylive editor or app URL. If not specified, the URL will be read from
stdin, allowing you to read the URL from a file or the clipboard.

When `--dir` is provided, the decoded files will be written to the specified directory.
Otherwise, the contents of the shinylive app will be printed to stdout.

On macOS, you can read the URL from the clipboard with:

    pbpaste | shinylive url decode
""",
)
@click.option(
    "--dir",
    type=str,
    default=None,
    help="Output directory into which the app's files will be written. The directory is created if it does not exist. ",
)
@click.option(
    "--json",
    is_flag=True,
    default=False,
    help="Prints the decoded shinylive bundle as JSON to stdout, ignoring --dir.",
)
@click.argument("url", type=str, nargs=1, default="-")
def decode(url: str, dir: Optional[str] = None, json: bool = False) -> None:
    if url == "-":
        url_in = sys.stdin.read()
    else:
        url_in = url
    sl_app = url_decode(url_in)

    if json:
        print(sl_app.to_json(indent=None))
        return

    if dir is not None:
        sl_app.write_files(dir)
    else:
        print(sl_app.to_chunk_contents())


# #############################################################################
# ## Deprecated commands
# #############################################################################


def defunct_error_txt(cmd: str) -> str:
    return f"Error: {defunct_help(cmd)}"


def raise_defunct(cmd: str) -> None:
    # By raising a `SystemExit()`, we avoid printing the traceback.
    raise SystemExit(defunct_error_txt(cmd))


@main.command(help=defunct_help("base-deps"), hidden=True)
def base_deps() -> None:
    raise_defunct("base-deps")


@main.command(help=defunct_help("package-deps"), hidden=True)
def package_deps() -> None:
    raise_defunct("package-deps")


@main.command(help=defunct_help("codeblock-to-json"), hidden=True)
def codeblock_to_json() -> None:
    raise_defunct("codeblock-to-json")
