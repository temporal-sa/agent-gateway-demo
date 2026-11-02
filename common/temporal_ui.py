"""Where a Temporal Web UI link points, on a laptop, on Temporal Cloud and in a workspace.

Every UI link the gateway renders is built here, from the environment, so the
dashboard's top bar and the security scan's deep link cannot disagree about where
a namespace lives.

  TEMPORAL_UI_URL          the UI *base*: `https://cloud.temporal.io` on Temporal
                           Cloud, `https://<workspace host>/_temporal` in a
                           crashable workspace (both injected by the demo cloud
                           platform). For compatibility it may instead be a full
                           namespace page (`<base>/namespaces/<ns>`), which is
                           what the v1 platform and older deployments set; that
                           form is recognised by TEMPORAL_UI_NAMESPACE being
                           unset, or by the URL already containing
                           `/namespaces/` (a project that still sets the full
                           page while the platform injects the namespace).
  TEMPORAL_UI_NAMESPACE    the namespace this process's links open, as the UI
                           names it: `<name>.<account>` on Cloud, the bare name
                           on a dev server. Injected by the platform.
  TEMPORAL_UI_SECURITY_NAMESPACE
                           the Security team's namespace, which the gateway holds
                           no credential for and so cannot learn on its own. Give
                           the name without an account suffix: it inherits the
                           suffix of TEMPORAL_UI_NAMESPACE, because both
                           namespaces live in one account (Cloud) or on one dev
                           server (workspace, laptop). That is what lets one
                           value be right on Cloud and in a workspace, where the
                           dev server's namespaces carry no suffix. A value that
                           already contains a "." is used as given.
  TEMPORAL_UI_SECURITY_URL the security namespace's full page, verbatim. The v1
                           setting, kept as an explicit override; it wins.

Nothing set at all means a laptop: the local dev server's UI on :8233, or Temporal
Cloud when the process has an API key or TLS (it is talking to Cloud, so its UI
is Cloud's). Namespaces then fall back to TEMPORAL_NAMESPACE, else the team's
default.

Paths are `<base>/namespaces/<ns>` and `<base>/namespaces/<ns>/workflows/<id>`,
the same on the OSS Web UI and on Temporal Cloud.
"""

from __future__ import annotations

import os
from typing import Mapping, Optional
from urllib.parse import quote

DEV_SERVER_UI = "http://localhost:8233"
CLOUD_UI = "https://cloud.temporal.io"

# The local fallbacks, matching the namespaces Dockerfile.temporal creates.
# "waypoint" is common.models.WAYPOINT_NAMESPACE; "security" is the Security
# team's own constant, restated rather than imported so the gateway does not
# reach into the security_scan package for a display default.
DEFAULT_NAMESPACE = "waypoint"
DEFAULT_SECURITY_NAMESPACE = "security"

_TRUTHY = {"1", "true", "yes", "on"}
_NAMESPACES_SEGMENT = "/namespaces/"


def _get(env: Mapping[str, str], key: str) -> str:
    return (env.get(key) or "").strip()


def _fallback_base(env: Mapping[str, str]) -> str:
    if _get(env, "TEMPORAL_API_KEY") or _get(env, "TEMPORAL_TLS").lower() in _TRUTHY:
        return CLOUD_UI
    return DEV_SERVER_UI


def namespace_page(base: str, namespace: str) -> str:
    """`<base>/namespaces/<ns>`, with the namespace escaped as one path segment."""
    return base.rstrip("/") + _NAMESPACES_SEGMENT + quote(namespace, safe="")


def workflow_page(namespace_url: str, workflow_id: str) -> str:
    """A workflow's page under a namespace page.

    The dashboard's JavaScript builds the same path for the security scan link
    (namespace page + "/workflows/" + encodeURIComponent(id)); keep them equal.
    """
    return namespace_url.rstrip("/") + "/workflows/" + quote(workflow_id, safe="")


def _is_namespace_page(env: Mapping[str, str]) -> bool:
    """Whether TEMPORAL_UI_URL is the v1 form, a full namespace page."""
    url = _get(env, "TEMPORAL_UI_URL")
    if not url:
        return False
    return not _get(env, "TEMPORAL_UI_NAMESPACE") or _NAMESPACES_SEGMENT in url


def _ui_base(env: Mapping[str, str]) -> str:
    """The UI base, whichever form TEMPORAL_UI_URL arrived in."""
    url = _get(env, "TEMPORAL_UI_URL").rstrip("/")
    if not url:
        return _fallback_base(env)
    if not _is_namespace_page(env):
        return url
    # v1 form: a namespace page. Its base is everything before /namespaces/.
    head, sep, _ = url.rpartition(_NAMESPACES_SEGMENT)
    return head if sep else url


def _primary_namespace(env: Mapping[str, str], default: str) -> str:
    return (
        _get(env, "TEMPORAL_UI_NAMESPACE")
        or _get(env, "TEMPORAL_NAMESPACE")
        or default
    )


def namespace_url(
    env: Optional[Mapping[str, str]] = None, *, default_namespace: str = DEFAULT_NAMESPACE
) -> str:
    """This process's own namespace page."""
    env = os.environ if env is None else env
    url = _get(env, "TEMPORAL_UI_URL").rstrip("/")
    if url and _is_namespace_page(env):
        # v1: already the namespace page.
        return url
    return namespace_page(_ui_base(env), _primary_namespace(env, default_namespace))


def qualify_like(name: str, reference: str) -> str:
    """Give `name` the account suffix `reference` carries, if it has none of its own.

    `security` beside `waypoint` stays `security`; beside
    `tmprl-dem-cld-x.abc12` it becomes `security.abc12`.
    """
    if "." in name:
        return name
    _, dot, account = reference.partition(".")
    return f"{name}.{account}" if dot and account else name


def security_namespace_url(
    env: Optional[Mapping[str, str]] = None,
    *,
    default_namespace: str = DEFAULT_NAMESPACE,
    default_security_namespace: str = DEFAULT_SECURITY_NAMESPACE,
) -> str:
    """The Security team's namespace page, on the same UI as this process's."""
    env = os.environ if env is None else env
    explicit = _get(env, "TEMPORAL_UI_SECURITY_URL").rstrip("/")
    if explicit:
        return explicit
    name = _get(env, "TEMPORAL_UI_SECURITY_NAMESPACE") or default_security_namespace
    primary = _primary_namespace(env, default_namespace)
    if _is_namespace_page(env):
        # v1 form: the primary namespace is the last segment of the page URL.
        _, sep, tail = _get(env, "TEMPORAL_UI_URL").rstrip("/").rpartition(
            _NAMESPACES_SEGMENT
        )
        if sep and tail:
            primary = tail
    return namespace_page(_ui_base(env), qualify_like(name, primary))
