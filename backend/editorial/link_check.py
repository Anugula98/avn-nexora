"""The weekly look at the social media pages: does the link still lead to a page?

Many networks show robots a login page or an error, so only a clear "not found" counts as
missing. Everything else that is not a page is "could not be checked".
"""

from __future__ import annotations

import http.client
import re
from urllib.parse import urljoin, urlsplit

from django.core.exceptions import ValidationError
from django.utils import timezone

from common.public_web import PinnedConnection, public_address
from editorial.models import SocialLink

MOST_REDIRECTS = 4
#: They show robots the same page for every address, also for one that does not exist (tried on
#: 2026-12-30), so an answer proves nothing.
SAME_FOR_ALL = {"instagram", "facebook", "x", "pinterest"}
#: Where networks send a robot instead of showing the page.
LOGIN = re.compile(r"/(accounts/)?(login|signin|sign-in|authwall|checkpoint|consent)\b", re.I)


def _answer(url: str) -> tuple[int, str]:
    """The status of one https page and where it sends us. Our own network is out of reach."""
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.port not in (None, 443):
        raise ValidationError("Not a public https link.")
    connection = PinnedConnection(parts.hostname, public_address(parts.hostname))
    path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
    try:
        connection.request("GET", path, headers={"User-Agent": "Mozilla/5.0 (link check)"})
        response = connection.getresponse()
        return response.status, response.getheader("Location") or ""
    finally:
        connection.close()


def check(url: str) -> str:
    try:
        for _ in range(MOST_REDIRECTS + 1):
            status, target = _answer(url)
            if status in (404, 410):
                return SocialLink.MISSING
            if 200 <= status < 300:
                return SocialLink.OPENS
            if not (300 <= status < 400 and target):
                return SocialLink.UNKNOWN
            url = urljoin(url, target)
            if LOGIN.search(urlsplit(url).path):
                return SocialLink.UNKNOWN
    except (OSError, http.client.HTTPException, ValidationError, ValueError):
        pass  # no answer, or an address we do not open: says nothing about the page
    return SocialLink.UNKNOWN


def check_active_links() -> dict[str, int]:
    """Looks at every active link and notes the result next to it. Changes nothing else."""
    counts: dict[str, int] = {}
    for pk, network, address in list(
        SocialLink.objects.filter(is_active=True).values_list("pk", "network", "address")
    ):
        result = check(address)
        if result == SocialLink.OPENS and network in SAME_FOR_ALL:
            result = SocialLink.UNKNOWN
        # Only while the address is still the one that was opened.
        SocialLink.objects.filter(pk=pk, address=address).update(
            check_result=result, checked_at=timezone.now()
        )
        counts[result] = counts.get(result, 0) + 1
    return counts
