import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import urlopen

from demo.server import Handler


class DemoTests(unittest.TestCase):
    def test_demo_tracks_actual_status_codes(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}"
        try:
            with urlopen(base + "/checkout") as r:
                self.assertEqual(r.status, 200)
            with self.assertRaises(HTTPError) as error:
                urlopen(base + "/checkout?fail=1")
            self.assertEqual(error.exception.code, 503)
            error.exception.close()
            with urlopen(base + "/metrics") as r:
                metrics = r.read().decode()
            self.assertIn('http_requests_total{service="checkout",status="200"} 1', metrics)
            self.assertIn('http_requests_total{service="checkout",status="503"} 1', metrics)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
