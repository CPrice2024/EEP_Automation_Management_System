"""Read-only ArcGIS Online feature-layer client for the Survey123 integration.

This module does not authenticate users, expose an HTTP route, save credentials,
or write to ArcGIS or the application database. Callers must enforce access
control and supply an authorized, short-lived token and a reviewed field map.
"""
import math
import re
from urllib.parse import urlsplit

import requests


class Survey123ReadError(Exception):
    """A sanitized source or configuration error, with no credentials or data."""


def _layer_url(value):
    parsed = urlsplit(value.strip())
    host = (parsed.hostname or '').lower()
    if (parsed.scheme != 'https' or not (host == 'arcgis.com' or host.endswith('.arcgis.com'))
            or parsed.username or parsed.password or parsed.query or parsed.fragment
            or not re.search(r'/FeatureServer/\d+$', parsed.path.rstrip('/'), re.I)):
        raise Survey123ReadError('A trusted ArcGIS Online feature layer URL is required')
    return value.strip().rstrip('/')


class Survey123Reader:
    def __init__(self, layer_url, token, *, http=requests):
        self.layer = _layer_url(layer_url)
        if not isinstance(token, str) or not token.strip():
            raise Survey123ReadError('An authorized ArcGIS token is required')
        self._token = token
        self._http = http

    def _post(self, url, payload):
        try:
            response = self._http.post(url, data={**payload, 'f': 'json', 'token': self._token},
                                       timeout=20, allow_redirects=False)
            if response.status_code != 200:
                raise Survey123ReadError('ArcGIS request failed')
            result = response.json()
        except (requests.RequestException, ValueError):
            raise Survey123ReadError('ArcGIS request failed') from None
        if not isinstance(result, dict) or result.get('error'):
            raise Survey123ReadError('ArcGIS access or query failed')
        return result

    def metadata(self):
        """Inspect point geometry, fields and pagination identifiers only."""
        data = self._post(self.layer, {})
        fields = [field.get('name') for field in data.get('fields', []) if isinstance(field, dict)]
        oid = data.get('objectIdField') or data.get('objectIdFieldName')
        capabilities = {item.strip().lower() for item in str(data.get('capabilities', '')).split(',')}
        if (data.get('geometryType') != 'esriGeometryPoint' or not oid or oid not in fields
                or 'query' not in capabilities):
            raise Survey123ReadError('A queryable point layer with an object ID is required')
        return {'fields': fields, 'object_id_field': oid, 'name': data.get('name', '')}

    def page(self, field_map, *, offset=0, limit=100):
        """Read a bounded, deterministic page using reviewed destination-to-source fields.

        The source layer is authoritative. Coordinate-less features are returned
        without a location; they are never assigned invented coordinates.
        """
        if (not isinstance(offset, int) or isinstance(offset, bool) or offset < 0
                or not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 100):
            raise Survey123ReadError('Invalid page')
        allowed = {'asset_code', 'asset_type', 'substation', 'bay_code', 'voltage_kv', 'source_globalid'}
        if not isinstance(field_map, dict) or not field_map or not set(field_map).issubset(allowed):
            raise Survey123ReadError('A reviewed field mapping is required')
        metadata = self.metadata()
        fields = set(metadata['fields'])
        if any(not isinstance(value, str) or value not in fields for value in field_map.values()):
            raise Survey123ReadError('Field mapping does not match the source layer')
        oid = metadata['object_id_field']
        ids_data = self._post(self.layer + '/query', {'where': '1=1', 'returnIdsOnly': 'true'})
        ids = ids_data.get('objectIds')
        if 'objectIds' in ids_data and ids is None:
            ids = []
        if (not isinstance(ids, list) or ids_data.get('exceededTransferLimit')
                or any(not isinstance(i, int) or isinstance(i, bool) for i in ids)
                or len(ids) != len(set(ids))):
            raise Survey123ReadError('ArcGIS did not return a complete object ID list')
        ids = sorted(set(ids))
        selected = ids[offset:offset + limit]
        if not selected:
            return {'total': len(ids), 'items': []}
        result = self._post(self.layer + '/query', {'objectIds': ','.join(map(str, selected)),
            'outFields': ','.join(dict.fromkeys([oid, *field_map.values()])),
            'returnGeometry': 'true', 'outSR': '4326'})
        sr = result.get('spatialReference') or {}
        if sr.get('wkid') != 4326 and sr.get('latestWkid') != 4326:
            raise Survey123ReadError('ArcGIS did not return WGS 84 coordinates')
        features = result.get('features')
        if not isinstance(features, list) or result.get('exceededTransferLimit'):
            raise Survey123ReadError('ArcGIS returned an incomplete page')
        items = []
        seen = set()
        for feature in features:
            if not isinstance(feature, dict) or not isinstance(feature.get('attributes'), dict):
                raise Survey123ReadError('ArcGIS returned an invalid feature')
            attrs = feature['attributes']
            source_id = attrs.get(oid)
            if source_id not in selected or source_id in seen:
                raise Survey123ReadError('ArcGIS returned an unexpected feature ID')
            seen.add(source_id)
            geometry = feature.get('geometry') or {}
            if not isinstance(geometry, dict):
                raise Survey123ReadError('ArcGIS returned invalid geometry')
            x, y = geometry.get('x'), geometry.get('y')
            valid = (isinstance(x, (int, float)) and not isinstance(x, bool)
                     and isinstance(y, (int, float)) and not isinstance(y, bool)
                     and math.isfinite(x) and math.isfinite(y) and -180 <= x <= 180
                     and -90 <= y <= 90 and (x != 0 or y != 0))
            item = {key: attrs.get(source) for key, source in field_map.items()}
            item.update(source_object_id=source_id, longitude=x if valid else None,
                        latitude=y if valid else None)
            items.append(item)
        if seen != set(selected):
            raise Survey123ReadError('ArcGIS returned an incomplete page')
        items.sort(key=lambda item: item['source_object_id'])
        return {'total': len(ids), 'items': items}
