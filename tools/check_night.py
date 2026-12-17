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
    for path in ['/', '/en/', '/labor/', '/en/lab/', '/404.html']:
        assert page.goto(root + path).ok
        anchors[root + path] = set(page.locator('[id]').evaluate_all('els=>els.map(e=>e.id)'))
        links.update(page.locator('a').evaluate_all('els=>els.map(e=>e.href)'))
        assert page.evaluate('Array.from(document.images).every(i=>i.naturalWidth>0)')
        for width in [320,375,640,741,960,980,1100,1440]:
            page.set_viewport_size(dict(width=width,height=890))
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (width,path)
        if os.getenv('AXE'):
            page.add_script_tag(path=os.environ['AXE'])
            print(path,page.evaluate("async()=> (await axe.run()).violations.map(v=>[v.id,v.nodes[0].target])"))
        if path in ['/', '/en/']:
            assert page.locator('.stack details:visible').count()==6
            page.click('#refresh')
            page.locator('#refresh:enabled').wait_for()
            assert page.locator('#repos a').count()==2
            page.route('https://api.github.com/**', lambda route: route.fulfill(json=[dict(name='Demo', visibility='public', pushed_at='2026-01-01', language='Python'),dict(name='hidden', private=True)] if '/repos?' in route.request.url else []))
            page.click('#refresh')
            page.locator('#refresh:enabled').wait_for()
            assert page.locator('#days span').count()==28
            assert page.locator('#repos a').count()==1
            page.unroute('https://api.github.com/**')
            page.route('https://api.github.com/**', lambda route: route.abort())
            page.click('#all')
            assert page.locator('.stack details:visible').count()==12
            page.fill('#filters input','Phaser')
            assert page.locator('.stack details:visible').count()==1
            page.fill('#filters input','')
            page.select_option('select','2')
            assert page.locator('.stack details:visible').count()==1
            page.click('#steps button:last-child')
            assert page.is_visible('#step4')
            page.fill('#command','magic')
            page.press('#command','Enter')
            assert page.is_visible('#log img')
            page.set_viewport_size(dict(width=375,height=800))
            page.click('#menu-toggle')
            assert page.is_visible('nav')
            page.keyboard.press('Escape')
            assert not page.is_visible('nav')
        elif 'lab' in path:
            for name in ['physics','sync','network','tests','game']:
                page.click('#'+name+' .run')
            page.select_option('#tests select','+')
            page.click('#tests .run')
            assert '3/3' in page.inner_text('#tests output')
            for _ in range(5):
                page.locator('.arena button',has_text='★').click()
            assert '5 / 5' in page.inner_text('#game output')
            page.locator('#network output', has_text='pong').wait_for()
            assert 'pong' in page.inner_text('#network output')
            assert '85%' in page.inner_text('#sync output')
    for href in links:
        if href.startswith(root):
            key, _, anchor = href.partition('#')
            assert key in anchors and (not anchor or anchor in anchors[key]), href
    assert not errors, errors
    print('PASS: layout, navigation, images, internal links, search, workflow, shell and lab')
