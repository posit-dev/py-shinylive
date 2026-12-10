# Change Log for Shinylive

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).


## [UNRELEASED]

* An empty `SHINYLIVE_ASSETS_VERSION` environment variable now warns once, then uses the default assets series. An unset variable stays quiet. (#100)

* Shinylive warnings from the `shinylive` command line now print only `ShinyliveWarning:` and the message, not a file path inside the click package and a line of its code. Other warnings print as before. Shinylive warnings now use the new `ShinyliveWarning` class, a subclass of `UserWarning`. (#102)

* shinylive now needs click 8.2 or later.


## [0.9.0] - 2026-12-09

* The default Shinylive web assets series is now [`0.11.*`](https://github.com/posit-dev/shinylive/releases/tag/v0.11.0). It moves Shiny for Python v1.9.0 to Pyodide 314.0.7 (Python 3.14).

* The `dev` and `test` extras are removed. Contributors install the development tools with `uv sync`, which reads the new `dev` dependency group.

* Shinylive web assets are no longer pinned to one version per package release, so new assets releases no longer need a new version of shinylive. By default, the newest release in the `0.11.*` series is used. GitHub is checked for the full list of releases at most once a day (once an hour after a failed check), so a new patch to an older series is found too, and the result is saved in `versions.json` in the assets cache folder. This file is shared with the R shinylive package, so Quarto documents with both `shinylive-python` and `shinylive-r` blocks use one version. Offline, the newest downloaded matching version is used. A new series, like `0.12.*`, is only used by default after a shinylive update. (#69)

* `shinylive export` gains `--assets-version`. It, `shinylive assets download --version`, and the `SHINYLIVE_ASSETS_VERSION` environment variable accept an exact version (`0.11.0`), a series (`0.10.*`), or `latest` (also `*`). `latest` uses the same daily check as a series. After a failed check, a series or `latest` warns. A series or `latest` with no known match is an error, except that the default series falls back to `0.11.0`. To avoid the GitHub check, use an exact version, such as `0.11.0`. Pin an exact version for builds that must repeat exactly, such as in CI.

* In the Quarto extension, only `shinylive extension info` checks GitHub, and it downloads the chosen version. The later `extension` commands only read `versions.json`, so one render uses one version.

* `shinylive assets install-from-local` and `link-from-local` now name the assets after the version in the `package.json` of the shinylive repository that holds the build, instead of the assets version in use. Set `SHINYLIVE_ASSETS_VERSION` to that version to use the build. Their `--version` must be an exact version.

* `shinylive._version.SHINYLIVE_ASSETS_VERSION` now gives a `FutureWarning`. It is no longer the assets version in use; it is the fallback version. Run `shinylive assets version` to get the version in use.

* `shinylive assets cleanup` gains `--keep`. By default it keeps the newest downloaded version of the default series and of `SHINYLIVE_ASSETS_VERSION`. It also removes temp files left by interrupted downloads. `shinylive assets info` shows the version in use, the default series, and the last check. Downloads now extract to a temp folder and then move into place.

* `shinylive export` now gives an error when `DESTDIR` is `APPDIR` or holds it (like `shinylive export myapp .`), instead of writing an app with no files. An export folder inside the app is now left out of the app for any mix of relative and absolute paths. The files in `app.json` are in the same order on every run.

* `shinylive export --subdir` no longer accepts `..`, which wrote outside `DESTDIR`. Nested `--subdir` and `DESTDIR` folders are now created. On Windows, a nested `--subdir` now gets the right path to the shared assets.

* `shinylive export` now prints all its messages to stderr (also with `--verbose`), and writes the template pages and `app.json` as UTF-8. A `--template-params` JSON string longer than a file name can be no longer fails on Python 3.10 to 3.13.

* `shinylive assets install-from-local` no longer removes the installed version when `BUILD` does not exist. Download progress no longer shows negative numbers when the server does not send the file size.

* An app's Pyodide packages are found more carefully: relative imports (`from .utils import x`) are no longer read as packages, and option lines (`-r`, `--index-url`), local paths (`./my_pkg`), VCS URLs, and inline comments in `requirements.txt` are skipped. Copied packages and Quarto resources are in the same order on every run.

* `ShinyliveApp` and `shinylive url` fixes: folders can be passed as files (`shinylive url encode app.py www`) and keep their folder name, `add_file(overwrite=True)` replaces the file, `remove_file()` and `-` remove it, files can mix relative and absolute paths, names always use `/`, `write_files()` (`shinylive url decode --dir`) creates subfolders, writes UTF-8, and refuses names outside the folder, and URLs on other hosts are decoded with the right language and mode.

* `shinylive export` and Quarto documents now work with Shinylive assets built on Pyodide 314, instead of failing with `ValueError: list.remove(x): x not in list`.

## [0.8.13] - 2026-10-29

* Updated to Shinylive web assets 0.10.16, which bundles Shiny for Python 1.9.0.

## [0.8.12] - 2026-09-12

* Updated to Shinylive web assets 0.10.15, which bundles Shiny for Python 1.8.0.

## [0.8.11] - 2026-07-29

* Updated to Shinylive web assets 0.10.14, which bundles Shiny for Python 1.7.0.

## [0.8.10] - 2026-07-28

* Updated to Shinylive web assets 0.10.13, which bundles Shiny for Python 1.6.4.

## [0.8.9] - 2026-06-01

* Updated to Shinylive web assets 0.10.12.

## [0.8.8] - 2026-05-21

* Updated to Shinylive web assets 0.10.10.

## [0.8.7] - 2026-05-01

* Updated to Shinylive web assets 0.10.9.

## [0.8.6] - 2026-03-20

* Updated to Shinylive web assets 0.10.8.

## [0.8.4] - 2025-12-08

* Updated to Shinylive web assets 0.10.7.

## [0.8.4] - 2025-09-12

* Updated to Shinylive web assets 0.10.6.

## [0.8.3] - 2025-04-08

* Updated to Shinylive web assets 0.10.4.

## [0.8.2] - 2025-03-19

* Updated to Shinylive web assets 0.10.3.

## [0.8.1] - 2025-03-14

* Updated to Shinylive web assets 0.10.2.

## [0.8.0] - 2025-03-03

* Updated to Shinylive web assets 0.10.1.
* Convert filename paths to POSIX format paths. (#46)

## [0.7.3] - 2024-12-18

* Updated to Shinylive web assets 0.9.3.

## [0.7.2] - 2024-12-16

* Updated to Shinylive web assets 0.9.2.

## [0.7.1] - 2024-11-12

* Updated to Shinylive web assets 0.9.1.

## [0.7.0] - 2024-10-29

* Updated to Shinylive web assets 0.9.0.

* Download status is now displayed while downloading Shinylive assets.

## [0.6.0] - 2024-09-03

* Updated to Shinylive web assets 0.6.0.

* Fixed a problem with dependency detection when the package name differed from the key in package-lock.json (#36).

## [0.5.0] - 2024-07-18

* Updated to Shinylive web assets 0.5.0.

* `shinylive.export()` gains `template_params` and `template_dir` arguments that are reflected in the CLI as `--template-params` and `--template-dir` arguments to `shinylive export`.

  These options control the template HTML files used in the export, allowing users to partially or completely customize the exported HTML. The export template is provided by the shinylive assets and may change from release-to-release. Use `shinylive assets info` to locate installed shinylive assets; the template files for a given release are in the `export_template` directory of the release. (#32)
    * `template_params` takes a list of parameters to be interpolated into the template. In the CLI `--template-params` takes a string of JSON or a path to a JSON file. The default template includes `title` (the title for the page with the exported app), `include_in_head` (HTML added to the `<head>` of the page), and `include_before_body` (HTML added just after `<body>`) and `include_after_body` (HTML added just after `</body>`).
    * `template_dir` is the directory containing the template files. The default is the `export_template` directory of the shinylive assets being used for the export. Use `shinylive assets info` to locate installed shinylive assets where you can find the default template files.


## [0.4.1] - 2024-05-28

* Updated to Shinylive web assets 0.4.1.

## [0.4.0] - 2024-05-23

* Updated to Shinylive web assets 0.4.0.

* Closed #28: On Windows, extended characters were not handled correctly. Files are now always loaded with UTF-8 encoding. (#29)

## [0.3.0] - 2024-04-16

* Updated to Shinylive web assets 0.3.0.

## [0.2.4] - 2024-03-08

* Updated to Shinylive web assets 0.2.8.

## [0.2.3] - 2024-03-04

* Updated to Shinylive web assets 0.2.7.

## [0.2.2] - 2024-02-05

* Updated to Shinylive web assets 0.2.6.

## [0.2.1] - 2024-01-25

* Added support for packages which are listed in `requirements.txt` and are part of the Pyodide distribution, but are not `import`ed in the code, and are soft dependencies of `import`ed packages (they are optionally loaded, as opposed to hard dependencies which are always loaded). (#25)

## [0.2.0] - 2024-01-25

* Added `shinylive url encode` and `shinylive url decode` commands to encode local apps into a [shinylive.io](https://shinylive.io) URL or decode a [shinylive.io](https://shinylive.io) URL into local files. These commands are accompanied by `url_encode()` and `url_decode()` functions for programmatic use. They are supported by the new `ShinyliveIoApp` class which provides methods to get the app URL, save the app locally, or create a [Shinylive quarto chunk](https://quarto-ext.github.io/shinylive/) from the app's files. (#20, #23)

* Updated to Shinylive web assets 0.2.5.

## [0.1.3] - 2023-12-19

* Fixed `shinylive assets install-from-local`.

* Updated to Shinylive web assets 0.2.4.

## [0.1.2] - 2023-11-30

### Library updates

* Updated to Shinylive web assets 0.2.3.

## [0.1.1] - 2023-10-31

* Adjusted cli api to have all quarto extension commands under `extension`. (#16)

### Library updates

* Updated to Shinylive web assets 0.2.2.

## [0.0.18] - 2023-09-13

### Library updates

* Updated to Shinylive web assets 0.2.0.

## [0.0.17] - 2023-08-23

### Library updates

* Updated to Shinylive web assets 0.1.6.

## [0.0.16] - 2023-08-08

### Library updates

* Updated to Shinylive web assets 0.1.5.


## [0.0.15] - 2023-06-27

### Library updates

* Updated to Shinylive web assets 0.1.4.

### Bug fixes

* Fixed a bug where, if a module name did not match the name of the package (e.g., "cv2" and "opencv-python"), then `shinylive export` would fail to copy the package. (#7)


## [0.0.14] - 2023-06-27

### Library updates

* Updated to Shinylive web assets 0.1.3.


## [0.0.13] - 2023-04-19

### Library updates

* Updated to Shinylive web assets 0.1.2.


## [0.0.12] - 2023-04-19

### Library updates

* Updated to Shinylive web assets 0.1.1.


## [0.0.11] - 2023-04-18

### Library updates

* Updated to Shinylive web assets 0.1.0.


## [0.0.10] - 2023-04-13

### Library updates

* Updated to Shinylive web assets 0.0.13.


## [0.0.9] - 2023-03-02

### Library updates

* Updated to Shinylive web assets 0.0.12.


## [0.0.8] - 2022-10-26

### New features

* Updated to Shinylive web assets 0.0.11.

### Bug fixes

* Added fix to avoid tarfile path traversal (CVE-2007-4559). (#3)


## [0.0.7] - 2022-09-26

### Library updates

* Updated to Shinylive web assets 0.0.10.


## [0.0.6] - 2022-09-21

### New features

* Updated to Shinylive web assets 0.0.9.

### Bug fixes

* Fixed bug in removal of symlinked asset directories.


## [0.0.5] - 2022-09-20

### New features

* Added `shinylive assets version` command, which prints out the version of the Shinylive web assets.

### Bug fixes

* Fixed #1: `verbose_print()` raised an error due to an extra argument.


## [0.0.4] - 2022-09-19

### New features

* Added `shinylive assets link-from-local` command.

* Print messages to stderr instead of stdout.


## [0.0.3] - 2022-09-16

### New features

* Updated command-line tool to work better with Quarto extension.


## [0.0.2] - 2022-09-02

### New features

* Changed `shinylive deploy` to `shinylive export`.

* Update to use Shinylive web assets version 0.0.7.
