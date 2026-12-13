from analyze import declared, gh_slug


def test_gh_slug_forms():
    assert gh_slug("git+https://github.com/Babel/babel.git") == "babel/babel"
    assert gh_slug("github:sindresorhus/chalk") == "sindresorhus/chalk"
    assert gh_slug("sindresorhus/chalk") == "sindresorhus/chalk"
    assert gh_slug("git@github.com:psf/requests.git") == "psf/requests"
    assert gh_slug("https://github.com/pallets/flask/tree/main/src") == "pallets/flask"
    assert gh_slug("https://gitlab.com/a/b") is None
    assert gh_slug(None) is None


def test_declared_npm_directory_and_pypi_preference():
    assert declared("NPM", {"repository": {"url": "https://github.com/babel/babel", "directory": "packages/x"}}) == (
        "babel/babel",
        "packages/x",
    )
    body = {"info": {"project_urls": {"Homepage": "https://example.org", "Source": "https://github.com/a/b"}}}
    assert declared("PYPI", body) == ("a/b", None)


def test_manifest_name_forms():
    from verify import manifest_name, same

    assert manifest_name("NPM", "package.json", '{"name": "@babel/core"}') == "@babel/core"
    assert manifest_name("PYPI", "pyproject.toml", '[project]\nname = "Flask"\n') == "Flask"
    assert manifest_name("PYPI", "pyproject.toml", '[tool.poetry]\nname = "x-y"\n') == "x-y"
    assert manifest_name("PYPI", "setup.cfg", "[metadata]\nname = python-dateutil\n") == "python-dateutil"
    assert manifest_name("PYPI", "setup.py", 'setup(\n    name="six",\n)') == "six"
    assert manifest_name("NPM", "package.json", "not json") is None
    assert same("PYPI", "Typing_Extensions", "typing-extensions")
    assert not same("NPM", "Chalk", "chalk")


def test_cargo_forms():
    from verify import manifest_name

    assert manifest_name("CARGO", "crates/libs/sys/Cargo.toml", '[package]\nname = "windows-sys"\n') == "windows-sys"
    assert manifest_name("CARGO", "Cargo.toml", "[workspace]\nmembers = []\n") is None
    body = {"repository": "https://github.com/microsoft/windows-rs", "vcs": {"path_in_vcs": "crates/libs/sys"}}
    assert declared("CARGO", body) == ("microsoft/windows-rs", "crates/libs/sys")
    assert declared("CARGO", {"repository": None, "vcs": None}) == (None, None)
