from io import StringIO

import pytest
import sentry_sdk
from django.core.management import call_command
from django.core.management.base import CommandError

from config import sentry
from config.sentry import REMOVED, init_sentry, scrub_event


def event(**parts):
    return {"event_id": "abc", "level": "error", **parts}


def test_request_bodies_cookies_and_tokens_are_removed():
    cleaned = scrub_event(event(request={
        "url": "https://smarthire.example.com/api/auth/login/?token=abc123", "method": "POST", "query_string": "token=abc123&x=1",
        "data": {"email": "ana@example.com", "password": "hunter2"}, "cookies": {"sessionid": "s3cret"},
        "headers": {"Authorization": "Bearer eyJ.abc", "Cookie": "sessionid=s3cret", "X-CSRFToken": "t", "User-Agent": "Mozilla", "Host": "smarthire.example.com"},
        "env": {"REMOTE_ADDR": "10.1.2.3"},
    }))
    request = cleaned["request"]
    assert "data" not in request and "cookies" not in request and "env" not in request
    assert request["headers"]["Authorization"] == REMOVED and request["headers"]["Cookie"] == REMOVED and request["headers"]["X-CSRFToken"] == REMOVED
    assert request["headers"]["User-Agent"] == "Mozilla" and request["headers"]["Host"] == "smarthire.example.com"
    assert request["query_string"] == REMOVED and request["url"] == "https://smarthire.example.com/api/auth/login/"
    assert request["method"] == "POST"
    assert "abc123" not in str(cleaned) and "hunter2" not in str(cleaned) and "s3cret" not in str(cleaned) and "eyJ" not in str(cleaned)


def test_a_person_is_reduced_to_an_id():
    assert scrub_event(event(user={"id": 7, "email": "ana@example.com", "username": "ana", "ip_address": "1.2.3.4"}))["user"] == {"id": 7}
    assert scrub_event(event(user={"email": "ana@example.com"}))["user"] == {}


def test_email_addresses_are_masked_wherever_they_are():
    cleaned = scrub_event(event(
        message="Could not email ana.adams+test@example.com today",
        exception={"values": [{"type": "SMTPRecipientsRefused", "value": "{'ana@example.com': (550, b'no')}"}]},
        extra={"to": "ben@example.org", "nested": {"list": ["x@y.co", {"again": "z@w.io"}]}},
    ))
    assert "@" not in str(cleaned)
    assert cleaned["message"] == "Could not email [email] today"


def test_secret_looking_fields_are_blanked_at_any_depth():
    cleaned = scrub_event(event(extra={"GEMINI_API_KEY": "AIza123", "db": {"password": "pw", "name": "smarthire"}, "list": [{"auth_token": "t", "ok": 1}], "refresh_token": "r"}))
    extra = cleaned["extra"]
    assert extra["GEMINI_API_KEY"] == REMOVED and extra["db"] == {"password": REMOVED, "name": "smarthire"} and extra["list"] == [{"auth_token": REMOVED, "ok": 1}]
    assert extra["refresh_token"] == REMOVED


def test_ordinary_error_details_are_kept():
    cleaned = scrub_event(event(
        message="Division by zero", exception={"values": [{"type": "ZeroDivisionError", "value": "division by zero"}]},
        tags={"runtime": "CPython 3.11"}, request={"url": "https://x.example.com/api/analytics/candidate/", "method": "GET"},
    ))
    assert cleaned["exception"]["values"][0]["value"] == "division by zero" and cleaned["tags"] == {"runtime": "CPython 3.11"}
    assert cleaned["request"]["url"] == "https://x.example.com/api/analytics/candidate/"


def test_bot_noise_is_dropped():
    assert scrub_event(event(logger="django.security.DisallowedHost", message="Invalid HTTP_HOST header")) is None
    assert scrub_event(event(logger="django.request")) is not None


def test_a_very_deeply_nested_value_cannot_cause_trouble():
    deep = current = {}
    for _ in range(50):
        current["next"] = {}
        current = current["next"]
    assert scrub_event(event(extra=deep))["extra"] is not None


def test_an_event_with_nothing_to_clean_passes_through():
    assert scrub_event({"event_id": "x"}) == {"event_id": "x"}


def test_sentry_stays_off_without_a_dsn(monkeypatch):
    calls = []
    monkeypatch.setattr(sentry_sdk, "init", lambda **kw: calls.append(kw))
    assert init_sentry("") is False and init_sentry(None) is False and calls == []


