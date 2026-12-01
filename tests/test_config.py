import pytest

from fellerbuncher.config import DEFAULT_TIMEOUT, load_smtp_settings

BASE = {
    "EMAIL_HOST": "smtp.example.com",
    "EMAIL_PORT": "587",
    "EMAIL_SENDER": "app@example.com",
    "EMAIL_TO": "ops@example.com",
}


def test_no_email_vars_disables_email():
    assert load_smtp_settings({}) is None


def test_blank_values_count_as_unset():
    assert load_smtp_settings({"EMAIL_HOST": "  ", "EMAIL_PWD": ""}) is None


def test_reads_os_environ_by_default(monkeypatch):
    for k in list(BASE) + ["EMAIL_USER", "EMAIL_PWD", "EMAIL_TIMEOUT"]:
        monkeypatch.delenv(k, raising=False)
    assert load_smtp_settings() is None
    for k, v in BASE.items():
        monkeypatch.setenv(k, v)
    assert load_smtp_settings().host == "smtp.example.com"


def test_full_minimal_config():
    s = load_smtp_settings(BASE)
    assert (s.host, s.port, s.sender, s.to) == (
        "smtp.example.com", 587, "app@example.com", ("ops@example.com",)
    )
    assert s.credentials is None
    assert s.timeout == DEFAULT_TIMEOUT


def test_values_are_stripped_and_recipients_split():
    s = load_smtp_settings({**BASE, "EMAIL_PORT": " 25 ", "EMAIL_TO": " a@x , b@y ,, "})
    assert s.port == 25
    assert s.to == ("a@x", "b@y")


def test_credentials_password_kept_verbatim():
    s = load_smtp_settings({**BASE, "EMAIL_USER": "u", "EMAIL_PWD": " p w "})
    assert s.credentials == ("u", " p w ")


def test_repr_masks_password():
    s = load_smtp_settings({**BASE, "EMAIL_USER": "u", "EMAIL_PWD": "hunter2"})
    assert "hunter2" not in repr(s)
    assert "***" in repr(s)


def test_timeout_override():
    assert load_smtp_settings({**BASE, "EMAIL_TIMEOUT": "1.5"}).timeout == 1.5


@pytest.mark.parametrize(
    "env, match",
    [
        ({"EMAIL_PORT": "587"}, "missing: EMAIL_HOST, EMAIL_SENDER, EMAIL_TO"),
        ({**BASE, "EMAIL_SENDER": ""}, "missing: EMAIL_SENDER"),
        ({"EMAIL_USER": "u", "EMAIL_PWD": "p"}, "not configured"),
        ({**BASE, "EMAIL_USER": "u"}, "set together"),
        ({**BASE, "EMAIL_PWD": "p"}, "set together"),
        ({**BASE, "EMAIL_PORT": "25,587"}, "single port"),
        ({**BASE, "EMAIL_PORT": "smtp"}, "integer"),
        ({**BASE, "EMAIL_PORT": "0"}, "between 1 and 65535"),
        ({**BASE, "EMAIL_PORT": "70000"}, "between 1 and 65535"),
        ({**BASE, "EMAIL_TO": " , "}, "no addresses"),
        ({**BASE, "EMAIL_TIMEOUT": "soon"}, "number of seconds"),
        ({**BASE, "EMAIL_TIMEOUT": "0"}, "positive"),
    ],
)
def test_invalid_config_raises(env, match):
    with pytest.raises(ValueError, match=match):
        load_smtp_settings(env)
