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


class E6(unittest.TestCase):
    OWNER, STRANGER = "42", "666"

    def cfg(self):
        return {"markets": ["xrp_mxn"], "poll_seconds": 30, "targets": {"xrp_mxn": {"above": 18.0, "below": 12.0}}}

    def cmd(self, text, cfg=None, fired=None):
        cfg = cfg or self.cfg()
        path = Path(tempfile.mkdtemp()) / "config.json"
        reply = pa.handle_command(text, cfg, lambda: {"xrp_mxn": 15.5}, path, fired if fired is not None else set())
        return reply, cfg, path

    def test_price_command(self):
        self.assertEqual(self.cmd("/precio")[0], "XRP/MXN: 15.5000")

    def test_status_command_lists_targets(self):
        reply = self.cmd("/estado")[0]
        self.assertIn("18.0000", reply); self.assertIn("12.0000", reply)

    def test_set_target_changes_config_and_saves_file(self):
        reply, cfg, path = self.cmd("/objetivo arriba 20")
        self.assertEqual(cfg["targets"]["xrp_mxn"]["above"], 20.0)
        self.assertEqual(json.loads(path.read_text())["targets"]["xrp_mxn"]["above"], 20.0)
        self.assertIn("20.0000", reply)

    def test_set_target_rearms_alert(self):
        fired = {("xrp_mxn", "above")}
        self.cmd("/objetivo arriba 25", fired=fired)
        self.assertNotIn(("xrp_mxn", "above"), fired)

    def test_rejects_inverted_targets_without_changing_anything(self):
        reply, cfg, path = self.cmd("/objetivo abajo 19")
        self.assertEqual(cfg["targets"]["xrp_mxn"]["below"], 12.0)
        self.assertFalse(path.exists())
        self.assertIn("No cambié nada", reply)

    def test_rejects_bad_numbers(self):
        for bad in ("/objetivo arriba abc", "/objetivo arriba -3", "/objetivo arriba", "/objetivo"):
            reply, cfg, _ = self.cmd(bad)
            self.assertEqual(cfg["targets"]["xrp_mxn"]["above"], 18.0)

    def test_delete_target(self):
        reply, cfg, _ = self.cmd("/objetivo borrar abajo")
        self.assertNotIn("below", cfg["targets"]["xrp_mxn"])

    def test_non_commands_are_ignored(self):
        self.assertIsNone(self.cmd("hola")[0])

    def test_unknown_command_shows_help(self):
        self.assertIn("/ayuda", self.cmd("/foo")[0])

    def test_stranger_is_ignored_and_owner_is_served(self):
        updates = {"ok": True, "result": [
            {"update_id": 1, "message": {"chat": {"id": 666}, "text": "/objetivo arriba 1"}},
            {"update_id": 2, "message": {"chat": {"id": 42}, "text": "/precio"}}]}
        op = lambda req, timeout=None: FakeResp(json.dumps(updates).encode())
        offset, texts = pa.poll_messages("t", self.OWNER, 0, opener=op)
        self.assertEqual(texts, ["/precio"]); self.assertEqual(offset, 3)

    def test_backlog_is_skipped_at_startup(self):
        updates = {"ok": True, "result": [{"update_id": 9, "message": {"chat": {"id": 42}, "text": "/objetivo arriba 1"}}]}
        op = lambda req, timeout=None: FakeResp(json.dumps(updates).encode())
        self.assertEqual(pa.initial_offset("t", opener=op), 10)

    def test_bot_loop_answers_owner_only_and_never_replies_to_strangers(self):
        sent, cfg = [], self.cfg()
        stage = {"n": 0}
        def op(req, timeout=None):
            if req.full_url.endswith("/sendMessage"):
                sent.append(json.loads(req.data)); return FakeResp(b'{"ok": true}')
            stage["n"] += 1
            if stage["n"] == 1:  # initial offset: old backlog
                res = [{"update_id": 1, "message": {"chat": {"id": 42}, "text": "/objetivo arriba 1"}}]
            elif stage["n"] == 2:
                res = [{"update_id": 2, "message": {"chat": {"id": 666}, "text": "/precio"}},
                       {"update_id": 3, "message": {"chat": {"id": 42}, "text": "/precio"}}]
            else:
                res = []
            return FakeResp(json.dumps({"ok": True, "result": res}).encode())
        path = Path(tempfile.mkdtemp()) / "config.json"
        pa.run_bot(cfg, {"TELEGRAM_BOT_TOKEN": "t:k", "TELEGRAM_CHAT_ID": "42"}, path, notify=lambda m: None,
                   fetch=lambda b: 15.5, sleep=lambda s: None, now=lambda: 0.0, opener=op, max_loops=3)
        self.assertEqual([m["chat_id"] for m in sent], ["42"])
        self.assertEqual(sent[0]["text"], "XRP/MXN: 15.5000")
        self.assertEqual(cfg["targets"]["xrp_mxn"]["above"], 18.0)  # old backlog command never ran


