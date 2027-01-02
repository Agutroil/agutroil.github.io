"""Shared stylesheet references for generated RSS feeds.

The XSLT instruction gives Firefox and other XSLT browsers a full HTML view.
The CSS instruction is a readable fallback for current Chromium, which removed
XSLT processing instructions. Both files are local and use no scripts or fonts.
"""
from __future__ import annotations

FEED_STYLESHEET = (
    '<?xml-stylesheet type="text/xsl" href="/assets/feed.xsl"?>\n'
    '<?xml-stylesheet type="text/css" href="/assets/feed.css"?>\n'
)


def feed_stylesheet(xml: str) -> str:
    """Insert the stylesheet processing instructions after the XML declaration."""
    marker = '?>\n'
    if xml.startswith('<?xml') and marker in xml:
        head, rest = xml.split(marker, 1)
        return head + marker + FEED_STYLESHEET + rest
    return FEED_STYLESHEET + xml
