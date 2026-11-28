"""Configure Vercel rewrites after a Render service URL is known."""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlsplit


def configured_rewrites(config, service_url):
    parsed = urlsplit(service_url)
    if (parsed.scheme != 'https' or not parsed.hostname or parsed.netloc != parsed.hostname
            or parsed.path not in ('', '/') or parsed.query or parsed.fragment
            or not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.onrender\.com', parsed.hostname)):
        raise ValueError('Enter an HTTPS Render service URL with no path or credentials')
    sources = {'/auth/:path*', '/api/:path*'}
    rewrites = config.get('rewrites', [])
    if not isinstance(rewrites, list) or any(not isinstance(item, dict) for item in rewrites):
        raise ValueError('Existing Vercel rewrites must be a list of objects')
    # Put API rules first so an existing catch-all cannot hide them.
    destination = f'https://{parsed.hostname}'
    updated = dict(config)
    updated['rewrites'] = [
        {'source': '/auth/:path*', 'destination': destination + '/auth/:path*'},
        {'source': '/api/:path*', 'destination': destination + '/api/:path*'},
        *[item for item in rewrites if item.get('source') not in sources],
    ]
    return updated


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('service_url', help='HTTPS URL ending in .onrender.com, without credentials')
    parser.add_argument('--config', type=Path, default=Path(__file__).resolve().parents[1] / 'frontend' / 'vercel.json')
    args = parser.parse_args()
    try:
        config = json.loads(args.config.read_text(encoding='utf-8'))
        if not isinstance(config, dict):
            raise ValueError('Vercel configuration must be an object')
        result = configured_rewrites(config, args.service_url)
        args.config.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    except (OSError, ValueError) as error:
        parser.exit(1, f'Unable to configure the proxy: {error}\n')
    print('Updated Vercel auth and API rewrites. Review the changes before deploying.')


if __name__ == '__main__':
    main()
