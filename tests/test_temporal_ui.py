from __future__ import annotations

import pytest

from common import temporal_ui

CLOUD_NS = "tmprl-dem-cld-fk-agent-gateway.sdvdw"
CLOUD_SECURITY_BARE = "tmprl-dem-cld-fk-agent-gateway-security"


@pytest.mark.parametrize(
    "env, expected",
    [
        # Nothing set: a laptop against the local dev server.
        ({}, "http://localhost:8233/namespaces/waypoint"),
        # Nothing UI-specific, but talking to Cloud: Cloud's UI.
        (
            {"TEMPORAL_API_KEY": "k", "TEMPORAL_NAMESPACE": CLOUD_NS},
            f"https://cloud.temporal.io/namespaces/{CLOUD_NS}",
        ),
        ({"TEMPORAL_TLS": "true"}, "https://cloud.temporal.io/namespaces/waypoint"),
        # v2 platform on Cloud: base plus namespace.
        (
            {"TEMPORAL_UI_URL": "https://cloud.temporal.io", "TEMPORAL_UI_NAMESPACE": CLOUD_NS},
            f"https://cloud.temporal.io/namespaces/{CLOUD_NS}",
        ),
        # v2 crashable workspace: the dev server UI under /_temporal.
        (
            {
                "TEMPORAL_UI_URL": "https://agent-gateway-1a2b.test.tmprl-demo.cloud/_temporal/",
                "TEMPORAL_UI_NAMESPACE": "tmprl-dem-cld-fk-agent-gateway",
            },
            "https://agent-gateway-1a2b.test.tmprl-demo.cloud/_temporal"
            "/namespaces/tmprl-dem-cld-fk-agent-gateway",
        ),
        # v1: TEMPORAL_UI_URL is already the namespace page.
        (
            {"TEMPORAL_UI_URL": f"https://cloud.temporal.io/namespaces/{CLOUD_NS}/"},
            f"https://cloud.temporal.io/namespaces/{CLOUD_NS}",
        ),
        # A project still setting the full page while the platform injects the
        # namespace: the page wins, rather than doubling /namespaces/.
        (
            {
                "TEMPORAL_UI_URL": f"https://cloud.temporal.io/namespaces/{CLOUD_NS}",
                "TEMPORAL_UI_NAMESPACE": CLOUD_NS,
            },
            f"https://cloud.temporal.io/namespaces/{CLOUD_NS}",
        ),
        # Namespace without a base: the fallback base.
        ({"TEMPORAL_UI_NAMESPACE": "ns"}, "http://localhost:8233/namespaces/ns"),
        # The namespace is one escaped path segment.
        (
            {"TEMPORAL_UI_URL": "https://ui", "TEMPORAL_UI_NAMESPACE": "a/b c"},
            "https://ui/namespaces/a%2Fb%20c",
        ),
    ],
)
def test_namespace_url(env: dict[str, str], expected: str) -> None:
    assert temporal_ui.namespace_url(env) == expected


@pytest.mark.parametrize(
    "env, expected",
    [
        # Laptop: the second namespace on the same dev server.
        ({}, "http://localhost:8233/namespaces/security"),
        # docker-compose's v1-style explicit URLs.
        (
            {
                "TEMPORAL_UI_URL": "http://localhost:8233/namespaces/waypoint",
                "TEMPORAL_UI_SECURITY_URL": "http://localhost:8233/namespaces/security",
            },
            "http://localhost:8233/namespaces/security",
        ),
        # The explicit URL wins over everything.
        (
            {
                "TEMPORAL_UI_URL": "https://cloud.temporal.io",
                "TEMPORAL_UI_NAMESPACE": CLOUD_NS,
                "TEMPORAL_UI_SECURITY_NAMESPACE": CLOUD_SECURITY_BARE,
                "TEMPORAL_UI_SECURITY_URL": "https://elsewhere/namespaces/x/",
            },
            "https://elsewhere/namespaces/x",
        ),
        # v2 on Cloud: the bare name inherits the primary's account suffix.
        (
            {
                "TEMPORAL_UI_URL": "https://cloud.temporal.io",
                "TEMPORAL_UI_NAMESPACE": CLOUD_NS,
                "TEMPORAL_UI_SECURITY_NAMESPACE": CLOUD_SECURITY_BARE,
            },
            f"https://cloud.temporal.io/namespaces/{CLOUD_SECURITY_BARE}.sdvdw",
        ),
        # A qualified name is used as given.
        (
            {
                "TEMPORAL_UI_URL": "https://cloud.temporal.io",
                "TEMPORAL_UI_NAMESPACE": CLOUD_NS,
                "TEMPORAL_UI_SECURITY_NAMESPACE": "other.acct1",
            },
            "https://cloud.temporal.io/namespaces/other.acct1",
        ),
        # v2 in a crashable workspace: same CR value, no suffix on the dev server.
        (
            {
                "TEMPORAL_UI_URL": "https://agent-gateway-1a2b.test.tmprl-demo.cloud/_temporal",
                "TEMPORAL_UI_NAMESPACE": "tmprl-dem-cld-fk-agent-gateway",
                "TEMPORAL_UI_SECURITY_NAMESPACE": CLOUD_SECURITY_BARE,
            },
            "https://agent-gateway-1a2b.test.tmprl-demo.cloud/_temporal"
            f"/namespaces/{CLOUD_SECURITY_BARE}",
        ),
        # v1 primary page plus the v2 security name: base and suffix from the page.
        (
            {
                "TEMPORAL_UI_URL": f"https://cloud.temporal.io/namespaces/{CLOUD_NS}",
                "TEMPORAL_UI_SECURITY_NAMESPACE": CLOUD_SECURITY_BARE,
            },
            f"https://cloud.temporal.io/namespaces/{CLOUD_SECURITY_BARE}.sdvdw",
        ),
        # Full primary page plus injected namespace plus the v2 security name.
        (
            {
                "TEMPORAL_UI_URL": f"https://cloud.temporal.io/namespaces/{CLOUD_NS}",
                "TEMPORAL_UI_NAMESPACE": CLOUD_NS,
                "TEMPORAL_UI_SECURITY_NAMESPACE": CLOUD_SECURITY_BARE,
            },
            f"https://cloud.temporal.io/namespaces/{CLOUD_SECURITY_BARE}.sdvdw",
        ),
        # Talking to Cloud with no UI settings: Cloud, and the bare default.
        (
            {"TEMPORAL_API_KEY": "k", "TEMPORAL_NAMESPACE": CLOUD_NS},
            "https://cloud.temporal.io/namespaces/security.sdvdw",
        ),
    ],
)
def test_security_namespace_url(env: dict[str, str], expected: str) -> None:
    assert temporal_ui.security_namespace_url(env) == expected


def test_workflow_page_escapes_the_id() -> None:
    assert (
        temporal_ui.workflow_page("https://ui/namespaces/ns/", "scan/1 2")
        == "https://ui/namespaces/ns/workflows/scan%2F1%202"
    )


def test_gateway_uses_the_helper() -> None:
    """The dashboard's two links are the helper's answer for the process env."""
    from gateway import server

    assert server.TEMPORAL_UI_URL == temporal_ui.namespace_url()
    assert server.TEMPORAL_UI_SECURITY_URL == temporal_ui.security_namespace_url()
