Shinylive Python package
========================

[![Build and test](https://github.com/posit-dev/py-shinylive/actions/workflows/build.yml/badge.svg)](https://github.com/posit-dev/py-shinylive/actions/)
[![PyPI Latest Release](https://img.shields.io/pypi/v/shinylive.svg)](https://pypi.org/project/shinylive/)

[Documentation site](https://shiny.posit.co/py/get-started/shinylive.html)

The goal of the shinylive Python package is to help you create Shinylive applications from your [Shiny for Python](https://shiny.posit.co/py) applications.
Shinylive runs Shiny entirely in the browser, without any need for a hosted server, using WebAssembly via [pyodide](https://pyodide.org/en/stable/).

## About Shinylive

The Shinylive project consists of four interdependent components that work together in several different contexts.

1. Shinylive ([posit-dev/shinylive](https://github.com/posit-dev/shinylive)) is a web assets library that runs Shiny applications in the browser. You can try it out online at [shinylive.io/r](https://shinylive.io/r) or [shinylive.io/py](https://shinylive.io/py).

2. The [shinylive Python package](https://shiny.posit.co/py/get-started/shinylive.html) ([posit-dev/py-shinylive](https://github.com/posit-dev/py-shinylive)) helps you export your Shiny applications from local files to a directory that can be hosted on a static web server.

   The Python package also downloads the Shinylive web assets mentioned above and manages them in a local cache. These assets are included in the exported Shinylive applications and are used to run your Shiny app in the browser.

3. The shinylive R package ([posit-dev/r-shinylive](https://github.com/posit-dev/r-shinylive)) serves the same role as the shinylive Python package but for Shiny for R apps.

4. The [shinylive Quarto extension](https://quarto-ext.github.io/shinylive/) ([quarto-ext/shinylive](https://github.com/quarto-ext/shinylive)) lets you write Shiny applications in [Quarto web documents and slides](https://quarto.org) and uses the Python or R package (or both) to translate `shinylive-python` or `shinylive-r` code blocks into Shinylive applications.

## Installation

```
pip install shinylive
```


## Usage

(Optional) Create a basic shiny application in a new directory `myapp/`:

```
shiny create myapp
```

Once you have a Shiny application in `myapp/` and would like to turn it into a Shinylive app in `site/`:

```
shinylive export myapp site
```

Then you can preview the application by running a web server and visiting it in a browser:

```
python3 -m http.server --directory site --bind localhost 8008
```

At this point, you can deploy the `site/` directory to any static web hosting service.

Keep the app and the export in separate folders. `site/` must not be the app folder or hold it. It may be inside the app folder (it is then left out of the app), but separate folders are clearer.


### Multiple applications

If you have multiple applications that you want to put on the same site, you can export them to subdirectories of the site, so that they can all share the same Shinylive assets. You can do this with the `--subdir` option:

```bash
shinylive export myapp1 site --subdir app1
shinylive export myapp2 site --subdir app2
```


### GitHub Pages

`posit-dev/py-shinylive` has a workflow to automatically deploy the Shiny app in your GitHub repository (the root directory by default) to its GitHub Pages. Add it to your repo with:

```bash
mkdir -p .github/workflows
curl -fsSL https://raw.githubusercontent.com/posit-dev/py-shinylive/actions/v1/examples/deploy-app.yaml \
  -o .github/workflows/deploy-app.yaml
```

Then, in your repository's Settings > Pages, set the "Source" to "GitHub Actions".

For more information, see the [examples folder](https://github.com/posit-dev/py-shinylive/tree/actions/v1/examples).


## Shinylive asset management

Each version of the Shinylive Python package uses a series of the Shinylive web assets, such as `0.10.*`. ([See the releases here](https://github.com/posit-dev/shinylive/releases).) By default, the newest release in the series is used, so new assets patch releases do not need a new version of this package. GitHub is checked for new releases at most once a day (once an hour after a failed check), and the result is saved in `versions.json` in the assets cache folder. The R shinylive package uses the same file, so both packages choose the same version. If the check fails, the newest known match (in the saved list or already downloaded) is used with a warning. If nothing matches, it is an error, except that the default series falls back to `0.10.16`. To avoid the check, use an exact version, such as `0.10.16`.

To choose a different version, use `shinylive export --assets-version` or set the `SHINYLIVE_ASSETS_VERSION` environment variable. Both accept an exact version (`0.10.16`), a series (`0.11.*`), or `latest` (also `*`, the newest release, with the same daily check). Pin an exact version for builds that must repeat exactly, such as in CI.

To see which version of this Python package you have, and which series of the web assets it uses, simply run `shinylive` at the command prompt:

```
$ shinylive
Usage: shinylive [OPTIONS] COMMAND [ARGS]...

  shinylive Python package version: 0.8.13
  shinylive web assets series:      0.10.*
...
```

`shinylive assets version` prints the exact version that will be used.

The web assets will be downloaded and cached the first time you run `shinylive export`. Or, you can run `shinylive assets download` to fetch them.

```
$ shinylive assets download
Downloading https://github.com/posit-dev/shinylive/releases/download/v0.10.16/shinylive-0.10.16.tar.gz...
Unzipping to /Users/username/Library/Caches/shinylive/
```

To see what versions you have installed, run `shinylive assets info`:

```
$ shinylive assets info
    shinylive web assets version: 0.10.16
    Default assets series: 0.10.*
    Last checked for new assets: 2026-11-25T15:54:25Z

    Local cached shinylive asset dir:
    /Users/username/Library/Caches/shinylive

    Installed versions:
    /Users/username/Library/Caches/shinylive/shinylive-0.10.16
    /Users/username/Library/Caches/shinylive/shinylive-0.10.15
    /Users/username/Library/Caches/shinylive/shinylive-0.9.1
```

You can remove old versions with `shinylive assets cleanup`. By default, this keeps the newest downloaded version of the default series (and of `SHINYLIVE_ASSETS_VERSION`, if set). Use `--keep` to choose what to keep. It also removes temp files left by interrupted downloads.

```
$ shinylive assets cleanup
Keeping version 0.10.16
Removing /Users/username/Library/Caches/shinylive/shinylive-0.10.15
Removing /Users/username/Library/Caches/shinylive/shinylive-0.9.1
```

If you want to force it to remove a specific version, use the `shinylive assets remove xxx`:

```
$ shinylive assets remove 0.10.15
Removing /Users/username/Library/Caches/shinylive/shinylive-0.10.15
```
