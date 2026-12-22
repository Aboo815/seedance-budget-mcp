import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

MAIN = Path(__file__).parents[1] / "server" / "main.py"


class Api(http.server.BaseHTTPRequestHandler):
    posts, code = 0, 200

    def log_message(self, *_):
        pass

    def send(self, code, raw):
        self.send_response(code)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        Api.posts += 1
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send(Api.code, b'{"id":"task_1"}' if Api.code == 200 else b'{"error":{"message":"upstream"}}')

    def do_GET(self):
        self.send(200, b"video" if self.path.endswith("/content") else b'{"id":"task_1","status":"succeeded"}')


class Tests(unittest.TestCase):
    def setUp(self):
        Api.posts, Api.code = 0, 200
        self.api = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Api)
        threading.Thread(target=self.api.serve_forever, daemon=True).start()
        self.dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.api.shutdown()
        self.api.server_close()
        self.dir.cleanup()

    def run_server(self, *calls, **env):
        msgs = [{"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"}]
        msgs += [{"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": n, "arguments": a}} if isinstance(n, str) and a is not None
                 else {"jsonrpc": "2.0", "id": i, "method": n} for i, (n, a) in enumerate(calls, 1)]
        full = {**os.environ, "PXROUTER_BASE_URL": f"http://127.0.0.1:{self.api.server_port}", "PXROUTER_API_KEY": "k",
                "SEEDANCE_OUTPUT_DIR": self.dir.name, "SEEDANCE_BUDGET_USD": "0.3", "SEEDANCE_BACKOFF": "0", **env}
        r = subprocess.run([sys.executable, str(MAIN)], input="\n".join(map(json.dumps, msgs)), capture_output=True, text=True, env=full, timeout=20)
        return [json.loads(x) for x in r.stdout.splitlines()]

    def text(self, reply):
        return reply["result"]["content"][0]["text"]

    def test_handshake_and_list(self):
        r = self.run_server(("tools/list", None), ("nope", None))
        self.assertEqual(len(r), 3)
        self.assertEqual(r[0]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(len(r[1]["result"]["tools"]), 6)
        self.assertEqual(r[2]["error"]["code"], -32601)

    def test_free_tools_need_no_key(self):
        r = self.run_server(("estimate_cost", {"takes": 2}), ("plan_shots", {"shots": 1, "takes": 3}), ("plan_shots", {"shots": 1, "takes": 4}), PXROUTER_API_KEY="")
        self.assertAlmostEqual(json.loads(self.text(r[1]))["usd_total"], 0.435)
        self.assertEqual(json.loads(self.text(r[2]))["cheaper"], "all_at_final")
        self.assertEqual(json.loads(self.text(r[3]))["cheaper"], "draft_then_final")

    def test_paid_flow_and_budget(self):
        go = {"prompt": "x", "approved_usd": 0.25}
        r = self.run_server(("start_video", go), ("check_video", {"task_id": "task_1"}), ("download_video", {"task_id": "task_1"}), ("start_video", go), ("spending_report", {}))
        self.assertFalse(r[1]["result"]["isError"])
        self.assertIn("succeeded", self.text(r[2]))
        self.assertEqual(Path(json.loads(self.text(r[3]))["file"]).read_bytes(), b"video")
        self.assertTrue(r[4]["result"]["isError"])
        self.assertEqual(Api.posts, 1)
        self.assertAlmostEqual(json.loads(self.text(r[5]))["estimated_usd"], 0.2175)

    def test_refusals_submit_nothing(self):
        r = self.run_server(("start_video", {"prompt": "x", "approved_usd": 0.1}), ("start_video", {"prompt": "x"}),
                            ("start_video", {"prompt": "x", "approved_usd": True}), ("check_video", {"task_id": "../x"}),
                            ("start_video", {"prompt": "x", "approved_usd": 1, "first_frame_url": "http://a"}), SEEDANCE_BUDGET_USD="${user_config.budget}")
        self.assertTrue(all(x["result"]["isError"] for x in r[1:]))
        self.assertEqual(Api.posts, 0)

    def test_no_key_and_bad_budget(self):
        go = ("start_video", {"prompt": "x", "approved_usd": 1})
        self.assertIn("PXROUTER_API_KEY", self.text(self.run_server(go, PXROUTER_API_KEY="${user_config.api_key}")[1]))
        self.assertTrue(self.run_server(go, SEEDANCE_BUDGET_USD="nan")[1]["result"]["isError"])
        self.assertEqual(Api.posts, 0)

    def test_post_is_never_retried(self):
        Api.code = 500
        r = self.run_server(("start_video", {"prompt": "x", "approved_usd": 1}))
        self.assertIn("may still have been created", self.text(r[1]))
        self.assertEqual(Api.posts, 1)


if __name__ == "__main__":
    unittest.main()
