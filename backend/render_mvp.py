"""Restricted Atlas MVP service for an explicitly configured Render deployment.

No database initialization, migration, or production deployment is performed.
"""
import ipaddress
import os
import re
from contextlib import asynccontextmanager

import uvicorn

from atlas_client import open_atlas
from atlas_preview_http import create_atlas_hosted_app
from atlas_test_launcher import NamespacedStore


def proxy_allowlist(value):
    """Require explicit proxy addresses; never trust all incoming proxies."""
    entries = [entry.strip() for entry in value.split(',') if entry.strip()]
    if not entries:
        raise ValueError('Configure trusted proxy addresses')
    for entry in entries:
        try:
            network = ipaddress.ip_network(entry, strict=False)
        except ValueError:
            raise ValueError('Invalid trusted proxy address') from None
        if network.prefixlen == 0:
            raise ValueError('A wildcard proxy network is not allowed')
    return ','.join(entries)


def create_service(settings):
    if settings.get('EEP_ATLAS_DATABASE') != 'eep_sems_mvp_test':
        raise ValueError('Dedicated MVP test database required')
    namespace = settings.get('EEP_ATLAS_NAMESPACE', '')
    if not re.fullmatch(r'[a-z][a-z0-9_]{2,30}', namespace):
        raise ValueError('Valid existing MVP namespace required')
    origin = settings.get('EEP_FRONTEND_ORIGIN', '')
    service_host = settings.get('RENDER_EXTERNAL_HOSTNAME', '')
    # Validate the HTTP boundary before opening any database connection.
    create_atlas_hosted_app(None, None, origin=origin, service_host=service_host)
    proxies = proxy_allowlist(settings.get('EEP_TRUSTED_PROXY_IPS', ''))
    client, database = open_atlas(environ=settings)
    try:
        store = NamespacedStore(database, namespace)
        if not store.metadata.find_one({'_id': 'bootstrap', 'state': 'ready'}):
            raise ValueError('Existing initialized MVP namespace required')
        app = create_atlas_hosted_app(client, store, origin=origin, service_host=service_host)

        @asynccontextmanager
        async def lifespan(_app):
            try:
                yield
            finally:
                client.close()

        app.router.lifespan_context = lifespan
        return app, proxies
    except Exception:
        client.close()
        raise


def main():
    try:
        port = int(os.environ.get('PORT', '10000'))
        if not 1 <= port <= 65535:
            raise ValueError('Invalid port')
        app, proxies = create_service(os.environ)
    except Exception:
        # Do not expose connection strings or driver diagnostics in logs.
        print('Hosted MVP startup failed: check service configuration and database availability.')
        return 1
    uvicorn.run(app, host='0.0.0.0', port=port, proxy_headers=True,
                forwarded_allow_ips=proxies, access_log=False)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
