"""Opt-in read-only Survey123 to Atlas ingestion for the hosted test workspace.

The ArcGIS layer remains authoritative. Existing reference records, scoped
assignments and review decisions are never overwritten or automatically approved.
"""
import math
import threading
from datetime import datetime, timezone
from uuid import NAMESPACE_URL, UUID, uuid5

import requests

from survey123_readonly import Survey123Reader, Survey123ReadError, _layer_url

FIELD_MAP = {'asset_code': 'asset_code', 'asset_type': 'asset_type', 'substation': 'substation',
             'bay_code': 'bay_code', 'voltage_kv': 'voltage_kv', 'source_globalid': 'globalid'}


def _text(value, limit=200):
    return value.strip()[:limit] if isinstance(value, str) else ''


def prepare_submission(layer, item):
    """Map a single feature without inventing an identity or review result."""
    try:
        global_id = str(UUID(str(item.get('source_globalid', '')).strip('{}')))
    except (ValueError, TypeError, AttributeError):
        raise Survey123ReadError('A source GlobalID is required') from None
    record_id = str(uuid5(NAMESPACE_URL, 'eep:survey123:' + layer.lower() + ':' + global_id))
    voltage = item.get('voltage_kv')
    if isinstance(voltage, bool) or not isinstance(voltage, (int, float)) or not math.isfinite(voltage) or voltage <= 0:
        voltage = None
    asset_code = _text(item.get('asset_code'))
    if not asset_code:
        raise Survey123ReadError('A source asset code is required')
    return record_id, {
        'id': record_id, 'asset_code': asset_code, 'asset_type': _text(item.get('asset_type')),
        'substation': _text(item.get('substation')), 'bay_code': _text(item.get('bay_code')),
        'voltage_kv': voltage, 'latitude': item.get('latitude'), 'longitude': item.get('longitude'),
        'source_type': 'SURVEY123', 'source_layer': layer, 'source_globalid': global_id,
        'source_object_id': item['source_object_id'],
    }


def read_token(client_id, client_secret, *, http=requests):
    try:
        response = http.post('https://www.arcgis.com/sharing/rest/oauth2/token', data={
            'f': 'json', 'grant_type': 'client_credentials', 'client_id': client_id,
            'client_secret': client_secret}, timeout=20, allow_redirects=False)
        result = response.json() if response.status_code == 200 else {}
        token = result.get('access_token') if isinstance(result, dict) else None
        if not isinstance(token, str) or not token:
            raise Survey123ReadError('ArcGIS application authentication failed')
        return token
    except (requests.RequestException, ValueError):
        raise Survey123ReadError('ArcGIS application authentication failed') from None


def sync_once(collection, layer, client_id, client_secret, *, http=requests):
    layer = _layer_url(layer)
    token = read_token(client_id, client_secret, http=http)
    reader = Survey123Reader(layer, token, http=http)
    offset = 0
    imported = 0
    while True:
        page = reader.page(FIELD_MAP, offset=offset, limit=100)
        # Validate the complete page before updating any of its records.
        records = [prepare_submission(layer, item) for item in page['items']]
        now = datetime.now(timezone.utc)
        for record_id, fields in records:
            collection.update_one({'_id': record_id, 'source_type': 'SURVEY123'},
                {'$set': {**fields, 'source_synced_at': now},
                 '$setOnInsert': {'created_at': now, 'status': 'REVIEW_REQUIRED'}}, upsert=True)
        imported += len(records)
        offset += len(records)
        if not records or offset >= page['total']:
            return imported


def start_sync_worker(collection, settings):
    """Start only after an administrator explicitly enables the test integration."""
    layer = _layer_url(settings.get('EEP_SURVEY123_LAYER_URL', '') or settings.get('ARCGIS_LAYER_URL', ''))
    client_id = settings.get('ARCGIS_CLIENT_ID', '').strip()
    client_secret = settings.get('ARCGIS_CLIENT_SECRET', '').strip()
    if not client_id or not client_secret:
        raise ValueError('ArcGIS application credentials are required for Survey123 sync')
    stop = threading.Event()
    def run():
        while not stop.is_set():
            try:
                count = sync_once(collection, layer, client_id, client_secret)
                print(f'Survey123 test sync completed: {count} source records read.', flush=True)
            except Survey123ReadError as error:
                # Reader errors contain only fixed, sanitized messages.
                print(f'Survey123 test sync failed: {error}', flush=True)
            except Exception:
                # Credentials and source responses must not reach service logs.
                print('Survey123 test sync failed; check ArcGIS access and database availability.', flush=True)
            stop.wait(120)
    thread = threading.Thread(target=run, name='survey123-test-sync', daemon=True)
    thread.start()
    return stop, thread
