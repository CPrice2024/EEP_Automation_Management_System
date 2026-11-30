"""Restricted Atlas MVP service for an explicitly configured Render deployment.

No database initialization, migration, or production deployment is performed.
"""
import os
import re
from contextlib import asynccontextmanager

import uvicorn

from atlas_client import open_atlas
from atlas_preview_http import create_atlas_hosted_app
from atlas_test_launcher import NamespacedStore


class StartupConfigurationError(ValueError):
    """A safe, predefined startup diagnostic with no configuration values."""


def create_service(settings):
    if settings.get('EEP_ATLAS_DATABASE') != 'eep_sems_mvp_test':
        raise StartupConfigurationError('Set EEP_ATLAS_DATABASE to eep_sems_mvp_test.')
    namespace = settings.get('EEP_ATLAS_NAMESPACE', '')
    if not re.fullmatch(r'[a-z][a-z0-9_]{2,30}', namespace):
        raise StartupConfigurationError('Set EEP_ATLAS_NAMESPACE to the existing MVP namespace.')
    origin = settings.get('EEP_FRONTEND_ORIGIN', '')
    service_host = settings.get('RENDER_EXTERNAL_HOSTNAME', '')
    # Validate the HTTP boundary before opening any database connection.
    proxy_secret = settings.get('EEP_PROXY_SECRET', '')
    if not re.fullmatch(r'[a-f0-9]{64}', proxy_secret):
        raise StartupConfigurationError('Set EEP_PROXY_SECRET to a random 64-character lowercase hexadecimal value.')
    try:
        create_atlas_hosted_app(None, None, origin=origin, service_host=service_host, proxy_secret=proxy_secret)
    except ValueError:
        raise StartupConfigurationError('Check EEP_FRONTEND_ORIGIN and RENDER_EXTERNAL_HOSTNAME.') from None
    try:
        client, database = open_atlas(environ=settings)
    except ValueError:
        raise StartupConfigurationError('Configure exactly one valid Atlas URI in Render Environment settings.') from None
    try:
        store = NamespacedStore(database, namespace)
        if not store.metadata.find_one({'_id': 'bootstrap', 'state': 'ready'}):
            raise StartupConfigurationError('The configured MVP namespace is not initialized or ready.')
        app = create_atlas_hosted_app(client, store, origin=origin, service_host=service_host, proxy_secret=proxy_secret)

        @asynccontextmanager
        async def lifespan(_app):
            worker = None
            try:
                if settings.get('EEP_SURVEY123_SYNC_ENABLED', '').strip() == '1':
                    from survey123_atlas_sync import start_sync_worker
                    worker = start_sync_worker(store.assets, settings)
                yield
            finally:
                if worker:
                    worker[0].set()
                    worker[1].join(timeout=45)
                client.close()

        app.router.lifespan_context = lifespan
        return app
    except Exception:
        client.close()
        raise


def main():
    try:
        try:
            port = int(os.environ.get('PORT', '10000'))
        except ValueError:
            raise StartupConfigurationError('PORT must be a valid port number.') from None
        if not 1 <= port <= 65535:
            raise StartupConfigurationError('PORT must be a valid port number.')
        app = create_service(os.environ)
    except StartupConfigurationError as error:
        print(f'Hosted MVP startup failed: {error}')
        return 1
    except Exception:
        # Do not expose connection strings or driver diagnostics in logs.
        print('Hosted MVP startup failed: check service configuration and database availability.')
        return 1
    uvicorn.run(app, host='0.0.0.0', port=port, proxy_headers=False, access_log=False)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
