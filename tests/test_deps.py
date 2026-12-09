"""Tests for Shinylive dependency detection."""

import os
from collections.abc import Sequence
from pathlib import Path

import pytest

from shinylive._assets import ensure_shinylive_assets


def test_requirements_txt():
    from shinylive._deps import _find_packages_in_requirements

    requirements_txt = """
    typing_extensions
    jsonschema-specifications (<1.0)
    # comment
    """

    # This should convert '_' to '-', and remove the version constraints.
    assert _find_packages_in_requirements(requirements_txt) == [
        "typing-extensions",
        "jsonschema-specifications",
    ]

    # Should preserve case here (in other steps it will be lowercased).
    assert _find_packages_in_requirements("Jinja2") == ["Jinja2"]
    assert _find_packages_in_requirements("jinja2") == ["jinja2"]


# ======================================================================================
# Don't run remaining tests in CI, unless we're triggered by a release event. This is
# because they require the assets to be installed. In the future, it would make sense to
# run this test when we're on an rc branch.
# ======================================================================================
skip_if_not_release = (
    os.environ.get("CI") == "true" and os.environ.get("GITHUB_EVENT_NAME") != "release"
)


@pytest.mark.skipif(
    skip_if_not_release,
    reason="Don't run this test in CI, unless we're on a release branch.",
)
def test_module_to_package_key():
    ensure_shinylive_assets()

    from shinylive._deps import module_to_package_key

    assert module_to_package_key("cv2") == "opencv-python"
    assert module_to_package_key("black") == "black"
    assert module_to_package_key("jinja2") == "jinja2"

    # Should be case sensitive for module names.
    assert module_to_package_key("Jinja2") is None

    assert module_to_package_key("foobar") is None


@pytest.mark.skipif(
    skip_if_not_release,
    reason="Don't run this test in CI, unless we're on a release branch.",
)
def test_dep_name_to_dep_key():
    ensure_shinylive_assets()

    from shinylive._deps import dep_name_to_dep_key

    assert dep_name_to_dep_key("black") == "black"
    assert dep_name_to_dep_key("typing-extensions") == "typing-extensions"
    assert (
        dep_name_to_dep_key("jsonschema_specifications-tests")
        == "jsonschema-specifications-tests"
    )

    # Should not convert `_` to `-`
    assert dep_name_to_dep_key("typing_extensions") is None

    # Should be case insensitive to input.
    assert dep_name_to_dep_key("Jinja2") == "jinja2"
    assert dep_name_to_dep_key("JiNJa2") == "jinja2"

    assert dep_name_to_dep_key("cv2") is None

    # Special case for a base pyodide package. It is not in pyodide_lock.json but should
    # be included in the list of dependencies.
    assert dep_name_to_dep_key("distutils") == "distutils"


@pytest.mark.skipif(
    skip_if_not_release,
    reason="Don't run this test in CI, unless we're on a release branch.",
)
def test_find_recursive_deps():
    ensure_shinylive_assets()

    from shinylive._deps import _find_recursive_deps

    # It is possible that these dependencies will change in future versions of Pyodide,
    # but the reason we're testing jsonschema specifically is because it includes
    # jsonschema_specifications, which is the package name (and not the key).
    assert sorted(_find_recursive_deps(["jsonschema"])) == [
        "attrs",
        "jsonschema",
        "jsonschema_specifications",
        "pyrsistent",
        "referencing",
        "rpds-py",
        "six",
        "typing-extensions",
    ]

    assert sorted(_find_recursive_deps(["opencv-python"])) == [
        "numpy",
        "opencv-python",
    ]


def test_relative_imports_are_not_packages():
    from shinylive._deps import _find_imports

    source = (
        "from .numpy import x\nfrom . import y\nfrom ..pandas import z\nimport json\n"
    )
    assert _find_imports(source) == ["json"]


def test_requirements_txt_skips_options_and_urls():
    from shinylive._deps import _find_packages_in_requirements

    requirements_txt = """
    -r other.txt
    --index-url https://example.com/simple
    -e ./local
    git+https://github.com/a/b
    https://example.com/x.whl
    shiny[theme]>=1.0  # inline comment
    pkg @ https://example.com/pkg.whl
    .
    ./local_pkg
    ../other/pkg.whl
    /wheels/x.whl
    ~/wheels/y.whl
    C:\\wheels\\z.whl
    """
    assert _find_packages_in_requirements(requirements_txt) == ["shiny", "pkg"]


def test_package_lists_are_sorted(fake_assets: Path):
    from shinylive._deps import _find_recursive_deps, shinylive_common_files

    files = shinylive_common_files(asset_type=("base", "python"))
    assert files == sorted(files)
    assert _find_recursive_deps(["micropip", "numpy"]) == [
        "micropip",
        "numpy",
        "packaging",
    ]


def test_common_files_list_pyodide_314_base_files(fake_assets: Path):
    # Pyodide 314 ships pyodide.asm.mjs and no subfolders.
    from shinylive._deps import shinylive_common_files

    files = shinylive_common_files(asset_type=("python",))
    assert [f for f in files if f.startswith("shinylive/pyodide/")] == [
        "shinylive/pyodide/pyodide-lock.json",
        "shinylive/pyodide/pyodide.asm.mjs",
        "shinylive/pyodide/pyodide.asm.wasm",
        "shinylive/pyodide/python_stdlib.zip",
    ]


def test_common_files_list_pyodide_0_27_base_files(fake_assets: Path):
    # Pyodide 0.27 ships pyodide.asm.js and a fonts/ folder.
    from shinylive._deps import shinylive_common_files

    pyodide = fake_assets / "shinylive" / "pyodide"
    (pyodide / "pyodide.asm.mjs").rename(pyodide / "pyodide.asm.js")
    (pyodide / "fonts").mkdir()
    (pyodide / "fonts" / "font.woff").write_text("x")

    files = shinylive_common_files(asset_type=("python",))
    assert [f for f in files if f.startswith("shinylive/pyodide/")] == [
        "shinylive/pyodide/pyodide-lock.json",
        "shinylive/pyodide/pyodide.asm.js",
        "shinylive/pyodide/pyodide.asm.wasm",
        "shinylive/pyodide/python_stdlib.zip",
    ]


def test_base_htmldep_lists_each_file_once(monkeypatch: pytest.MonkeyPatch):
    # Each base file belongs to exactly one of scripts, stylesheets, or resources,
    # the same as in r-shinylive.
    from shinylive import _deps

    files = [
        "shinylive/load-shinylive-sw.js",
        "shinylive/run-python-blocks.js",
        "shinylive/shinylive.css",
        "shinylive/shinylive.js",
    ]

    def common_files(**kwargs: object) -> list[str]:
        return files

    monkeypatch.setattr(_deps, "shinylive_common_files", common_files)
    monkeypatch.setattr(_deps, "shinylive_assets_dir", lambda: "/assets")

    dep = _deps._shinylive_common_dep_htmldep()

    def names(items: Sequence[str | _deps.HtmlDepItem]) -> list[str]:
        return [x if isinstance(x, str) else x["name"] for x in items]

    assert names(dep["scripts"]) == [
        "shinylive/load-shinylive-sw.js",
        "shinylive/run-python-blocks.js",
    ]
    assert names(dep["stylesheets"]) == ["shinylive/shinylive.css"]
    assert names(dep["resources"]) == ["shinylive/shinylive.js"]
