#!/usr/bin/env python3
"""Shared schema.org nodes for the public portfolio pages.

Only documented facts are included: the organisation name and URL, the
developer, the website version and the six statistics confirmed by Faltora.
"""
from __future__ import annotations

from site_content import feature_list, load_statistics, load_versions, portfolio_version

BASE = 'https://agutroil.github.io'


def organization() -> dict:
    return {
        '@type': 'Organization',
        '@id': BASE + '/#organization',
        'name': 'Agutroil',
        'url': BASE + '/',
        'founder': {'@id': BASE + '/#person'},
    }


def person() -> dict:
    return {
        '@type': 'Person',
        '@id': BASE + '/#person',
        'name': 'Anton Deister',
        'alternateName': 'Agutroil',
        'url': BASE + '/',
    }


def website(locale: str | None = None) -> dict:
    languages = [locale] if locale else ['de', 'en']
    return {
        '@type': 'WebSite',
        '@id': BASE + '/#website',
        'name': 'Agutroil',
        'alternateName': 'Anton Deister',
        'url': BASE + '/',
        'version': portfolio_version(),
        'inLanguage': languages,
        'author': {'@id': BASE + '/#person'},
        'publisher': {'@id': BASE + '/#organization'},
    }


def faltora_properties(locale: str) -> list[dict]:
    return [
        {'@type': 'PropertyValue', 'name': item[locale], 'value': item['value']}
        for item in load_statistics()['statistics']
    ]


def faltora_application(locale: str, description: str, *, version: str | None = None,
                        page_url: str | None = None, release_notes: str | None = None,
                        node_id: str | None = None, date_modified: str | None = None,
                        operating_system: str | None = None) -> dict:
    app = {
        '@type': 'SoftwareApplication',
        '@id': node_id or (BASE + '/#faltora'),
        'name': 'Faltora',
        'applicationCategory': 'Content Management System',
        'description': description,
        'url': page_url or 'https://github.com/Agutroil/Faltora-Releases/',
        'author': {'@id': BASE + '/#person'},
        'publisher': {'@id': BASE + '/#organization'},
        'softwareVersion': version or load_versions()['startingPoint'],
        'featureList': feature_list(locale),
        'additionalProperty': faltora_properties(locale),
        'creativeWorkStatus': 'Prototype',
        'inLanguage': ['de', 'en'],
        'isAccessibleForFree': True,
    }
    if release_notes:
        app['releaseNotes'] = release_notes
    if date_modified:
        app['dateModified'] = date_modified
    if operating_system:
        app['operatingSystem'] = operating_system
    return app
