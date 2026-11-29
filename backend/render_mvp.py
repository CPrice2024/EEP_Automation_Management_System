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


class StartupConfigurationError(ValueError):
    """A safe, predefined startup diagnostic with no configuration values."""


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
        raise StartupConfigurationError('Set EEP_ATLAS_DATABASE to eep_sems_mvp_test.')
    namespace = settings.get('EEP_ATLAS_NAMESPACE', '')
    if not re.fullmatch(r'[a-z][a-z0-9_]{2,30}', namespace):
        raise StartupConfigurationError('Set EEP_ATLAS_NAMESPACE to the existing MVP namespace.')
    origin = settings.get('EEP_FRONTEND_ORIGIN', '')
    service_host = settings.get('RENDER_EXTERNAL_HOSTNAME', '')
    # Validate the HTTP boundary before opening any database connection.
    try:
        create_atlas_hosted_app(None, None, origin=origin, service_host=service_host)
    except ValueError:
        raise StartupConfigurationError('Check EEP_FRONTEND_ORIGIN and RENDER_EXTERNAL_HOSTNAME.') from None
    try:
        proxies = proxy_allowlist(settings.get('EEP_TRUSTED_PROXY_IPS', ''))
    except ValueError:
        raise StartupConfigurationError('Set EEP_TRUSTED_PROXY_IPS to verified Render ingress addresses; wildcard is not allowed.') from None
    try:
        client, database = open_atlas(environ=settings)
    except ValueError:
        raise StartupConfigurationError('Configure exactly one valid Atlas URI in Render Environment settings.') from None
    try:
        store = NamespacedStore(database, namespace)
        if not store.metadata.find_one({'_id': 'bootstrap', 'state': 'ready'}):
            raise StartupConfigurationError('The configured MVP namespace is not initialized or ready.')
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
        try:
            port = int(os.environ.get('PORT', '10000'))
        except ValueError:
            raise StartupConfigurationError('PORT must be a valid port number.') from None
        if not 1 <= port <= 65535:
            raise StartupConfigurationError('PORT must be a valid port number.')
        app, proxies = create_service(os.environ)
    except StartupConfigurationError as error:
        print(f'Hosted MVP startup failed: {error}')
        return 1
    except Exception:
        # Do not expose connection strings or driver diagnostics in logs.
        print('Hosted MVP startup failed: check service configuration and database availability.')
        return 1
    uvicorn.run(app, host='0.0.0.0', port=port, proxy_headers=True,
                forwarded_allow_ips=proxies, access_log=False)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