def test_privacy_options_use_only_what_the_installed_sdk_knows():
    from sentry_sdk.consts import DEFAULT_OPTIONS

    options = sentry.privacy_options()
    assert options["max_request_body_size"] == "never"
    if "data_collection" in DEFAULT_OPTIONS:
        collection = options["data_collection"]
        assert collection["user_info"] is False and collection["http_bodies"] == [] and collection["cookies"] == {"mode": "off"}
        assert collection["url_query_params"] == {"mode": "off"} and collection["stack_frame_variables"] is False
        assert collection["http_headers"]["request"]["mode"] == "allowlist"
        assert "authorization" not in collection["http_headers"]["request"]["terms"] and "cookie" not in collection["http_headers"]["request"]["terms"]


def test_older_sdks_get_their_own_option_names(monkeypatch):
    import sentry_sdk.consts as consts

    monkeypatch.setattr(consts, "DEFAULT_OPTIONS", {"dsn": None, "send_default_pii": False, "max_request_body_size": "medium", "include_local_variables": True})
    assert sentry.privacy_options() == {"send_default_pii": False, "max_request_body_size": "never", "include_local_variables": False}
    monkeypatch.setattr(consts, "DEFAULT_OPTIONS", {"dsn": None, "max_request_body_size": "medium"})   # an SDK that has dropped the others
    assert sentry.privacy_options() == {"max_request_body_size": "never"}


class Capture(sentry_sdk.transport.Transport):
    events = []

    def capture_envelope(self, envelope):
        for item in envelope.items:
            if item.headers.get("type") == "event":
                Capture.events.append(item.payload.json)


@pytest.fixture
def live_sentry():
    """The real SDK, started the way production starts it, with a transport that keeps events instead of sending them."""
    Capture.events.clear()
    assert init_sentry("https://key@o1.ingest.sentry.io/2", environment="test", release="t1", transport=Capture) is True
    yield Capture
    sentry_sdk.get_client().close()
    sentry_sdk.init()   # off again


def test_the_real_sdk_accepts_our_settings(live_sentry):
    client = sentry_sdk.get_client()
    assert client.is_active() and client.options["environment"] == "test" and client.options["release"] == "t1"
    assert client.options["before_send"] is scrub_event


def test_a_real_error_report_is_scrubbed_before_it_is_sent(live_sentry):
    with sentry_sdk.new_scope() as scope:
        scope.set_user({"id": 3, "email": "ana@example.com"})
        scope.set_extra("candidate", "ana@example.com")
        try:
            raise ValueError("could not parse the resume of ana@example.com")
        except ValueError:
            sentry_sdk.capture_exception()
    sentry_sdk.flush()
    assert len(live_sentry.events) == 1
    sent = str(live_sentry.events[0])
    assert "ana@example.com" not in sent and "[email]" in sent and live_sentry.events[0]["user"] == {"id": 3}


# Built at run time: an error report includes lines of source code around the failure, and these must not be found there
COOKIE = "-".join(["cookie", "secret", "value"])
QUERY = "-".join(["query", "secret", "value"])
BEARER = "-".join(["bearer", "secret", "value"])


@pytest.mark.django_db
def test_a_failing_web_request_is_reported_without_personal_data(live_sentry, monkeypatch, make_user, auth_client):
    from apps.analytics import views

    me = make_user("ana.adams@example.com", first_name="Ana")
    api = auth_client(me)
    api.raise_request_exception = False
    monkeypatch.setattr(views.CandidateAnalyticsView, "get", lambda self, request: (_ for _ in ()).throw(RuntimeError(f"boom for {me.email}")))
    api.cookies["sessionid"] = COOKIE
    response = api.get(f"/api/analytics/candidate/?token={QUERY}", HTTP_X_API_KEY=BEARER)
    sentry_sdk.flush()
    assert response.status_code == 500 and len(live_sentry.events) == 1
    sent = str(live_sentry.events[0])
    for secret in ("ana.adams@example.com", COOKIE, QUERY, BEARER, "Bearer", "eyJ"):
        assert secret not in sent, secret
    assert "RuntimeError" in sent and "/api/analytics/candidate/" in sent      # what failed and where is still there


def test_the_check_command_refuses_when_sentry_is_off():
    sentry_sdk.init()
    with pytest.raises(CommandError, match="not switched on"):
        call_command("sentry_check", stdout=StringIO())


def test_the_check_command_sends_one_test_event(live_sentry):
    out = StringIO()
    call_command("sentry_check", stdout=out)
    assert "Sent test event" in out.getvalue() and len(live_sentry.events) == 1
    assert "error reporting works" in str(live_sentry.events[0])
