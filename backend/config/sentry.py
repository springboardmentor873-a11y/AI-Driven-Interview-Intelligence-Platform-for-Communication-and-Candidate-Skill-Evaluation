"""Error monitoring with Sentry (Milestone 4, Day 7). Switched on only when SENTRY_DSN is set.

SmartHire handles résumés, spoken answers and scores, so nothing personal may leave the server in an error report.
Two layers protect that: Sentry's own collection settings (`privacy_options`) switch off user details, cookies, request
bodies, query strings and local variables, and `scrub_event` runs on every event before it is sent as a second check,
removing anything that still looks like an email address, a password, a token or a key.
"""
import re

SENSITIVE_HEADERS = {"authorization", "cookie", "set-cookie", "x-csrftoken", "proxy-authorization", "x-api-key"}
SENSITIVE_WORDS = ("password", "passwd", "secret", "token", "api_key", "apikey", "authorization", "credential", "key")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
REMOVED = "[removed]"
IGNORED_LOGGERS = ("django.security.DisallowedHost",)  # bots sending a wrong Host header, not our bug
SAFE_HEADERS = ["user-agent", "content-type", "content-length", "accept", "accept-language", "host"]


def _looks_sensitive(name):
    name = str(name).lower()
    return any(word in name for word in SENSITIVE_WORDS)


def _clean(value, depth=0):
    """A copy of any JSON-like value with sensitive keys blanked and email addresses masked."""
    if depth > 8:
        return REMOVED
    if isinstance(value, dict):
        return {k: (REMOVED if _looks_sensitive(k) else _clean(v, depth + 1)) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v, depth + 1) for v in value]
    if isinstance(value, str):
        return EMAIL.sub("[email]", value)
    return value


def scrub_event(event, hint=None):
    """Remove personal data from an error event. Returns None to drop the event entirely."""
    if (event.get("logger") or "") in IGNORED_LOGGERS:
        return None
    request = event.get("request")
    if isinstance(request, dict):
        request.pop("data", None)        # bodies can hold answers, résumés and passwords
        request.pop("cookies", None)
        headers = request.get("headers")
        if isinstance(headers, dict):
            request["headers"] = {k: (REMOVED if k.lower() in SENSITIVE_HEADERS else v) for k, v in headers.items()}
        if request.get("query_string"):
            request["query_string"] = REMOVED  # reset and unsubscribe links carry tokens
        if request.get("url"):
            request["url"] = request["url"].split("?")[0]
        request.pop("env", None)
    user = event.get("user")
    if isinstance(user, dict):  # keep only the id, so errors can be counted per person without knowing who they are
        event["user"] = {"id": user.get("id")} if user.get("id") is not None else {}
    for key in ("extra", "contexts", "tags"):
        if key in event:
            event[key] = _clean(event[key])
    for section in ("exception", "logentry", "breadcrumbs"):
        if section in event:
            event[section] = _clean(event[section])
    if isinstance(event.get("message"), str):
        event["message"] = EMAIL.sub("[email]", event["message"])
    return event


def privacy_options():
    """Sentry's own switches for not collecting personal data, whichever way this version of the SDK spells them.

    Version 3 has one `data_collection` setting. Older versions have separate options, which version 3 no longer accepts,
    so only the options the installed SDK really knows are used (an unknown option stops the server from starting).
    """
    try:
        from sentry_sdk.consts import DEFAULT_OPTIONS

        known = set(DEFAULT_OPTIONS)
    except Exception:  # noqa: BLE001
        known = set()
    if "data_collection" in known:
        return {
            "data_collection": {
                "user_info": False,                      # no email, username or IP address
                "cookies": {"mode": "off"},
                "http_headers": {"request": {"mode": "allowlist", "terms": SAFE_HEADERS}},
                "http_bodies": [],                       # no request or response bodies
                "url_query_params": {"mode": "off"},     # reset and unsubscribe links carry tokens
                "database_query_data": False,
                "queues": False,
                "stack_frame_variables": False,          # no local variables from the code that failed
                "gen_ai": {"inputs": False, "outputs": False},
            },
            "max_request_body_size": "never",
        }
    legacy = {"send_default_pii": False, "max_request_body_size": "never", "include_local_variables": False}
    return {key: value for key, value in legacy.items() if not known or key in known}


def init_sentry(dsn, environment="production", release="unknown", traces_sample_rate=0.0, transport=None):
    """Start error reporting. Does nothing without a DSN. `transport` is only given by tests."""
    if not dsn:
        return False
    import sentry_sdk

    options = {"transport": transport} if transport else {}
    sentry_sdk.init(
        dsn=dsn, environment=environment, release=release, traces_sample_rate=traces_sample_rate,
        before_send=scrub_event, **privacy_options(), **options,
    )
    return True
