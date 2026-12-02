"""Exercise the actual generated dashboard using Chromium."""
from pathlib import Path
from threading import Thread
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright,expect

def main():
 server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory='docs'))
 Thread(target=server.serve_forever,daemon=True).start()
 artifacts=Path('artifacts');artifacts.mkdir(exist_ok=True)
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch()
   for width,height,label in [(1440,1000,'desktop'),(390,844,'mobile')]:
    page=browser.new_page(viewport={'width':width,'height':height},color_scheme='light',accept_downloads=True)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.route('https://fonts.googleapis.com/**',lambda route:route.abort())
    page.goto(f'http://127.0.0.1:{server.server_port}/')
    expect(page.locator('#quality')).to_have_text('✓ Reconciled')
    expect(page.locator('#kpis .card')).to_have_count(4)
    for theme in ('light','dark'):
     if theme=='dark':page.locator('#theme').click()
     expect(page.locator('html')).to_have_attribute('data-theme',theme)
     assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
     page.screenshot(path=str(artifacts/f'{label}-{theme}.png'),full_page=True)
    page.locator('#range').select_option('full')
    expect(page.locator('#kpis')).to_contain_text('426')
    page.locator('#brand').select_option('NOVA')
    assert '426' not in page.locator('#kpis .card').nth(2).inner_text()
    page.locator('#reset').click()
    page.locator('#range').select_option('full')
    page.locator('nav a[href="#invoices"]').click()
    page.locator('#search').fill('INV-00001')
    expect(page.locator('#invoice-results tbody tr')).to_have_count(1)
    expect(page.locator('#invoice-results tbody')).to_contain_text('INV-00001')
    with page.expect_download() as download:page.locator('#export-invoices').click()
    assert download.value.suggested_filename=='finance-invoices.csv'
    text=Path(download.value.path()).read_text()
    assert 'INV-00001' in text and 'INV-00002' not in text
    page.locator('#search').fill('')
    page.locator('#status').select_option('PAID')
    expect(page.locator('#invoice-results tbody tr').first).to_contain_text('PAID')
    for route,title in [('suppliers','Supplier intelligence'),('purchase','Purchase order controls'),('budgets','Budget vs actual'),('quality','Data quality'),('guide','Metric guide')]:
     page.locator(f'nav a[href="#{route}"]').click()
     expect(page.locator('#title')).to_have_text(title)
     assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
     if route=='quality':expect(page.locator('.check-row .ok')).to_have_count(8)
     if route=='budgets':page.screenshot(path=str(artifacts/f'{label}-budgets.png'),full_page=True)
    assert not errors,errors
    page.close()
   browser.close()
 finally:server.shutdown()
if __name__=='__main__':main()
