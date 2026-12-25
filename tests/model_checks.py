"""Synthetic transport checks. Run with PYTHONPATH=backend python3 tests/model_checks.py."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from poweragent.models.runtime import ModelError, ModelRuntime


class LocalRuntimeChecks(unittest.TestCase):
    def setUp(self):
        self.requests = []
        self.probe = "synthetic-private-content"
        self.cloud_disabled = True
        self.remote = False
        self.chat_status = 200
        self.embeddings = [[0.2, 0.4], [0.8, 0.6]]
        test = self

        class Stub(BaseHTTPRequestHandler):
            def do_GET(self):
                self.reply()

            def do_POST(self):
                self.reply(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))

            def reply(self, payload=None):
                test.requests.append((self.path, payload))
                status = 200
                match self.path:
                    case "/api/status":
                        result = {"cloud": {"disabled": test.cloud_disabled}}
                    case "/api/show":
                        result = {"capabilities": ["completion", "embedding"]}
                        if test.remote:
                            result["remote_host"] = "https://synthetic.invalid"
                    case "/api/chat":
                        status = test.chat_status
                        result = {"message": {"content": test.probe}, "done": True}
                    case "/api/embed":
                        result = {"embeddings": test.embeddings}
                    case _:
                        status = 404
                        result = {}
                self.send_response(status)
                if status == 302:
                    self.send_header("Location", "https://synthetic.invalid/" + test.probe)
                self.end_headers()
                self.wfile.write(json.dumps(result).encode())

            def log_message(self, *_):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Stub)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.runtime = ModelRuntime({
            "OPERATOR_MODEL": "local-operator", "ANALYST_MODEL": "local-analyst",
            "EMBEDDING_MODEL": "local-embedding", "OLLAMA_URL": f"http://127.0.0.1:{server.server_port}",
        })

    def test_roles_and_embeddings_use_only_their_models(self):
        with patch.dict(os.environ, {"HTTP_PROXY": "http://synthetic.invalid:1"}):
            for role in ("operator", "analyst"):
                self.assertEqual(self.runtime.chat(None, role, [{"role": "user", "content": self.probe}]),
                                 self.probe)
            self.assertEqual(self.runtime.embed(["synthetic one", "synthetic two"]), self.embeddings)
        self.assertEqual([body["model"] for path, body in self.requests if path == "/api/chat"],
                         ["local-operator", "local-analyst"])
        self.assertEqual(self.requests[-1], ("/api/embed", {
            "model": "local-embedding", "input": ["synthetic one", "synthetic two"], "truncate": False,
        }))

    def test_cloud_modes_and_public_addresses_are_blocked_before_content(self):
        self.cloud_disabled = False
        with self.assertRaisesRegex(ModelError, "^local_only_required$"):
            self.runtime.chat(None, "operator", [self.probe])
        self.assertEqual(self.requests, [("/api/status", None)])
        self.cloud_disabled, self.remote = True, True
        with self.assertRaisesRegex(ModelError, "^local_only_required$"):
            self.runtime.embed([self.probe])
        self.assertEqual([path for path, _ in self.requests], ["/api/status", "/api/status", "/api/show"])
        self.runtime.endpoint = "http://8.8.8.8:11434"
        self.assertEqual(self.runtime.status()["operator"]["status"], "invalid_configuration")

    def test_outage_and_redirect_never_use_hosted_analyst(self):
        self.runtime.choices["analyst"] = ModelRuntime({
            "ANALYST_PROVIDER": "openai", "ANALYST_MODEL": "hosted-analyst",
        }).choices["analyst"]
        self.chat_status = 302
        with patch.object(self.runtime, "_openai") as hosted, self.assertLogs("poweragent.models") as log:
            with self.assertRaisesRegex(ModelError, "^unavailable$"):
                self.runtime.chat(None, "operator", [self.probe])
        hosted.assert_not_called()
        self.assertEqual([path for path, _ in self.requests], ["/api/status", "/api/show", "/api/chat"])
        self.assertNotIn(self.probe, str(log.output))
        self.assertIn("outcome=unavailable", str(log.output))

    def test_invalid_embedding_payload_is_sanitized(self):
        self.embeddings = [[0.2, 0.4], ["synthetic-private-content"]]
        with self.assertRaisesRegex(ModelError, "^invalid_response$"):
            self.runtime.embed(["one", "two"])

    def test_hosted_credentials_stay_out_of_status_and_diagnostics(self):
        with TemporaryDirectory() as directory:
            key = f"{directory}/credential"
            with open(key, "w") as file:
                file.write("synthetic-provider-secret")
            runtime = ModelRuntime({
                "ANALYST_PROVIDER": "openai", "ANALYST_MODEL": "hosted-analyst",
                "OPENAI_API_KEY_FILE": key,
            })
            with patch("poweragent.models.runtime.request_json", side_effect=ModelError("credentials_rejected")) as send:
                with self.assertLogs("poweragent.models") as log:
                    status = runtime.status()
            connection, path, payload, headers = send.call_args.args
            self.assertEqual(connection.host, "api.openai.com")
            self.assertEqual(path, "/v1/models/hosted-analyst")
            self.assertEqual(headers["Authorization"], "Bearer synthetic-provider-secret")
            self.assertIsNone(payload)
        self.assertEqual(status["analyst"]["status"], "credentials_rejected")
        for secret in ("synthetic-provider-secret", key, "Authorization"):
            self.assertNotIn(secret, str(status) + str(log.output))


if __name__ == "__main__":
    unittest.main()
