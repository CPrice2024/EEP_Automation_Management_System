"""Local HTTPS preview of the limited read-only Stage 2 MVP.

Uses pre-existing isolated prototype databases. Never initializes or migrates
an existing database. This is a local review tool, not a production server.
"""
import argparse
import tempfile
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .http_prototype import create_auth_router
from .scoped_dispatch import create_scoped_dispatch_router
from .staging_hold import StagingOperationalHold
from .assignment_preview import create_assignment_preview_router
from .mvp_sample import create_sample


class PreviewBoundary:
    def __init__(self, app, assignment_demo=False):
        self.app = app
        self.api = StagingOperationalHold(app)
        self.assignment_demo = assignment_demo

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.api(scope, receive, send)
        path = scope.get('path', '')
        if (self.assignment_demo and scope.get('scheme') == 'https' and not scope.get('root_path', '') and
                (scope.get('method'), path) in {('POST', '/api/preview/assignments'),
                                                 ('POST', '/api/preview/task-progress'),
                                                 ('GET', '/api/preview/surveyor-scopes'),
                                                 ('POST', '/api/preview/surveyors'),
                                                 ('GET', '/api/preview/assignment-status')}):
            return await self.app(scope, receive, send)
        if path.startswith('/auth/') or path.startswith('/api/'):
            return await self.api(scope, receive, send)
        if (scope.get('scheme') != 'https' or scope.get('root_path', '') or
                scope.get('method') not in {'GET', 'HEAD'} or
                not (path == '/' or path.startswith('/assets/'))):
            return await StagingOperationalHold._reject(send, 423, 'PREVIEW_ACCESS_HELD')
        return await self.app(scope, receive, send)


def create_preview(auth_path: Path, data_path: Path, static_path: Path, origin: str, *, assignment_demo=False, sample_no_account_limit=False):
    auth_path, data_path, static_path = auth_path.resolve(), data_path.resolve(), static_path.resolve()
    if not auth_path.is_file() or not data_path.is_file() or auth_path.samefile(data_path):
        raise ValueError('Two separate existing prototype databases are required')
    if not (static_path / 'index.html').is_file():
        raise ValueError('Build the staging frontend before starting the preview')
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.include_router(create_auth_router(auth_path, origin, sample_no_account_limit=sample_no_account_limit))
    app.include_router(create_scoped_dispatch_router(auth_path, data_path, origin))
    if assignment_demo:
        app.include_router(create_assignment_preview_router(auth_path, data_path, origin))
        @app.get('/api/preview/assignment-status')
        def assignment_status():
            return {'sample_only': True}
    app.mount('/', StaticFiles(directory=static_path, html=True), name='preview')
    return TrustedHostMiddleware(PreviewBoundary(app, assignment_demo), allowed_hosts=['127.0.0.1'])


def main(argv=None, *, sample_no_account_limit=False):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--auth-db', required=True, type=Path)
    parser.add_argument('--data-db', type=Path)
    parser.add_argument('--assignment-demo', action='store_true', help='Use a disposable synthetic dataset for assignment testing')
    parser.add_argument('--frontend', required=True, type=Path)
    parser.add_argument('--cert', required=True, type=Path, help='Local HTTPS certificate in PEM format')
    parser.add_argument('--key', required=True, type=Path, help='Certificate private key in PEM format')
    parser.add_argument('--port', type=int, default=8443)
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535 or not args.cert.is_file() or not args.key.is_file():
        parser.error('A valid port and existing HTTPS certificate and key are required')
    if args.assignment_demo == (args.data_db is not None):
        parser.error('Choose either --data-db or --assignment-demo')
    origin = f'https://127.0.0.1:{args.port}'
    import uvicorn
    def run(data_path):
        try:
            app = create_preview(args.auth_db, data_path, args.frontend, origin, assignment_demo=args.assignment_demo,
                                 sample_no_account_limit=sample_no_account_limit)
        except ValueError as exc:
            parser.error(str(exc))
        uvicorn.run(app, host='127.0.0.1', port=args.port, ssl_certfile=str(args.cert),
                    ssl_keyfile=str(args.key), proxy_headers=False, access_log=False)
    if args.assignment_demo:
        with tempfile.TemporaryDirectory(prefix='eep-assignment-sample-') as tmp:
            sample = Path(tmp) / 'sample.db'
            create_sample(sample, include_phone=True)
            run(sample)
    else:
        run(args.data_db)


if __name__ == '__main__':
    main()
