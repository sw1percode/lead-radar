import hashlib
import logging
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx2
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

TIMEOUT_S = 10.0
MAX_EXTRA_PAGES = 2
PAGE_TEXT_CHARS = 5000
_LINK_HINTS = ("kontakt", "contact", "about", "om-oss", "om oss", "omoss", "foretaget", "företaget")
# Role mailboxes only: a personal address is never kept, whatever the model returns.
_GENERIC_MAILBOXES = frozenset(
    {"info", "kontakt", "contact", "sales", "salj", "hello", "hej", "order", "support", "kundtjanst",
     "kundservice", "office", "kontor", "post", "mail", "ekonomi", "reception"}
)  # fmt: skip
_PHONE = re.compile(r"^\+?[\d\s\-()]{6,20}$")


class SiteFacts(BaseModel):
    summary: str | None = Field(
        description="One or two sentences on what the company does, from the pages only"
    )
    industry: str | None = Field(description="Industry in two or three words")
    size: str | None = Field(description="Employee range if the pages state it, e.g. 50-200, else null")
    public_contacts: list[str] = Field(
        description="Company-level contacts only: info@/kontakt@/sales@ style emails and the main "
        "switchboard phone. Never a named person's email or direct phone."
    )


EXTRACTION_SYSTEM = (
    "You extract company facts from website text for B2B research. Use only what the text states; "
    "return null when a fact is missing. Never return personal contact details of employees."
)


@dataclass(frozen=True)
class Site:
    website: str
    text: str
    pages_fetched: int

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(self.text.encode()).hexdigest()


class _TextAndLinks(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.links: list[tuple[str, str]] = []
        self._skip = 0
        self._href: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style", "noscript", "svg"):
            self._skip += 1
        elif tag == "a":
            self._href = dict(attrs).get("href")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript", "svg"):
            self._skip = max(self._skip - 1, 0)
        elif tag == "a":
            self._href = None

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        text = data.strip()
        if text:
            self.parts.append(text)
            if self._href:
                self.links.append((self._href, text))


async def fetch_site(http: httpx2.AsyncClient, domain: str, user_agent: str) -> Site | None:
    """The home page plus up to two contact/about pages, as plain text. None if the site is unreachable."""
    base = f"https://{domain}/"
    robots = await _robots(http, base)
    home = await _get_html(http, base, robots, user_agent)
    if home is None:
        return None
    url, html = home
    parser = _parse(html)
    texts = [_clip(parser.parts)]
    for link in _extra_pages(url, parser.links):
        page = await _get_html(http, link, robots, user_agent)
        if page is not None:
            texts.append(_clip(_parse(page[1]).parts))
    return Site(website=url, text="\n\n".join(texts), pages_fetched=len(texts))


def keep_company_contacts(contacts: list[str]) -> list[str]:
    kept = []
    for contact in contacts:
        value = contact.strip()
        if "@" in value:
            if value.split("@", 1)[0].lower() in _GENERIC_MAILBOXES:
                kept.append(value.lower())
        elif _PHONE.match(value):
            kept.append(value)
    return list(dict.fromkeys(kept))


async def _robots(http: httpx2.AsyncClient, base: str) -> RobotFileParser:
    parser = RobotFileParser()
    try:
        response = await http.get(urljoin(base, "/robots.txt"), timeout=TIMEOUT_S)
    except httpx2.HTTPError:
        response = None
    # No robots.txt (or an unreadable one) allows everything, as crawlers conventionally treat it.
    parser.parse(response.text.splitlines() if response is not None and response.status_code == 200 else [])
    return parser


async def _get_html(
    http: httpx2.AsyncClient, url: str, robots: RobotFileParser, user_agent: str
) -> tuple[str, str] | None:
    if not robots.can_fetch(user_agent, url):
        logger.info("robots.txt disallows %s", url)
        return None
    try:
        response = await http.get(url, timeout=TIMEOUT_S)
    except httpx2.HTTPError as exc:
        logger.info("enrichment fetch failed for %s: %s", url, type(exc).__name__)
        return None
    if response.is_error or "html" not in response.headers.get("content-type", ""):
        return None
    return str(response.url), response.text


def _extra_pages(base_url: str, links: list[tuple[str, str]]) -> list[str]:
    host = urlsplit(base_url).hostname
    found: list[str] = []
    for href, text in links:
        url = urljoin(base_url, href).split("#")[0]
        hint = f"{href} {text}".lower()
        if urlsplit(url).hostname == host and url != base_url and any(h in hint for h in _LINK_HINTS):
            found.append(url)
    return list(dict.fromkeys(found))[:MAX_EXTRA_PAGES]


def _parse(html: str) -> _TextAndLinks:
    parser = _TextAndLinks()
    parser.feed(html)
    return parser


def _clip(parts: list[str]) -> str:
    return " ".join(parts)[:PAGE_TEXT_CHARS]
