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
                    browser_context = browser.new_context(ignore_https_errors=True, viewport={'width': 1280, 'height': 800})
                    page = browser_context.new_page()
                    page.route('**/auth/local/session', lambda route: route.fulfill(json={
                        'user_id': 'synthetic', 'role': role, 'csrf_token': 'synthetic'}))
                    page.route('**/api/**', lambda route: route.fulfill(json=(
                        {'sample_only': True, 'persistent': True} if route.request.url.endswith('/assignment-status')
                        else {'items': [], 'total': 0, 'limit': 100, 'offset': 0})))
                    page.goto(f'https://127.0.0.1:{server.server_port}/', wait_until='domcontentloaded')
                    nav = page.get_by_role('navigation', name='Workspace pages')
                    nav.get_by_role('link', name='Overview', exact=True).wait_for()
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
                    browser_context.close()
                browser.close()
            print('Role navigation passed for administrator and IT Support; API responses were simulated.')
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == '__main__':
    main()
