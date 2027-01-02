"""Run from repository root with the static site served at 127.0.0.1:8112."""
import os
import json
from playwright.sync_api import sync_playwright

from build_news import news_paths
from build_changelog import changelog_paths
from build_projects import projects_feed_preview_url, projects_paths
from site_content import changelog_feed_preview_url, feed_preview_url


root = 'http://127.0.0.1:8112'
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv('TEST_CHROME'))
    page = browser.new_page(reduced_motion='reduce')
    page.set_default_timeout(3500)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.route('https://api.github.com/**', lambda route: route.abort())
    anchors = {}
    links = set()
    legal = {
        '/': ['/impressum.html', '/datenschutz.html'],
        '/en/': ['/legal-notice.html', '/privacy.html'],
    }
    homes = {url: home for home, pages in legal.items() for url in pages}
    preview_paths = [feed_preview_url('de'), feed_preview_url('en'),
                     changelog_feed_preview_url('de'), changelog_feed_preview_url('en'),
                     projects_feed_preview_url('de'), projects_feed_preview_url('en')]
    for path in ['/', '/en/', '/404.html', '/suche/', '/en/search/', *homes, *preview_paths,
                 *news_paths(), *changelog_paths(), *projects_paths()]:
        assert page.goto(root + path).ok
        anchors[root + path] = set(page.locator('[id]').evaluate_all('els=>els.map(e=>e.id)'))
        links.update(page.locator('a').evaluate_all('els=>els.map(e=>e.href)'))
        assert page.evaluate("Array.from(document.images).every(i => (i.complete && i.naturalWidth > 0) || (!i.complete && i.loading === 'lazy'))")
        sizes = [(320,568),(360,800),(390,844),(430,932),(568,320),(640,360),
                 (740,412),(741,960),(768,1024),(844,390),(960,600),(961,640),
                 (1024,768),(1100,820),(1440,900),(1920,1080),(2560,1440)]
        for width,height in sizes:
            page.set_viewport_size(dict(width=width,height=height))
            page.wait_for_function('() => document.documentElement.scrollWidth <= innerWidth', timeout=1500)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (width,path)
        if os.getenv('AXE'):
            page.add_script_tag(path=os.environ['AXE'])
            print(path,page.evaluate("async()=> (await axe.run()).violations.map(v=>[v.id,v.nodes[0].target])"))
        if path in homes:
            assert page.locator('header a[href="' + homes[path] + '"]').count() >= 1
            assert 'noindex' in page.locator('meta[name="robots"]').get_attribute('content')
            assert page.locator('address[data-nosnippet]').count() == 1
        if path in legal or path in homes:
            for dest in legal[homes.get(path, path)]:
                assert page.locator(f'footer a[href$="{dest[1:]}"]').count() == 1
            for dest in homes:
                assert page.locator(f'a[href$="{dest[1:]}"]:not(footer a)').count() == 0
            assert page.locator('a[href^="mailto:"]').count() >= 1
        if path in ('/impressum.html', '/datenschutz.html', '/legal-notice.html', '/privacy.html'):
            pixel = page.evaluate("""() => {
                const img = document.querySelector('header .brand img');
                const canvas = document.createElement('canvas');
                canvas.width = canvas.height = 1;
                const ctx = canvas.getContext('2d');
                ctx.imageSmoothingEnabled = false;
                ctx.drawImage(img, 0, 0, 1, 1, 0, 0, 1, 1);
                return {src: img.currentSrc, pixel: Array.from(ctx.getImageData(0, 0, 1, 1).data)};
            }""")
            assert pixel['src'].endswith('assets/tux-sitzend.webp'), (path, pixel)
            assert pixel['pixel'] == [0, 0, 0, 0], (path, pixel)
        if path in ['/', '/en/']:
            graph = json.loads(page.locator('script[type="application/ld+json"]').text_content())['@graph']
            person = next(node for node in graph if node['@type'] == 'Person')
            profile = next(node for node in graph if node['@type'] == 'ProfilePage')
            assert (person['name'], person['alternateName']) == ('Anton Deister', 'Agutroil')
            assert profile['mainEntity']['@id'] == person['@id']
            assert '2007' in page.locator('.bio-copy').inner_text()
            assert profile['mentions']['name'] == 'Faltora'
            assert profile['mentions']['softwareVersion'] in page.locator('#faltora-studio summary').inner_text()
            assert page.locator('nav a[href$="#faq"]').count() == 1
            questions = page.locator('#faq details')
            assert questions.count() == 6
            for question in questions.all():
                question.locator('summary').press('Enter')
                assert question.locator('p').is_visible()
            # Measure open panels and rotated dialogs, not just the collapsed page.
            page.locator('#faltora-studio summary').click()
            page.locator('#faltora-features summary').click()
            page.click('#all')
            for width,height in sizes:
                page.set_viewport_size(dict(width=width,height=height))
                page.wait_for_function('() => document.documentElement.scrollWidth <= innerWidth', timeout=1500)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (width,path)
                assert page.evaluate("""() => [...document.querySelectorAll(
                    'summary, .studio-gallery img, .focus details, .stack details, #steps button, #filters'
                )].every(el => el.scrollWidth <= el.clientWidth + 2)"""), (path,width)
            page.locator('.studio-gallery a').first.click()
            for width,height in sizes:
                page.set_viewport_size(dict(width=width,height=height))
                page.wait_for_function("""() => {
                    const d = document.querySelector('dialog[open]');
                    if (!d) return false;
                    const s = d.querySelector('.viewer-stage').getBoundingClientRect();
                    return s.width <= innerWidth && s.height <= innerHeight;
                }""", timeout=1500)
                assert page.evaluate("""() => {
                    const d = document.querySelector('dialog[open]');
                    const controls = [...d.querySelectorAll('button')];
                    const stage = d.querySelector('.viewer-stage').getBoundingClientRect();
                    return stage.width > 200 && stage.height > 150 && controls.every(b => {
                        const r = b.getBoundingClientRect();
                        return r.width >= 44 && r.height >= 44 && r.left >= 0 &&
                            r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight &&
                            b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2));
                    });
                }"""), (path,width,height)
            page.keyboard.press('Escape')
            page.locator('.studio-viewer').wait_for(state='hidden')
            page.locator('#faltora-studio summary').click()
            page.locator('#faltora-features summary').click()
            page.click('#all')
            page.set_viewport_size(dict(width=1440,height=900))
            assert page.locator('.stack details:visible').count()==12
            assert page.locator('#terminal,#github,#repos,a[href*="/lab"]').count()==0
            assert page.locator('.stack li').count() >= 120
            page.click('#all')
            assert page.locator('.stack details[open]').count()==12
            page.click('#all')
            assert page.locator('.stack details[open]').count()==0
            page.fill('#filters input','Phaser')
            assert page.locator('.stack details:visible').count()==1
            page.fill('#filters input','')
            page.select_option('select','2')
            assert page.locator('.stack details:visible').count()==1
            page.click('#steps button:last-child')
            assert page.is_visible('#step4')
            recommendations = page.locator('#arbeitsweise .recommendation a')
            expected_links = [
                'https://freebuff.com/',
                'https://chatgpt.com/',
            ]
            for mobile in (False, True):
                if mobile:
                    page.set_viewport_size(dict(width=375, height=800))
                assert recommendations.count() == len(expected_links), path
                for index, href in enumerate(expected_links):
                    link = recommendations.nth(index)
                    assert link.get_attribute('href') == href, (path, href)
                    assert link.is_visible(), (path, href, mobile)
                for section in ('studio', 'features'):
                    panel = page.locator('#faltora-' + section)
                    toggle = panel.locator('summary')
                    toggle.press('Enter')
                    assert panel.locator('.project-body').is_visible(), (path, section)
                    if section == 'studio':
                        items = panel.locator('.studio-gallery a')
                        assert items.count() == 9
                        locale = 'en' if path == '/en/' else 'de'
                        for number, item in enumerate(items.all(), 1):
                            expected = f'/assets/faltora-studio/1.28.1/{locale}/{number:02d}-'
                            assert item.get_attribute('href').startswith(expected)
                            assert item.locator('img').get_attribute('src') == item.get_attribute('href')
                        modal = page.locator('.studio-viewer')
                        for i in range(9):
                            items.nth(i).click()
                            assert modal.is_visible()
                            assert modal.locator('img').evaluate('el => el.src') == items.nth(i).evaluate('a => a.href')
                            if i == 0:
                                page.keyboard.press('ArrowLeft')
                                assert '9 / 9' in modal.locator('strong').inner_text()
                                page.keyboard.press('ArrowRight')
                                modal.locator('[data-action=in]').click()
                                assert modal.locator('[data-action=reset]').inner_text() == '140%'
                                modal.locator('[data-action=reset]').click()
                                modal.locator('[data-action=full]').click()
                                page.wait_for_function("document.fullscreenElement || document.querySelector('.studio-viewer.wide')")
                                modal.locator('[data-action=full]').click()
                                page.wait_for_function("!document.fullscreenElement && !document.querySelector('.studio-viewer.wide')")
                            if i % 2:
                                page.keyboard.press('Escape')
                            else:
                                modal.locator('[data-action=close]').click()
                            modal.wait_for(state='hidden')
                            assert items.nth(i).evaluate('a => document.activeElement === a')
                    toggle.press('Enter')
                    panel.locator('.project-body').wait_for(state='hidden')
                    assert not panel.locator('.project-body').is_visible(), (path, section)
            page.click('#menu-toggle')
            assert page.is_visible('nav')
            page.keyboard.press('Escape')
            assert not page.is_visible('nav')
    for href in links:
        if href.startswith(root):
            if '/assets/faltora-studio/' in href:
                assert href.startswith(tuple(root + '/assets/faltora-studio/1.28.1/' + lang + '/' for lang in ('de', 'en')))
                assert page.request.get(href).ok
                continue
            if href.split('#', 1)[0].endswith('.xml'):
                assert page.request.get(href.split('#', 1)[0]).ok
                continue
            key, _, anchor = href.partition('#')
            assert key in anchors and (not anchor or anchor in anchors[key]), href
    # Exercise touch input at phone width, including multi-touch zoom and drag.
    phone = browser.new_page(viewport=dict(width=390, height=844), has_touch=True,
                             is_mobile=True, reduced_motion='reduce')
    phone.goto(root + '/')
    phone.locator('#faltora-studio summary').tap()
    phone.locator('.studio-gallery a').first.tap()
    touch = phone.context.new_cdp_session(phone)
    def gesture(kind, points):
        touch.send('Input.dispatchTouchEvent', dict(type=kind, touchPoints=[
            dict(x=x, y=y, id=i) for i, (x, y) in enumerate(points)]))
    gesture('touchStart', [(290, 420)])
    gesture('touchMove', [(90, 420)])
    gesture('touchEnd', [])
    phone.wait_for_function("document.querySelector('#studio-caption').textContent.includes('2 / 9')")
    gesture('touchStart', [(150, 420), (240, 420)])
    gesture('touchMove', [(105, 420), (285, 420)])
    gesture('touchEnd', [])
    phone.wait_for_function("document.querySelector('[data-action=reset]').textContent !== '100%'")
    before = phone.locator('.viewer-stage img').bounding_box()['x']
    gesture('touchStart', [(150, 420)])
    gesture('touchMove', [(210, 420)])
    gesture('touchEnd', [])
    assert phone.locator('.viewer-stage img').bounding_box()['x'] > before
    assert phone.evaluate("document.documentElement.scrollWidth <= innerWidth")
    phone.locator('[data-action=close]').tap()
    phone.locator('.studio-viewer').wait_for(state='hidden')
    phone.close()
    assert not errors, errors
    print('PASS: layout, navigation, images, internal links, search, workflow and technology overview')
