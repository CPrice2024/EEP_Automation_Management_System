"""Check a MongoDB Atlas connection without creating or changing data."""

from getpass import getpass
import sys


def check(uri, client_factory):
    """Ping an explicitly supplied Atlas URI without exposing it in output."""
    if not uri.startswith('mongodb+srv://'):
        raise ValueError('An Atlas mongodb+srv URI is required')
    client = client_factory(uri, serverSelectionTimeoutMS=8000, connectTimeoutMS=8000,
                            appname='EEP-SEMS-Atlas-Connection-Check')
    try:
        client.admin.command('ping')
    finally:
        client.close()


def main():
    try:
        from pymongo import MongoClient
    except ImportError:
        print('PyMongo is not installed. See docs/MONGODB_ATLAS_MVP.md.', file=sys.stderr)
        return 1
    uri = getpass('Atlas test connection string (input hidden): ').strip()
    try:
        check(uri, MongoClient)
    except Exception:
        # Driver exceptions can contain credentials, hosts, or configuration.
        print('Connection failed. Check the test URI, database user, network access and TLS settings; do not share the URI.', file=sys.stderr)
        return 1
    print('Atlas test connection succeeded. No application data was written.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
