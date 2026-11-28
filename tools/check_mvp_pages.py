"""Local headless browser walkthrough with a new synthetic Atlas namespace.

Requires Playwright separately installed and an existing Chrome executable.
The synthetic namespace is retained. No existing data or server is modified.
"""
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

from dotenv import dotenv_values
from fastapi.staticfiles import StaticFiles
from playwright.sync_api import sync_playwright
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from atlas_client import open_atlas
from atlas_preview_http import create_atlas_test_app
from atlas_test_launcher import NamespacedStore, initialize_sample


def main():
    root = Path(__file__).resolve().parents[1]
    chrome = Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe')
    openssl = Path(r'C:\Program Files\Git\usr\bin\openssl.exe')
    frontend = Path(os.environ.get('EEP_BROWSER_FRONTEND', root / 'frontend' / 'dist'))
    screenshots = root / 'docs' / 'pitch_screenshots' / ('rehearsal_' + uuid4().hex[:12])
    client = server = thread = None
    step = 'configuration'
    issues = []
    try:
        if not chrome.is_file() or not openssl.is_file() or not (frontend / 'index.html').is_file():
            raise RuntimeError('Browser prerequisites missing')
        settings = dotenv_values(root / 'backend' / '.env')
        if settings.get('EEP_ATLAS_DATABASE') != 'eep_sems_mvp_test':
            raise RuntimeError('Dedicated test database required')
        client, database = open_atlas(environ=settings)
        store = NamespacedStore(database, 'browser_' + uuid4().hex[:12])
        initialize_sample(database, store, 'synthetic admin password')
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            port = listener.getsockname()[1]
        origin = f'https://127.0.0.1:{port}'
        app = create_atlas_test_app(client, store, origin=origin, sample_no_account_limit=True, sample_dispatch=True)
        app.mount('/', StaticFiles(directory=frontend, html=True), name='frontend')
        with tempfile.TemporaryDirectory(prefix='eep-browser-cert-') as tmp:
            cert, key = Path(tmp) / 'cert.pem', Path(tmp) / 'key.pem'
            subprocess.run([str(openssl), 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                '-keyout', str(key), '-out', str(cert), '-days', '1', '-subj', '/CN=127.0.0.1',
                '-addext', 'subjectAltName=IP:127.0.0.1'], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            config = uvicorn.Config(app, host='127.0.0.1', port=port, ssl_certfile=str(cert), ssl_keyfile=str(key),
                                    proxy_headers=False, access_log=False, log_level='critical', timeout_graceful_shutdown=2)
            server = uvicorn.Server(config)
            thread = threading.Thread(target=server.run, daemon=True)
            thread.start()
            for _ in range(100):
                if server.started:
                    break
                if not thread.is_alive():
                    raise RuntimeError('Test server stopped')
                time.sleep(0.1)
            if not server.started:
                raise RuntimeError('Test server did not start')
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=str(chrome), headless=True)
                context = browser.new_context(ignore_https_errors=True, viewport={'width': 1280, 'height': 800})
                page = context.new_page()
                page.set_default_timeout(25000)
                failures = []
                page.on('response', lambda response: failures.append((response.status, response.url.split(origin)[-1].split('?')[0]))
                        if response.status >= 400 and response.url.startswith(origin + '/api/') else None)

                def review_pages(role):
                    labels = [('Overview', None), ('Assets', None), ('Submissions', None), ('QC status', None),
                              ('Map', None), ('Other modules', None), ('Cases', None), ('All cases', None),
                              ('QC case queue', None), ('Field operations', None), ('Surveyor registry', None),
                              ('Surveyor activity' if role == 'ADMIN' else 'Tasks', None),
                              ('Response monitoring', None), ('Surveyor dispatch', None),
                              ('Workspace report', None), ('Account security', None)]
                    if role == 'ADMIN':
                        labels.append(('IT Support management', None))
                    for label, _ in labels:
                        failures.clear()
                        page.get_by_role('link', name=label, exact=True).click()
                        page.wait_for_timeout(1600)
                        errors = page.locator('[role=alert]:visible').all_text_contents()
                        if failures or errors:
                            issues.append((role, label, list(failures), errors))
                            print('ISSUE', role, label, list(failures), errors, flush=True)
                        else:
                            print('CHECKED', role, label, flush=True)

                step = 'administrator sign-in'
                page.goto(origin, wait_until='domcontentloaded')
                page.get_by_label('Username or email').fill('admin')
                page.get_by_label('Password', exact=True).fill('synthetic admin password')
                page.get_by_role('button', name='Sign in', exact=True).click()
                page.get_by_role('link', name='IT Support management').wait_for()
                step = 'administrator relationship access'
                response = page.request.get(origin + '/api/secure-dispatch/asset-relationships')
                if response.status != 200 or response.json()['total'] != 1:
                    raise RuntimeError('Synthetic administrator relationship check failed')
                screenshots.mkdir(parents=True, exist_ok=False)
                page.get_by_text('Scoped operations', exact=True).wait_for()
                page.screenshot(path=str(screenshots / '01-admin-overview.png'), full_page=True)
                step = 'account creation'
                page.get_by_role('link', name='IT Support management').click()
                page.get_by_label('Email address').fill('support@example.test')
                page.get_by_role('button', name='Create account').click()
                credentials = page.locator('.stage2-code').filter(has_text='IT Support sign-in details')
                credentials.wait_for()
                support_password = credentials.locator('code').inner_text()
                page.get_by_text('support@example.test', exact=True).first.wait_for()
                credentials.get_by_role('button', name='Close').click()
                page.screenshot(path=str(screenshots / '02-admin-support-accounts.png'), full_page=True)
                step = 'scope assignment'
                try:
                    step = 'scope selection'
                    page.get_by_label('Scope', exact=True).select_option(label='TEAM: Sample team')
                    step = 'support selection'
                    page.get_by_label('IT Support account', exact=True).select_option(label='support@example.test')
                except Exception as error:
                    print('Scope dropdown diagnostics:', page.locator('.stage2-mapping select').evaluate_all(
                        "nodes => nodes.map(node => Array.from(node.options).map(option => option.text))"), flush=True)
                    print('Visible errors:', page.locator('[role=alert]').all_text_contents(), flush=True)
                    print('Selection diagnostic:', str(error).splitlines()[0:4], flush=True)
                    raise
                step = 'scope submission'
                page.get_by_role('button', name='Assign scope').click()
                page.get_by_text('Scope link added.').wait_for()
                step = 'administrator page review'
                review_pages('ADMIN')
                step = 'support sign-in'
                page.get_by_role('button', name='Sign out').click()
                page.get_by_label('Username or email').fill('support@example.test')
                page.get_by_label('Password', exact=True).fill(support_password)
                page.get_by_role('button', name='Sign in', exact=True).click()
                page.get_by_role('link', name='Field operations', exact=True).click()
                page.get_by_role('link', name='Surveyor registry', exact=True).wait_for()
                step = 'support page review'
                review_pages('IT_SUPPORT')
                step = 'support relationship access'
                response = page.request.get(origin + '/api/secure-dispatch/asset-relationships')
                if response.status != 200 or response.json()['total'] != 1:
                    raise RuntimeError('Synthetic support relationship check failed')
                step = 'surveyor registration'
                page.get_by_role('link', name='Field operations', exact=True).click()
                page.get_by_role('link', name='Surveyor registry').click()
                page.get_by_label('Name', exact=True).fill('Synthetic reviewer')
                page.get_by_label('Phone number').fill('+251911234567')
                page.get_by_label('Team or region').select_option(label='TEAM: Sample team')
                page.get_by_role('button', name='Register sample surveyor').click()
                page.get_by_text('Sample surveyor registered.').wait_for()
                page.screenshot(path=str(screenshots / '03-support-surveyors.png'), full_page=True)
                step = 'assignment navigation'
                page.get_by_role('link', name='Surveyor dispatch').click()
                step = 'assignment case selection'
                try:
                    page.get_by_label('Open case').select_option(label='Sample open case')
                except Exception as selection_error:
                    print('Selection diagnostic:', str(selection_error).splitlines()[:5])
                    print('Visible alerts:', page.locator('[role=alert]').all_text_contents())
                    print('Dispatch summary:', page.locator('.stage2-dispatch-summary').all_text_contents())
                    print('Case options:', page.get_by_label('Open case').locator('option').all_text_contents())
                    page.screenshot(path=str(screenshots / 'assignment-failure.png'), full_page=True)
                    raise
                step = 'assignment surveyor selection'
                page.get_by_label('Active surveyor').select_option(label='Synthetic reviewer')
                page.get_by_label('Deadline').fill((datetime.now() + timedelta(days=1)).strftime('%Y-%m-%dT%H:%M'))
                page.screenshot(path=str(screenshots / '04-support-dispatch.png'), full_page=True)
                step = 'assignment submission'
                page.get_by_role('button', name='Assign sample task').click()
                page.get_by_text('Sample task assigned.').wait_for()
                step = 'task progress'
                case = store.cases.find_one({'title': 'Sample open case'})
                page.get_by_role('link', name='Tasks', exact=True).click()
                task = page.locator('li').filter(has_text=case['case_id'])
                task.get_by_role('button', name='Record action').click()
                page.get_by_text('ACKNOWLEDGED', exact=True).first.wait_for()
                page.screenshot(path=str(screenshots / '05-support-task-progress.png'), full_page=True)
                step = 'mobile layout'
                page.set_viewport_size({'width': 390, 'height': 844})
                if page.evaluate('document.documentElement.scrollWidth > window.innerWidth'):
                    print('Overflow elements:', page.evaluate("""() => [...document.querySelectorAll('body *')]
                      .filter(e => { const r=e.getBoundingClientRect(); return r.width && (r.right > innerWidth + 1 || r.left < -1) && getComputedStyle(e).position !== 'absolute' })
                      .slice(0, 15).map(e => ({tag:e.tagName, cls:e.className && typeof e.className === 'string' ? e.className : '', width:Math.round(e.getBoundingClientRect().width), right:Math.round(e.getBoundingClientRect().right)}))"""), flush=True)
                    raise RuntimeError('Horizontal overflow')
                context.close()
                browser.close()
            step = 'test server shutdown'
            server.should_exit = True
            thread.join(timeout=15)
            if thread.is_alive():
                raise RuntimeError('Test server did not stop')
        print('Browser pitch walkthrough: administrator, IT Support, scope, surveyor, assignment and task progress passed.')
        print('Sample screenshots saved to', screenshots.relative_to(root))
        print('A new synthetic Atlas test namespace was retained in eep_sems_mvp_test.')
        print('Page issues:', len(issues))
    except Exception as error:
        print('Browser pitch walkthrough failed at', step + ':', type(error).__name__)
        if step.startswith('assignment'):
            print('Assignment diagnostic:', str(error).splitlines()[:5])
            try:
                print('Visible alerts:', page.locator('[role=alert]').all_text_contents())
                print('Dispatch summary:', page.locator('.stage2-dispatch-summary').all_text_contents())
                print('Case options:', page.get_by_label('Open case').locator('option').all_text_contents())
                page.screenshot(path=str(screenshots / 'assignment-failure.png'), full_page=True)
            except Exception:
                print('Could not collect page diagnostics.')
        if step == 'mobile layout':
            print('Mobile diagnostic:', str(error).splitlines()[0])
        return 1
    finally:
        if server is not None:
            server.should_exit = True
        if thread is not None:
            thread.join(timeout=15)
        if client is not None:
            client.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
