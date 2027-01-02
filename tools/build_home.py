#!/usr/bin/env python3
"""Build the shared homepage hero, project overview cards and statistics strip."""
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
    german = locale == 'de'
    versions = load_versions()
    current_version = versions['startingPoint']
    projects = load_projects()['projects']
    src = '/assets/anton-deister-profile.webp'
    width, height = image_size(ROOT / src.lstrip('/'))
    alt = 'Porträt von Anton Deister' if german else 'Portrait of Anton Deister'
    label = 'Agutroil · Über mich' if german else 'Agutroil · About me'
    sentence = ('Seit 2007 entwickle ich Websites, Software und Spiele – unter Linux, '
                'auf eigenem PHP-Webhosting und mit Tests vor jeder Freigabe.' if german else
                'Since 2007 I have built websites, software and games – on Linux, '
                'with self-hosted PHP hosting and tests before every release.')
    links = (
        (projects_index_url(locale), 'Projekte ansehen' if german else 'View projects'),
        ('/neuigkeiten/' if german else '/en/news/', 'Neuigkeiten' if german else 'News'),
        ('/suche/' if german else '/en/search/', 'Suche' if german else 'Search'),
    )
    action_links = '\n'.join(
        f'          <a class="{"primary" if index == 0 else "outline"}" href="{href}">{text}</a>'
        for index, (href, text) in enumerate(links)
    )
    caption = ('Anton Deister · Entwickler hinter Agutroil' if german else
               'Anton Deister · developer behind Agutroil')
    sizes = '(max-width: 640px) 180px, 240px'
    return (f'''        <div class="home-hero">
          <div class="home-hero-copy bio-copy">
            <p class="label">{label}</p>
            <h1 id="profil">Anton Deister<span>.</span></h1>
            <p class="home-hero-lead">{sentence}</p>
            <p class="home-hero-actions">
{action_links}
            </p>
            <p class="home-hero-note">Faltora Studio {escape(current_version)} · {'aktueller Prototyp' if german else 'current prototype'}</p>
          </div>
          <div class="home-hero-media">
            {_picture(src, alt, width, height, sizes, eager=True, widths=(320,))}
            <p class="home-hero-caption">{caption}</p>
          </div>
        </div>
        <div class="home-stats">{stats_bar(locale)}</div>''')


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
        cards.append(f'''          <article class="home-project-card">
            <a class="home-project-image" href="{link}" tabindex="-1" aria-hidden="true">
              {_picture(src, alt, width, height, sizes)}
            </a>
            <div class="home-project-body">
              <p class="home-project-status">{status}</p>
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
