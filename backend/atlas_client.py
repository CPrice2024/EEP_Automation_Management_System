"""Atlas connection configuration for a future isolated MVP integration.

This module does not initialize collections, migrate data, or enable Atlas in
the existing application. Callers must close any returned client.
"""
import os
import re


def atlas_settings(environ=None):
    values = os.environ if environ is None else environ
    preferred_uri = values.get('EEP_ATLAS_URI', '').strip()
    existing_uri = values.get('MONGODB_URI', '').strip()
    if preferred_uri and existing_uri and preferred_uri != existing_uri:
        raise ValueError('Configure only one Atlas URI or use identical values')
    uri = preferred_uri or existing_uri
    database = values.get('EEP_ATLAS_DATABASE', '').strip()
    if not uri.startswith('mongodb+srv://'):
        raise ValueError('MONGODB_URI or EEP_ATLAS_URI must be an Atlas mongodb+srv connection string')
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,63}', database):
        raise ValueError('EEP_ATLAS_DATABASE must contain 1–63 letters, numbers, underscores or hyphens')
    return uri, database


def open_atlas(client_factory=None, environ=None):
    uri, database = atlas_settings(environ)
    if client_factory is None:
        from pymongo import MongoClient
        client_factory = MongoClient
    client = client_factory(uri, serverSelectionTimeoutMS=8000, connectTimeoutMS=8000,
                            appname='EEP-SEMS-MVP')
    return client, client[database]