class E6Startup(unittest.TestCase):
    def test_old_commands_never_run_if_telegram_is_down_at_startup(self):
        cfg = {"markets": ["xrp_mxn"], "poll_seconds": 30, "targets": {"xrp_mxn": {"above": 18.0}}}
        sent, stage = [], {"n": 0}
        def op(req, timeout=None):
            if req.full_url.endswith("/sendMessage"):
                sent.append(json.loads(req.data)); return FakeResp(b'{"ok": true}')
            stage["n"] += 1
            if stage["n"] == 1:
                raise urllib.error.URLError("offline")
            res = [{"update_id": 5, "message": {"chat": {"id": 42}, "text": "/objetivo arriba 1"}}]
            return FakeResp(json.dumps({"ok": True, "result": res if stage["n"] == 2 else []}).encode())
        path = Path(tempfile.mkdtemp()) / "config.json"
        with self.assertLogs("price_alerts", level="WARNING"):
            pa.run_bot(cfg, {"TELEGRAM_BOT_TOKEN": "t:k", "TELEGRAM_CHAT_ID": "42"}, path, notify=lambda m: None,
                       fetch=lambda b: 15.5, sleep=lambda s: None, now=lambda: 0.0, opener=op, max_loops=3)
        self.assertEqual(cfg["targets"]["xrp_mxn"]["above"], 18.0)
        self.assertEqual(sent, [])


class E6US4(unittest.TestCase):
    def run_cmd(self, text):
        cfg = {"markets": ["xrp_mxn"], "poll_seconds": 30, "targets": {}}
        path = Path(tempfile.mkdtemp()) / "config.json"
        return pa.handle_command(text, cfg, lambda: {}, path, set()), cfg, path

    def test_help_is_in_spanish_and_lists_interval(self):
        reply = self.run_cmd("/ayuda")[0]
        self.assertIn("Comandos", reply); self.assertIn("/intervalo", reply)

    def test_interval_changes_and_saves(self):
        reply, cfg, path = self.run_cmd("/intervalo 60")
        self.assertEqual(cfg["poll_seconds"], 60)
        self.assertEqual(json.loads(path.read_text())["poll_seconds"], 60)
        self.assertIn("60", reply)

    def test_interval_rejects_out_of_range_and_garbage(self):
        for bad in ("/intervalo 5", "/intervalo 99999", "/intervalo abc"):
            reply, cfg, path = self.run_cmd(bad)
            self.assertEqual(cfg["poll_seconds"], 30)
            self.assertFalse(path.exists())

    def test_interval_without_number_shows_current(self):
        self.assertIn("30", self.run_cmd("/intervalo")[0])

    def test_alert_text_is_in_spanish(self):
        msg = pa.check_targets("xrp_mxn", 20, {"xrp_mxn": {"above": 18.0}}, set())[0]
        self.assertIn("Alcanzó tu objetivo de subida", msg)

    def test_new_interval_applies_to_next_check(self):
        cfg = {"markets": ["xrp_mxn"], "poll_seconds": 300, "targets": {}}
        calls, clock, stage = [], {"t": 0.0}, {"n": 0}
        def op(req, timeout=None):
            if req.full_url.endswith("/sendMessage"):
                return FakeResp(b'{"ok": true}')
            stage["n"] += 1
            res = [{"update_id": 2, "message": {"chat": {"id": 42}, "text": "/intervalo 10"}}] if stage["n"] == 2 else []
            return FakeResp(json.dumps({"ok": True, "result": res}).encode())
        def sleep(s): clock["t"] += 20
        path = Path(tempfile.mkdtemp()) / "config.json"
        pa.run_bot(cfg, {"TELEGRAM_BOT_TOKEN": "t:k", "TELEGRAM_CHAT_ID": "42"}, path, notify=lambda m: None,
                   fetch=lambda b: calls.append(1) or 15.5, sleep=sleep, now=lambda: clock["t"], opener=op, max_loops=4)
        self.assertEqual(cfg["poll_seconds"], 10)
        self.assertGreaterEqual(len(calls), 2)  # with the old 300 s it would have checked only once


class E6US5(unittest.TestCase):
    def test_menu_is_sent_in_spanish_only_for_the_owner_chat(self):
        calls = []
        def op(req, timeout=None):
            calls.append((req.full_url, json.loads(req.data)))
            return FakeResp(b'{"ok": true, "result": true}')
        pa.set_bot_commands("t:k", "42", opener=op)
        url, payload = calls[0]
        self.assertTrue(url.endswith("/setMyCommands"))
        self.assertEqual(payload["scope"], {"type": "chat", "chat_id": 42})
        names = [c["command"] for c in payload["commands"]]
        self.assertEqual(names, ["precio", "estado", "objetivo", "intervalo", "ayuda"])
        self.assertTrue(all(c["description"] for c in payload["commands"]))

    def test_menu_failure_raises_without_exposing_the_token(self):
        def boom(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {}, None)
        with self.assertRaises(RuntimeError) as cm:
            pa.set_bot_commands("123:SECRET", "42", opener=boom)
        self.assertNotIn("SECRET", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
