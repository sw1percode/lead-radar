import urllib.error
from email.message import Message

from check_integrations import describe_error, parse_env


def test_parse_env_skips_comments_and_strips_inline_notes() -> None:
    text = "# header\nA=1\nB=two   # note\nC=\nnot a pair\n"

    assert parse_env(text) == {"A": "1", "B": "two", "C": ""}


def test_describe_error_never_includes_the_url() -> None:
    url = "https://api.telegram.org/botSECRET/getUpdates"
    error = urllib.error.HTTPError(url, 401, "Unauthorized", Message(), None)

    assert describe_error(error) == "HTTP 401"
    assert "SECRET" not in describe_error(urllib.error.URLError(url))
