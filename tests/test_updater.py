"""Tests for the auto-update version logic and release parsing (v0.0.2)."""
from ibwrecon.updater import is_newer, parse_release_json, parse_version


def test_parse_version():
    assert parse_version("v0.0.2") == (0, 0, 2)
    assert parse_version("0.0.2") == (0, 0, 2)
    assert parse_version("1.10.0") == (1, 10, 0)
    assert parse_version("") == (0,)


def test_is_newer():
    assert is_newer("0.0.2", "0.0.1")
    assert is_newer("v0.0.2", "0.0.1")
    assert is_newer("1.0", "0.9.9")
    assert not is_newer("0.0.1", "0.0.1")
    assert not is_newer("0.0.1", "0.0.2")
    # Numeric comparison (not lexical): 10 > 9.
    assert is_newer("0.0.10", "0.0.9")


def _release(tag="v0.0.3", **kw):
    data = {
        "tag_name": tag,
        "name": f"IBW Reconciliation {tag}",
        "body": "Bug fixes and a new import flow.",
        "html_url": "https://github.com/oofski/TuitionRec/releases/tag/" + tag,
        "draft": False,
        "prerelease": False,
        "assets": [
            {"name": "IBWReconApp-Setup-0.0.3.exe",
             "browser_download_url": "https://example.com/IBWReconApp-Setup-0.0.3.exe"},
            {"name": "IBWReconApp.exe",
             "browser_download_url": "https://example.com/IBWReconApp.exe"},
        ],
    }
    data.update(kw)
    return data


def test_parse_release_json_finds_installer():
    info = parse_release_json(_release(), "0.0.2")
    assert info is not None
    assert info.version == "0.0.3"
    assert info.installer_url.endswith("IBWReconApp-Setup-0.0.3.exe")
    assert "import flow" in info.notes


def test_parse_release_json_ignores_same_or_older():
    assert parse_release_json(_release(tag="v0.0.2"), "0.0.2") is None
    assert parse_release_json(_release(tag="v0.0.1"), "0.0.2") is None


def test_parse_release_json_ignores_drafts_and_prereleases():
    assert parse_release_json(_release(draft=True), "0.0.2") is None
    assert parse_release_json(_release(prerelease=True), "0.0.2") is None


def test_parse_release_json_without_installer_asset():
    info = parse_release_json(_release(assets=[]), "0.0.2")
    assert info is not None
    assert info.installer_url is None
