"""Resolve the public AFS endpoint for one authenticated openBIS instance."""

import json
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests
from pybis import AfsClient
from pybis.utils import assign_jackson_ids

_CONFIG = Path(__file__).resolve().parents[1] / "config" / "openbis_config.json"


def _https_url(value):
    if not isinstance(value, str) or "\\" in value or any(c.isspace() for c in value):
        raise ValueError("Expected an absolute HTTPS service URL.")
    url = urlsplit(value)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username is not None
        or url.password is not None
        or url.query
        or url.fragment
    ):
        raise ValueError(
            "Expected an HTTPS service URL without credentials, query or fragment."
        )
    return url


def _origin(url):
    return url.hostname, url.port or 443


def _discovery_rpc(session, url, method, params):
    for param in params:
        assign_jackson_ids(param)
    response = requests.post(
        url,
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
        allow_redirects=False,
        timeout=(5, 15),
        verify=session.verify_certificates,
    )
    if response.status_code != 200:
        raise ValueError(f"AFS discovery failed (HTTP {response.status_code}).")
    payload = response.json()
    if "error" in payload:
        error = payload["error"]
        # Older AS versions may lack the public-info method or the AFS-kind filter.
        if error.get("code") == -32601 or (
            method == "searchDataStores"
            and "DataStoreKindSearchCriteria" in str(error.get("message", ""))
        ):
            return None
        raise ValueError(f"openBIS could not complete AFS discovery ({method}).")
    return payload["result"]


def _discover(session, profile):
    rpc = urljoin(profile.geturl(), session.as_v3)
    if _origin(_https_url(rpc)) != _origin(profile):
        raise ValueError("AFS discovery must use the selected openBIS server.")
    stores = _discovery_rpc(
        session,
        rpc,
        "searchDataStores",
        [
            session.token,
            {
                "@type": "as.dto.datastore.search.DataStoreSearchCriteria",
                "criteria": [
                    {
                        "@type": "as.dto.datastore.search.DataStoreKindSearchCriteria",
                        "dataStoreKinds": ["AFS"],
                    }
                ],
            },
            {"@type": "as.dto.datastore.fetchoptions.DataStoreFetchOptions"},
        ],
    )
    urls = {
        row["downloadUrl"]
        for row in (stores or {}).get("objects", [])
        if row.get("downloadUrl") and row.get("kind", "AFS") == "AFS"
    }
    if len(urls) > 1:
        raise ValueError(
            "Multiple AFS endpoints advertised. Configure one for this ELN profile."
        )
    if urls:
        return urls.pop()
    info = _discovery_rpc(session, rpc, "getServerPublicInformation", [])
    if info and info.get("afs-server.url"):
        return info["afs-server.url"]
    # Standard ingress shares the deployment prefix, but not the terminal AS context.
    prefix = profile.path.rstrip("/").removesuffix("/openbis")
    return profile._replace(path=prefix + "/afs-server").geturl()


def _reject_redirect(response, *args, **kwargs):
    if 300 <= response.status_code < 400:
        response.close()
        raise ValueError(
            "AFS redirected the request. Configure its final HTTPS endpoint."
        )


def create_afs_client(session, *, require_verified_tls=False):
    profile = _https_url(session.url.rstrip("/"))
    endpoints = json.loads(_CONFIG.read_text())["AFS"].get("endpoints", {})
    explicit = endpoints.get(profile.geturl())
    selected = _https_url(
        explicit if explicit is not None else _discover(session, profile)
    )
    same_origin = _origin(selected) == _origin(profile)
    if not same_origin and explicit is None:
        raise ValueError(
            "AFS is advertised on another origin. Configure its trusted HTTPS URL for this ELN profile."
        )
    client = AfsClient(
        selected.geturl().rstrip("/"),
        session.token,
        verify=(session.verify_certificates or require_verified_tls)
        if same_origin
        else True,
    )
    # pyBIS includes the session token in AFS requests. Always use the final endpoint.
    client.session.hooks["response"].append(_reject_redirect)
    return client
