#!/usr/bin/env python3
"""Build the shared homepage about section, project overview cards and statistics strip."""
from __future__ import annotations

from html import escape

from build_projects import project_url, projects_index_url
from site_assets import ROOT, avif_srcset, image_size, responsive_srcset
from site_content import load_projects, load_versions, stats_bar


def _picture(src: str, alt: str, width: int, height: int, sizes: str,
             eager: bool = False, widths: tuple[int, ...] = (640, 960, 1280)) -> str:
    avif = avif_srcset(src, widths)
    srcset = responsive_srcset(src, widths)
    source = (f'<source type="image/avif" srcset="{escape(avif, quote=True)}" '
              f'sizes="{sizes}" />' if avif else '')
    loading = 'loading="eager" fetchpriority="high"' if eager else 'loading="lazy"'
    return (f'<picture>{source}<img src="{escape(src, quote=True)}" '
            f'srcset="{escape(srcset, quote=True)}" sizes="{sizes}" '
            f'width="{width}" height="{height}" style="aspect-ratio: {width} / {height}" '
            f'{loading} decoding="async" alt="{escape(alt, quote=True)}" /></picture>')


def render_home_hero(locale: str) -> str:
    """Restore the pre-P-AW20 about section: copy left, portrait in a white round frame right."""
    german = locale == 'de'
    src = '/assets/anton-deister-profile.webp'
    width, height = image_size(ROOT / src.lstrip('/'))
    alt = 'Porträt von Anton Deister' if german else 'Portrait of Anton Deister'
    if german:
        label = 'Agutroil · Über mich'
        lead = ('Seit 2007 entwickle ich Websites. Heute arbeite ich als Full-Stack-Entwickler unter Linux '
                'und baue auch Software und Spiele. Auf GitHub findest du mich als <b>Agutroil</b>.')
        heading = 'Mein Hauptprojekt ist Faltora'
        copy = ('Mit <a href="#projekte">Faltora</a> entwickle ich ein kostenloses CMS für kleine Unternehmen, '
                'Selbstständige und Vereine. Der Prototyp läuft auf eigenem PHP-Webhosting. Im Editor kannst du '
                'Preise ändern, Öffnungszeiten pflegen und Terminanfragen bearbeiten.')
        more = ('Ich begleite meine Projekte von der ersten Skizze bis zum Release. Dabei schreibe ich Werkzeuge, '
                'die Tests automatisieren. Bei Spielen interessiert mich vor allem, wie sie auf älterer Hardware '
                'flüssig laufen.')
    else:
        label = 'Agutroil · About me'
        lead = ('I’ve been building websites since 2007. Today I work across the full stack on Linux and build '
                'software and games. On GitHub I go by <b>Agutroil</b>.')
        heading = 'My main project is Faltora'
        copy = ('I’m building <a href="#projekte">Faltora</a>, a free CMS for small businesses, freelancers and '
                'clubs. The prototype runs on your own PHP hosting. Its editor lets you update prices, change '
                'opening hours and manage appointment requests.')
        more = ('I take projects from the first sketch to release and build tools to automate testing along the '
                'way. In game development, I focus on keeping games smooth on older hardware.')
    sizes = '(max-width: 640px) 180px, 220px'
    portrait = _picture(src, alt, width, height, sizes, eager=True, widths=(320, 560))
    return f'''        <div class="split bio">
          <div class="bio-copy">
            <p class="label">{label}</p>
            <h1 id="profil">Anton Deister<span>.</span></h1>
            <p class="motto">Code. <b>Linux.</b> <em>Magic.</em></p>
            <p class="lead">{lead}</p>
            <h2>{heading}</h2>
            <p>{copy}</p>
            <p class="bio-more">{more}</p>
          </div>

          <div class="portrait">
            {portrait}
          </div>
        </div>'''


def render_home_projects(locale: str) -> str:
    german = locale == 'de'
    current_version = load_versions()['startingPoint']
    projects = load_projects()['projects']
    cards = []
    for project in projects:
        src = project['image'][locale]
        width, height = image_size(ROOT / src.lstrip('/'))
        alt = project['imageAlt'][locale]
        link = project_url(project['slug'], locale)
        summary = project['summary'][locale]
        status = {
            'in-progress': 'In Entwicklung' if german else 'In development',
            'active': 'Aktiv' if german else 'Active',
            'paused': 'Pausiert' if german else 'Paused',
        }.get(project['status'], project['status'])
        if project['id'] == 'faltora':
            status = f'{status} · Faltora {escape(current_version)}'
        sizes = '(max-width: 640px) calc(100vw - 48px), (max-width: 960px) 45vw, 420px'
        more = 'Projekt ansehen' if german else 'View project'
        stats = (f'\n              <div class="home-stats">{stats_bar(locale)}</div>'
                 if project['id'] == 'faltora' else '')
        cards.append(f'''          <article class="home-project-card">
            <a class="home-project-image" href="{link}" tabindex="-1" aria-hidden="true">
              {_picture(src, alt, width, height, sizes)}
            </a>
            <div class="home-project-body">
              <p class="home-project-status">{status}</p>{stats}
              <h3><a href="{link}">{escape(project['name'])}</a></h3>
              <p>{escape(summary)}</p>
              <a class="home-project-link" href="{link}">{more}<span class="visually-hidden">: {escape(project['name'])}</span> →</a>
            </div>
          </article>''')
    heading = 'Projekte im Überblick' if german else 'Projects at a glance'
    label = 'Projekte' if german else 'Projects'
    intro = ('Die wichtigsten Projekte zuerst, jeweils mit echtem Bild und aktuellem Stand.'
             if german else
             'The most important projects first, each with a real image and current status.')
    return f'''      <section class="wrap home-projects" id="projekte" tabindex="-1">
        <p class="label">{label}</p>
        <h2>{heading}</h2>
        <p>{intro}</p>
        <div class="home-project-grid">
{chr(10).join(cards)}
        </div>
      </section>'''
