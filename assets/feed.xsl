<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet version="1.0"
  xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  xmlns:atom="http://www.w3.org/2005/Atom">
  <xsl:output method="html" encoding="UTF-8" indent="yes" />
  <xsl:template match="/rss/channel">
    <xsl:variable name="lang">
      <xsl:choose>
        <xsl:when test="starts-with(translate(string(language), 'EN', 'en'), 'de')">de</xsl:when>
        <xsl:otherwise>en</xsl:otherwise>
      </xsl:choose>
    </xsl:variable>
    <xsl:variable name="de" select="$lang = 'de'" />
    <xsl:variable name="feedUrl" select="(atom:link[@rel='self']/@href)[1]" />
    <html>
      <xsl:attribute name="lang"><xsl:value-of select="$lang" /></xsl:attribute>
      <xsl:attribute name="xml:lang"><xsl:value-of select="$lang" /></xsl:attribute>
      <head>
        <meta charset="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <meta name="robots" content="noindex" />
        <title><xsl:value-of select="title" /></title>
        <style>
          :root { color-scheme: light; --ink: #102847; --muted: #45627d; --line: #c8dff0; --paper: #ffffff; --sky: #d9f2ff; --accent: #0f6d8f; }
          * { box-sizing: border-box; }
          body { margin: 0; background: var(--sky); color: var(--ink); font-family: system-ui, -apple-system, "Segoe UI", sans-serif; line-height: 1.6; }
          main { width: min(100% - 32px, 780px); margin: 0 auto; padding: 32px 0 48px; }
          header, article, footer { background: var(--paper); border: 1px solid var(--line); border-radius: 18px; padding: 24px; margin-bottom: 18px; }
          .label { margin: 0 0 4px; color: var(--accent); font-size: .78rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
          h1 { margin: 0 0 8px; font-size: clamp(1.7rem, 5vw, 2.4rem); line-height: 1.15; }
          .lead { margin: 0 0 16px; color: var(--muted); font-size: 1.05rem; }
          .hint { margin: 0 0 12px; padding: 12px 14px; background: #eef8ff; border-left: 4px solid var(--accent); border-radius: 8px; }
          .feed-url { display: block; overflow-wrap: anywhere; font-family: ui-monospace, monospace; font-size: .85rem; background: #f4f9fd; padding: 8px 10px; border-radius: 6px; }
          a { color: #0b5f82; text-underline-offset: 3px; }
          a:focus-visible { outline: 3px solid #964200; outline-offset: 3px; border-radius: 4px; }
          article { padding: 20px 22px; }
          article h2 { margin: 4px 0 8px; font-size: 1.22rem; line-height: 1.3; }
          time { display: block; color: var(--muted); font-size: .85rem; }
          article p { margin: 0 0 10px; }
          .item-link { margin: 0; font-weight: 600; }
          footer { color: var(--muted); font-size: .9rem; }
          footer p { margin: 0 0 6px; }
          footer p:last-child { margin-bottom: 0; }
        </style>
      </head>
      <body>
        <main>
          <header>
            <p class="label">Agutroil · RSS</p>
            <h1><xsl:value-of select="title" /></h1>
            <p class="lead"><xsl:value-of select="description" /></p>
            <p class="hint">
              <xsl:choose>
                <xsl:when test="$de">Diesen Feed im RSS-Reader abonnieren: Adresse kopieren und in deinen Reader einfügen. Der Feed enthält Titel, Datum, Text und Link jedes Eintrags.</xsl:when>
                <xsl:otherwise>Subscribe to this feed in an RSS reader: copy the address into your reader. The feed contains the title, date, text and link of each entry.</xsl:otherwise>
              </xsl:choose>
            </p>
            <code class="feed-url"><xsl:value-of select="$feedUrl" /></code>
            <p>
              <a href="{link}"><xsl:choose><xsl:when test="$de">Zur Website</xsl:when><xsl:otherwise>Visit the website</xsl:otherwise></xsl:choose></a>
            </p>
          </header>
          <xsl:for-each select="item">
            <article>
              <time><xsl:value-of select="pubDate" /></time>
              <h2><a href="{link}"><xsl:value-of select="title" /></a></h2>
              <p><xsl:value-of select="description" /></p>
              <p class="item-link">
                <a href="{link}"><xsl:choose><xsl:when test="$de">Eintrag öffnen</xsl:when><xsl:otherwise>Open entry</xsl:otherwise></xsl:choose></a>
              </p>
            </article>
          </xsl:for-each>
          <footer>
            <p><xsl:choose><xsl:when test="$de">Dieser Feed wird von Agutroil bereitgestellt. Der Link zur Website führt zur passenden Übersichtsseite.</xsl:when><xsl:otherwise>This feed is provided by Agutroil. The website link leads to the matching overview page.</xsl:otherwise></xsl:choose></p>
            <p><a href="{link}"><xsl:value-of select="link" /></a></p>
          </footer>
        </main>
      </body>
    </html>
  </xsl:template>
</xsl:stylesheet>
