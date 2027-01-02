"""Load RSS controls only on pages with a visible feed link."""


def rss_head(head, main):
    if '.xml">RSS' not in main:
        return head
    return head.replace('  </head>', '''    <link rel="stylesheet" href="/assets/rss.css" />
    <script defer src="/assets/rss.js"></script>
  </head>''')
