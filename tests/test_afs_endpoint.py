"""The AS registry, ELN-specific settings and legacy AFS ingress convention."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from src import afs_endpoint as afs


@pytest.fixture
def deployment(monkeypatch, tmp_path):
    config = tmp_path / "openbis_config.json"
    config.write_text('{"AFS": {}}')
    monkeypatch.setenv("AIIDALAB_OPENBIS_CONFIG", str(config))
    session = SimpleNamespace(
        url="https://eln.example/tenant/openbis/",
        token="test-only",
        verify_certificates=False,
        as_v3="/openbis/openbis/rmi-application-server-v3.json",
    )

    def configure(mapping):
        config.write_text(json.dumps({"AFS": {"endpoints": mapping}}))

    return session, configure


def replies(monkeypatch, *results):
    post = Mock(
        side_effect=[
            SimpleNamespace(status_code=200, json=lambda value=value: value)
            for value in results
        ]
    )
    monkeypatch.setattr(afs.requests, "post", post)
    return post


def stores(*urls):
    return {
        "result": {"objects": [{"code": "PRIMARY", "downloadUrl": url} for url in urls]}
    }


@pytest.mark.parametrize(
    "base,expected",
    [
        ("https://eln.example", "https://eln.example/afs-server/api"),
        ("https://eln.example/", "https://eln.example/afs-server/api"),
        ("https://eln.example/openbis/", "https://eln.example/afs-server/api"),
        (
            "https://eln.example:8443/tenant",
            "https://eln.example:8443/tenant/afs-server/api",
        ),
        (
            "https://eln.example:8443/tenant/openbis",
            "https://eln.example:8443/tenant/afs-server/api",
        ),
    ],
)
def test_unadvertised_same_origin_convention(monkeypatch, deployment, base, expected):
    session, _ = deployment
    session.url = base
    post = replies(monkeypatch, stores(), {"result": {}})
    assert afs.create_afs_client(session)._afs_url == expected
    assert post.call_args_list[0].kwargs["json"]["params"][1]["criteria"][0][
        "dataStoreKinds"
    ] == ["AFS"]
    assert post.call_args_list[1].kwargs["json"]["params"] == []
    assert all(c.kwargs["allow_redirects"] is False for c in post.call_args_list)


@pytest.mark.parametrize(
    "target",
    ["https://eln.example/tenant/my-files", "https://eln.example/tenant/my-files/api/"],
)
def test_advertised_client_url_wins(monkeypatch, deployment, target):
    session, _ = deployment
    post = replies(monkeypatch, stores(target))
    assert (
        afs.create_afs_client(session)._afs_url
        == "https://eln.example/tenant/my-files/api"
    )
    assert post.call_count == 1


def test_public_information_fallback(monkeypatch, deployment):
    session, _ = deployment
    replies(
        monkeypatch,
        {"error": {"code": -32601}},
        {"result": {"afs-server.url": "https://eln.example/afs-v2"}},
    )
    assert afs.create_afs_client(session)._afs_url == "https://eln.example/afs-v2/api"


@pytest.mark.parametrize(
    "target",
    [
        "https://another.example/files",
        "https://eln.example:8443/files",
        "http://eln.example/files",
        "//another.example/files",
        "https://user:pass@eln.example/files",
        "https://eln.example/files?secret=x",
        "https://eln.example/files#frag",
    ],
)
def test_untrusted_or_malformed_advertisement_never_receives_token(
    monkeypatch, deployment, target
):
    session, _ = deployment
    post = replies(monkeypatch, stores(target))
    with pytest.raises(ValueError):
        afs.create_afs_client(session)
    assert post.call_count == 1
    assert (
        post.call_args.args[0]
        == "https://eln.example/openbis/openbis/rmi-application-server-v3.json"
    )


def test_configured_endpoint_is_bound_to_profile_and_redirects_are_rejected(
    monkeypatch, deployment
):
    session, configure = deployment
    configure({session.url.rstrip("/"): "https://storage.example:8443/files/api"})
    post = replies(monkeypatch)
    client = afs.create_afs_client(session)
    assert (
        client._afs_url == "https://storage.example:8443/files/api"
        and client._verify is True
    )
    response = Mock(status_code=307)
    with pytest.raises(ValueError, match="redirected"):
        client.session.hooks["response"][0](response)
    response.close.assert_called_once()
    post.assert_not_called()
    session.url = "https://eln.example/another/openbis"
    replies(monkeypatch, stores("https://storage.example:8443/files/api"))
    with pytest.raises(ValueError, match="another origin"):
        afs.create_afs_client(session)


def test_distinct_registrations_require_explicit_choice(monkeypatch, deployment):
    session, _ = deployment
    replies(monkeypatch, stores("https://eln.example/a", "https://eln.example/b"))
    with pytest.raises(ValueError, match="Multiple AFS"):
        afs.create_afs_client(session)


def test_authentication_failure_is_not_a_missing_registration(monkeypatch, deployment):
    session, _ = deployment
    post = replies(
        monkeypatch, {"error": {"code": -32000, "message": "Invalid session"}}
    )
    with pytest.raises(ValueError, match="could not complete"):
        afs.create_afs_client(session)
    assert post.call_count == 1
