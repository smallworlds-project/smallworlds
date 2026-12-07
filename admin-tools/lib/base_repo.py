"""Where the SmallWorlds base repository lives on GitHub, and where it lived.

The base moves from the personal account to the organisation
`smallworlds-project` (.scratch/github-organisation/checklist.md). Every release
tag up to the move names the old address, and tags are immutable, so overlays,
clusters and offline bundles will carry both for good: GitHub redirects the old
one as long as no repository of that name is created again.

    SLUG    the address new URLs are written with
    SLUGS   every address a URL of the base may carry; recognise all of them

Tools that *read* an overlay, a rendered Application or a cluster recognise
SLUGS; tools that *write* a URL use SLUG. Changing SLUG is the switch to the
new address; a slug never leaves SLUGS.
"""
from __future__ import annotations

import re

OLD = "stephan271/smallworlds"
NEW = "smallworlds-project/smallworlds"

SLUG = OLD
SLUGS = (OLD, NEW)

# Regex alternation matching any slug, e.g. inside a URL pattern.
PATTERN = "(?:" + "|".join(re.escape(slug) for slug in SLUGS) + ")"


def key(url: str | None) -> str:
    """'owner/name', lower case, of a GitHub URL in any of its spellings
    (https, ssh, with or without .git); other text comes back lower-cased."""
    if not url:
        return ""
    text = url.strip().lower()
    m = re.search(r"github\.com[/:]([^/\s]+/[^/\s?#]+?)(?:\.git)?/?$", text)
    return m.group(1) if m else text


def is_base(url: str | None) -> bool:
    """True when `url` points at the base repository, by any of its addresses."""
    return key(url) in SLUGS


def mentions_base(text: str | None) -> bool:
    """True when `text` (a URL with a path, a manifest) names the base anywhere."""
    lowered = (text or "").lower()
    return any(slug in lowered for slug in SLUGS)
