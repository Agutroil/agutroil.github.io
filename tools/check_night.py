"""Run from repository root with the static site served at 127.0.0.1:8112."""
import os
from playwright.sync_api import sync_playwright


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
    for path in ['/', '/en/', '/404.html', '/projekte/', '/en/projects/',
                 '/projekte/autoabenteuer/', '/en/projects/autoabenteuer/']:
        assert page.goto(root + path).ok
        anchors[root + path] = set(page.locator('[id]').evaluate_all('els=>els.map(e=>e.id)'))
        links.update(page.locator('a').evaluate_all('els=>els.map(e=>e.href)'))
        assert page.evaluate('Array.from(document.querySelectorAll("img[src]")).every(i=>i.naturalWidth>0)')
        for width in [320,375,640,741,960,980,1100,1440]:
            page.set_viewport_size(dict(width=width,height=890))
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (width,path)
        detail = path.endswith('/autoabenteuer/')
        assert page.locator('img[src*="sonnental-banner"]').count() == int(detail)
        if detail:
            page.click('.db-gallery a:first-child')
            page.keyboard.press('ArrowRight')
            assert page.locator('dialog img').get_attribute('src').endswith('01_vehicle_closeup_after.webp')
            page.keyboard.press('Escape')
            assert not page.is_visible('dialog')
        if os.getenv('AXE'):
            page.add_script_tag(path=os.environ['AXE'])
            print(path,page.evaluate("async()=> (await axe.run()).violations.map(v=>[v.id,v.nodes[0].target])"))
        if path in ['/', '/en/']:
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
            page.set_viewport_size(dict(width=375,height=800))
            page.click('#menu-toggle')
            assert page.is_visible('nav')
            page.keyboard.press('Escape')
            assert not page.is_visible('nav')
    for href in links:
        if href.startswith(root):
            key, _, anchor = href.partition('#')
            if key.endswith(".webp"):
                response = page.request.get(key)
                assert response.ok and response.headers["content-type"] == "image/webp", href
                continue
            assert key in anchors and (not anchor or anchor in anchors[key]), href
    assert not errors, errors
    print('PASS: layout, navigation, images, internal links, search, workflow and technology overview')
