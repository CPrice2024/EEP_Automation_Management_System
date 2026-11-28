"""Interactive bootstrap for a new isolated prototype database only.

This command does not migrate existing databases or integrate authentication
into EEP-SEMS. Never use the resulting prototype database in production.
"""
import argparse
import getpass
import os
from pathlib import Path

from .bootstrap import bootstrap_admin, initialize_test_store
from .flows import initialize_test_flows
from .scoped_dispatch import initialize_test_scopes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True, type=Path,
                        help='Path for a new isolated prototype database')
    parser.add_argument('--username', required=True, help='Initial administrator username')
    args = parser.parse_args(argv)
    password = getpass.getpass('Initial administrator password: ')
    confirmation = getpass.getpass('Confirm password: ')
    if password != confirmation:
        parser.error('Passwords do not match')
    if not 12 <= len(password) <= 1024:
        parser.error('Password must contain between 12 and 1024 characters')
    if not args.username.strip() or len(args.username.strip()) > 254:
        parser.error('A username of at most 254 characters is required')
    try:
        fd = os.open(args.database, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        parser.error('Database path already exists; refusing to modify it')
    os.close(fd)
    # Keep an incomplete file for operator inspection on any subsequent failure;
    # never delete or overwrite a database as part of recovery.
    initialize_test_store(args.database)
    initialize_test_flows(args.database)
    initialize_test_scopes(args.database)
    bootstrap_admin(args.database, args.username, password)
    print('Isolated prototype administrator created. This database is not production-ready.')


if __name__ == '__main__':
    main()
