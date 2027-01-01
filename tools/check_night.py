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
    for path in ['/', '/en/', '/404.html']:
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
                    assert not panel.locator('.project-body').is_visible(), (path, section)
            page.click('#menu-toggle')
            assert page.is_visible('nav')
            page.keyboard.press('Escape')
            assert not page.is_visible('nav')
    for href in links:
        if href.startswith(root):
            if '/assets/faltora-studio/' in href:
                assert href.startswith(root + '/assets/faltora-studio/1.27.0/')
                assert page.request.get(href).ok
                continue
            key, _, anchor = href.partition('#')
            assert key in anchors and (not anchor or anchor in anchors[key]), href
    assert not errors, errors
    print('PASS: layout, navigation, images, internal links, search, workflow and technology overview')
