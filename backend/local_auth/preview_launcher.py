"""Start the local sample MVP using disposable data and a local test certificate."""
import argparse
import subprocess
import tempfile
from pathlib import Path

from .bootstrap_cli import main as bootstrap
from .mvp_preview import main as preview


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--frontend', required=True, type=Path)
    parser.add_argument('--openssl', required=True, type=Path)
    parser.add_argument('--port', type=int, default=8443)
    args = parser.parse_args(argv)
    if not (args.frontend / 'index.html').is_file() or not args.openssl.is_file() or not 1 <= args.port <= 65535:
        parser.error('A built frontend, OpenSSL executable, and valid port are required')
    print('Local sample preview: all sample accounts and task changes are discarded when it stops.', flush=True)
    print('Create a temporary admin password for this session; never use a real EEP password.', flush=True)
    with tempfile.TemporaryDirectory(prefix='eep-local-mvp-') as tmp:
        folder = Path(tmp)
        auth, certificate, key = folder / 'sample-auth.db', folder / 'local-cert.pem', folder / 'local-key.pem'
        try:
            subprocess.run([str(args.openssl), 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                            '-keyout', str(key), '-out', str(certificate), '-days', '1',
                            '-subj', '/CN=127.0.0.1', '-addext', 'subjectAltName=IP:127.0.0.1'],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.CalledProcessError):
            parser.error('Could not create a local test certificate using OpenSSL')
        bootstrap(['--database', str(auth), '--username', 'admin'])
        print(f'Open https://127.0.0.1:{args.port} and sign in as admin.', flush=True)
        print('The browser will warn about the self-signed LOCAL test certificate.', flush=True)
        print('Use this certificate only for the address above. Press Ctrl+C to stop.', flush=True)
        preview(['--auth-db', str(auth), '--assignment-demo', '--frontend', str(args.frontend),
                 '--cert', str(certificate), '--key', str(key), '--port', str(args.port)],
                sample_no_account_limit=True)


if __name__ == '__main__':
    main()
