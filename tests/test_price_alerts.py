import io, json, sys, tempfile, unittest, urllib.error
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import price_alerts as pa


class FakeResp(io.BytesIO):
    def __enter__(self): return self
    def __exit__(self, *a): return False


def opener_ok(price="12.3456"):
    body = json.dumps({"success": True, "payload": {"book": "xrp_mxn", "last": price}}).encode()
    return lambda req, timeout=None: FakeResp(body)


class E1US1(unittest.TestCase):
    def test_reads_latest_price_without_api_key(self):
        seen = {}
        def op(req, timeout=None):
            seen["headers"] = dict(req.header_items()); seen["url"] = req.full_url
            return opener_ok()(req)
        self.assertAlmostEqual(pa.fetch_price("xrp_mxn", opener=op), 12.3456)
        self.assertIn("book=xrp_mxn", seen["url"])
        self.assertFalse(any(k.lower() in ("authorization", "x-api-key") for k in seen["headers"]))

    def test_api_error_raises(self):
        bad = lambda req, timeout=None: FakeResp(json.dumps({"success": False, "error": {"message": "x"}}).encode())
        with self.assertRaises(RuntimeError):
            pa.fetch_price("xrp_mxn", opener=bad)

    def test_failure_is_logged_and_polling_continues(self):
        def fetch(book):
            if book == "btc_mxn": raise urllib.error.URLError("no internet")
            return 10.0
        with self.assertLogs("price_alerts", level="WARNING"):
            prices = pa.read_prices(["btc_mxn", "xrp_mxn"], fetch=fetch)
        self.assertIsNone(prices["btc_mxn"]); self.assertEqual(prices["xrp_mxn"], 10.0)

    def test_format(self):
        self.assertEqual(pa.format_price("xrp_mxn", 1.5), "XRP/MXN: 1.5000")
        self.assertEqual(pa.format_price("xrp_mxn", None), "XRP/MXN: unavailable")


class E1US2(unittest.TestCase):
    def cfg(self, content):
        f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False); f.write(content); f.close()
        return Path(f.name)

    def test_new_market_in_config_is_monitored(self):
        c = pa.load_config(self.cfg('{"markets": ["xrp_mxn", "BTC_MXN"]}'))
        self.assertEqual(c["markets"], ["xrp_mxn", "btc_mxn"])

    def test_invalid_config_gives_clear_error(self):
        for bad in ('{}', '{"markets": []}', '{"markets": ["xrp"]}', 'not json'):
            with self.assertRaises(pa.ConfigError):
                pa.load_config(self.cfg(bad))
        with self.assertRaises(pa.ConfigError):
            pa.load_config(Path("/nonexistent/config.json"))


if __name__ == "__main__":
    unittest.main()
