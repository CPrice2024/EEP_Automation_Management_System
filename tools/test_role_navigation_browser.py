"""Check role navigation against a local build using synthetic HTTP responses."""
import os
import ssl
import subprocess
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    root = Path(__file__).resolve().parents[1]
    build = Path(os.environ.get('EEP_BROWSER_FRONTEND', root / 'frontend' / 'dist')).resolve()
    chrome = Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe')
    openssl = Path(r'C:\Program Files\Git\usr\bin\openssl.exe')
    if not (build / 'index.html').is_file() or not chrome.is_file() or not openssl.is_file():
        raise RuntimeError('A frontend build, Chrome and OpenSSL are required')
    with tempfile.TemporaryDirectory(prefix='eep-role-test-') as tmp:
        cert, key = Path(tmp) / 'cert.pem', Path(tmp) / 'key.pem'
        subprocess.run([str(openssl), 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                        '-keyout', str(key), '-out', str(cert), '-days', '1',
                        '-subj', '/CN=127.0.0.1', '-addext', 'subjectAltName=IP:127.0.0.1'],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        class QuietHandler(SimpleHTTPRequestHandler):
            def log_message(self, *args):
                pass
        server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(build)))
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        server.socket = context.wrap_socket(server.socket, server_side=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=str(chrome), headless=True)
                for role in ('ADMIN', 'IT_SUPPORT'):
                    viewport = {'width': 390, 'height': 844} if role == 'IT_SUPPORT' else {'width': 1280, 'height': 800}
                    browser_context = browser.new_context(ignore_https_errors=True, viewport=viewport)
                    page = browser_context.new_page()
                    page.on('pageerror', lambda error: print('Browser error:', error, flush=True))
                    page.route('**/auth/local/session', lambda route: route.fulfill(json={
                        'user_id': 'synthetic', 'role': role, 'csrf_token': 'synthetic'}))
                    page.route('**/auth/local/logout', lambda route: route.fulfill(json={'status': 'signed_out'}))
                    page.route('**/api/**', lambda route: route.fulfill(json=(
                        {'sample_only': True, 'persistent': True} if route.request.url.endswith('/assignment-status')
                        else {'items': [], 'total': 0, 'limit': 100, 'offset': 0})))
                    page.route('**/api/secure-dispatch/assets?*', lambda route: route.fulfill(json={'total': 2, 'items': [{'id': 'a', 'substation': 'Station A', 'asset_code': 'A', 'latitude': 9.0, 'longitude': 38.7, 'status': 'UNVERIFIED'}, {'id': 'b', 'substation': 'Station B', 'asset_code': 'B', 'latitude': 9.1, 'longitude': 38.8, 'status': 'UNVERIFIED'}]}))
                    page.route('https://router.example.test/**', lambda route: route.fulfill(json={'code': 'Ok', 'routes': [{'distance': 12000, 'duration': 1800, 'geometry': {'coordinates': [[38.7, 9.0], [38.8, 9.1]]}}]}))
                    page.goto(f'https://127.0.0.1:{server.server_port}/', wait_until='domcontentloaded')
                    nav = page.get_by_role('navigation', name='Workspace pages')
                    nav.get_by_role('link', name='Overview', exact=True).wait_for()
                    trigger = page.get_by_role('button', name='Open substation diagram')
                    trigger.click()
                    dialog = page.get_by_role('dialog', name='Substation diagram')
                    component = dialog.get_by_role('button', name='Power transformer')
                    component.hover()
                    dialog.get_by_text('Changes voltage levels between parts of the power network.').wait_for(state='visible')
                    component.click()
                    dialog.get_by_text('Power transformer', exact=True).last.wait_for()
                    page.keyboard.press('Escape')
                    dialog.wait_for(state='hidden')
                    if not trigger.evaluate('(element) => document.activeElement === element'):
                        raise AssertionError(f'Focus not restored for {role}')
                    if role == 'ADMIN':
                        nav.get_by_role('link', name='GIS Operations Map', exact=True).click()
                        page.get_by_role('heading', name='GIS Operations Map').wait_for()
                        page.get_by_role('button', name='Road route').click()
                        planner = page.get_by_role('region', name='Road route planner')
                        planner.get_by_label('Starting location').wait_for()
                        planner.get_by_role('button', name='Show route').wait_for()
                        if os.environ.get('EEP_TEST_ROUTER') == '1':
                            planner.get_by_label('Starting location').select_option('a')
                            planner.get_by_label('Destination').select_option('b')
                            planner.get_by_role('button', name='Show route').click()
                            planner.get_by_text('12.0 km').wait_for()
                            planner.get_by_text('Estimated drive: 30 min').wait_for()
                            planner.get_by_role('button', name='Clear', exact=True).click()
                            planner.get_by_text('12.0 km').wait_for(state='hidden')
                        else:
                            planner.get_by_text('Road routing is unavailable.', exact=False).wait_for()
                        basemap = page.get_by_label('Basemap')
                        if basemap.input_value() != 'dark':
                            raise AssertionError('Dark basemap is not selected by default')
                        basemap.select_option('gray')
                        basemap.select_option('dark')
                    admin = nav.get_by_role('link', name='IT Support management', exact=True)
                    if admin.count() != (1 if role == 'ADMIN' else 0):
                        raise AssertionError(f'Incorrect administration link for {role}')
                    page.get_by_role('link', name='Field operations', exact=True).click()
                    page.get_by_role('link', name='Surveyor registry', exact=True).wait_for()
                    page.get_by_role('link', name='Surveyor dispatch', exact=True).wait_for()
                    page.evaluate("window.location.hash = '#administration'")
                    if role == 'ADMIN':
                        page.get_by_role('heading', name='Administration', exact=True).wait_for()
                    else:
                        page.get_by_role('heading', name='Operations overview', exact=True).wait_for()
                        if page.get_by_role('heading', name='Administration', exact=True).count():
                            raise AssertionError('Support account opened administration')
                    nav.get_by_role('link', name='Profile', exact=True).click()
                    page.get_by_role('heading', name='Profile', exact=True).wait_for()
                    page.get_by_text('Administrator' if role == 'ADMIN' else 'IT Support', exact=True).first.wait_for()
                    page.get_by_label('Current password').fill('synthetic current password')
                    page.get_by_label('New password', exact=True).fill('synthetic password one')
                    page.get_by_label('Confirm new password').fill('synthetic password two')
                    page.get_by_role('button', name='Change password').click()
                    page.get_by_text('New passwords do not match.').wait_for()
                    page.get_by_role('button', name='Switch to night mode').click()
                    signout = page.locator('aside').get_by_role('button', name='Sign out', exact=True)
                    signout.wait_for(state='visible')
                    signout.click()
                    page.get_by_role('heading', name='Sign in', exact=True).wait_for()
                    browser_context.close()
                browser.close()
            print('Role navigation passed for administrator and IT Support; API responses were simulated.')
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == '__main__':
    main()
