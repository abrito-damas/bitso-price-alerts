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


class E2(unittest.TestCase):
    T = {"xrp_mxn": {"above": 18.0, "below": 12.0}}

    def test_above_target_alerts(self):  # E2-US1
        self.assertEqual(len(pa.check_targets("xrp_mxn", 18.0, self.T, set())), 1)
        self.assertEqual(pa.check_targets("xrp_mxn", 17.9, self.T, set()), [])

    def test_below_target_alerts(self):  # E2-US2
        self.assertEqual(len(pa.check_targets("xrp_mxn", 12.0, self.T, set())), 1)
        self.assertEqual(pa.check_targets("xrp_mxn", 12.1, self.T, set()), [])

    def test_no_duplicates_and_rearm(self):  # E2-US3
        fired = set()
        self.assertEqual(len(pa.check_targets("xrp_mxn", 19, self.T, fired)), 1)
        self.assertEqual(pa.check_targets("xrp_mxn", 20, self.T, fired), [])
        pa.check_targets("xrp_mxn", 15, self.T, fired)  # back in range
        self.assertEqual(len(pa.check_targets("xrp_mxn", 19, self.T, fired)), 1)

    def test_live_loop_notifies_once(self):
        seq = iter([15, 19, 20, 15, 19])
        out = []
        cfg = {"markets": ["xrp_mxn"], "poll_seconds": 30, "targets": self.T}
        pa.run_live(cfg, notify=out.append, fetch=lambda b: next(seq), sleep=lambda s: None, max_cycles=5)
        self.assertEqual(len(out), 2)

    def test_config_targets_validation(self):
        f = E1US2().cfg
        c = pa.load_config(f('{"markets":["xrp_mxn"],"targets":{"xrp_mxn":{"above":18,"below":12}}}'))
        self.assertEqual(c["targets"]["xrp_mxn"]["above"], 18.0)
        self.assertEqual(c["poll_seconds"], 30)
        for bad in ('{"markets":["xrp_mxn"],"targets":{"btc_mxn":{"above":1}}}',
                    '{"markets":["xrp_mxn"],"targets":{"xrp_mxn":{"above":5,"below":9}}}',
                    '{"markets":["xrp_mxn"],"targets":{"xrp_mxn":{"foo":5}}}',
                    '{"markets":["xrp_mxn"],"poll_seconds":1}'):
            with self.assertRaises(pa.ConfigError):
                pa.load_config(f(bad))


class E3(unittest.TestCase):
    SECRET = "123456:SECRET-TOKEN"

    def rec_opener(self, calls, reply=None):
        def op(req, timeout=None):
            calls.append((req.full_url, req.data))
            return FakeResp(json.dumps(reply or {"ok": True, "result": []}).encode())
        return op

    def test_alert_is_sent_to_telegram(self):  # E3-US1
        calls, out = [], []
        n = pa.make_notifier({"TELEGRAM_BOT_TOKEN": self.SECRET, "TELEGRAM_CHAT_ID": "42"},
                             opener=self.rec_opener(calls), out=out.append)
        n("ALERT XRP/MXN up")
        self.assertEqual(out, ["ALERT XRP/MXN up"])
        url, data = calls[0]
        self.assertTrue(url.endswith("/sendMessage"))
        self.assertEqual(json.loads(data), {"chat_id": "42", "text": "ALERT XRP/MXN up"})

    def test_without_credentials_only_prints(self):
        calls, out = [], []
        n = pa.make_notifier({}, opener=self.rec_opener(calls), out=out.append)
        n("hi"); self.assertEqual(calls, []); self.assertEqual(out, ["hi"])

    def test_placeholder_values_count_as_not_configured(self):
        self.assertIsNone(pa.telegram_credentials({"TELEGRAM_BOT_TOKEN": "PASTE_TOKEN", "TELEGRAM_CHAT_ID": "PASTE_ID"}))

    def test_telegram_failure_is_logged_without_secret_and_does_not_crash(self):
        def boom(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, None)
        n = pa.make_notifier({"TELEGRAM_BOT_TOKEN": self.SECRET, "TELEGRAM_CHAT_ID": "42"},
                             opener=boom, out=lambda m: None)
        with self.assertLogs("price_alerts", level="WARNING") as cm:
            n("x")
        self.assertNotIn(self.SECRET, "\n".join(cm.output))
        self.assertNotIn("SECRET", "\n".join(cm.output))

    def test_env_file_is_read(self):  # E3-US2
        f = tempfile.NamedTemporaryFile("w", suffix=".env", delete=False)
        f.write('# c\nTELEGRAM_BOT_TOKEN="abc:def"\nTELEGRAM_CHAT_ID=99\n'); f.close()
        env = pa.load_env(Path(f.name))
        self.assertEqual(pa.telegram_credentials(env), ("abc:def", "99"))

    def test_find_chat_id(self):
        reply = {"ok": True, "result": [{"message": {"chat": {"id": 7}}}, {"message": {"chat": {"id": 7}}}]}
        self.assertEqual(pa.find_chat_ids("t", opener=self.rec_opener([], reply)), ["7"])

    def test_repo_ignores_env_and_has_no_secret(self):
        root = Path(__file__).resolve().parent.parent
        self.assertIn(".env", (root / ".gitignore").read_text().splitlines())
        self.assertNotIn("api.telegram.org/bot1", (root / "price_alerts.py").read_text())


class E2US4(unittest.TestCase):
    def run_setup(self, answers):
        it = iter(answers); out = []
        path = Path(tempfile.mkdtemp()) / "config.json"
        cfg = pa.run_setup(path, input_fn=lambda prompt: next(it), out=out.append)
        return cfg, path, out

    def test_setup_saves_choices_and_config_loads(self):
        cfg, path, _ = self.run_setup(["", "18", "12", "45"])
        loaded = pa.load_config(path)
        self.assertEqual(loaded["poll_seconds"], 45)
        self.assertEqual(loaded["targets"]["xrp_mxn"], {"above": 18.0, "below": 12.0})

    def test_setup_defaults(self):
        cfg, path, _ = self.run_setup(["", "", "", ""])
        self.assertEqual(pa.load_config(path)["poll_seconds"], 30)

    def test_setup_rejects_interval_below_minimum_and_asks_again(self):
        cfg, path, out = self.run_setup(["", "", "", "5", "20"])
        self.assertEqual(pa.load_config(path)["poll_seconds"], 20)
        self.assertTrue(any("Minimum is 10" in m for m in out))

    def test_setup_requires_below_lower_than_above(self):
        cfg, path, out = self.run_setup(["", "18", "20", "10", ""])
        self.assertEqual(pa.load_config(path)["targets"]["xrp_mxn"]["below"], 10.0)


if __name__ == "__main__":
    unittest.main()
