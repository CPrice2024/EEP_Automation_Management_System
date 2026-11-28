import unittest

from tools.configure_render_proxy import configured_rewrites


class RenderProxyTests(unittest.TestCase):
    def test_both_paths_preserve_prefixes_and_existing_rules(self):
        original = {'framework': 'vite', 'rewrites': [{'source': '/(.*)', 'destination': '/index.html'}]}
        configured = configured_rewrites(original, 'https://eep-example.onrender.com/')
        self.assertEqual(configured['rewrites'][0], {'source': '/auth/:path*', 'destination': 'https://eep-example.onrender.com/auth/:path*'})
        self.assertEqual(configured['rewrites'][1], {'source': '/api/:path*', 'destination': 'https://eep-example.onrender.com/api/:path*'})
        self.assertEqual(configured['rewrites'][2], original['rewrites'][0])
        self.assertEqual(configured_rewrites(configured, 'https://eep-example.onrender.com'), configured)

    def test_rejects_non_render_or_credential_bearing_urls(self):
        for url in ('http://eep.onrender.com', 'https://evil.com', 'https://eep.onrender.com/path',
                    'https://user:pass@eep.onrender.com', 'https://eep.onrender.com?token=x'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                configured_rewrites({}, url)


if __name__ == '__main__':
    unittest.main()
