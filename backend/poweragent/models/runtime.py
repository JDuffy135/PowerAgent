"""Installation-wide inference routes. Only configured providers receive requests."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from ipaddress import ip_address, ip_network
import json
import logging
from math import isfinite
import os
from pathlib import Path
import re
import socket
from time import monotonic
from urllib.parse import quote, urlsplit
from uuid import uuid4

from poweragent.models.notices import hosted_state

CHAT_ROLES = ("operator", "analyst")
MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,159}")
PRIVATE_NETWORKS = tuple(map(ip_network, (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8", "::1/128", "fc00::/7",
)))
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
PROBE_TIMEOUT = 3
log = logging.getLogger("poweragent.models")


class ModelError(Exception):
    """Safe error category for callers and diagnostics."""

    def __init__(self, category):
        self.category = category
        super().__init__(category)


@dataclass(frozen=True)
class Choice:
    provider: str
    model: str | None

    def public(self):
        mode = {"ollama": "local", "openai": "hosted"}.get(self.provider)
        return {"mode": mode, "provider": self.provider, "model": self.model}


def read_choice(env, role):
    prefix = role.upper()
    provider = "ollama"
    if role != "embedding":
        provider = env.get(f"{prefix}_PROVIDER")
        if not provider:
            provider = "ollama" if env.get(f"{prefix}_MODE", "local") == "local" else "invalid"
        if provider not in {"ollama", "openai"}:
            provider = "invalid"
    model = env.get(f"{prefix}_MODEL", "").strip()
    return Choice(provider, model if MODEL_ID.fullmatch(model) else None)


def local_address(endpoint):
    try:
        url = urlsplit(endpoint)
        if (url.scheme != "http" or not url.hostname or url.username is not None
                or url.password is not None or url.path not in {"", "/"} or url.query or url.fragment):
            raise ModelError("invalid_configuration")
        port = url.port or 80
        addresses = socket.getaddrinfo(url.hostname, port, type=socket.SOCK_STREAM)
    except ValueError:
        raise ModelError("invalid_configuration") from None
    except OSError:
        raise ModelError("unavailable") from None
    ips = [ip_address(entry[4][0]) for entry in addresses]
    if not ips or not all(any(ip in network for network in PRIVATE_NETWORKS) for ip in ips):
        raise ModelError("invalid_configuration")
    # Connect to the address that was checked, including on subsequent model requests.
    return str(ips[0]), port


def request_json(connection, path, payload=None, headers=None):
    # Direct connections avoid ambient proxies and do not follow redirects.
    try:
        body = json.dumps(payload).encode() if payload is not None else None
        connection.request("GET" if payload is None else "POST", path, body,
                           headers or {"Content-Type": "application/json"})
        with connection.getresponse() as response:
            if response.status != 200:
                category = {401: "credentials_rejected", 403: "credentials_rejected",
                            404: "model_unavailable", 429: "busy"}.get(response.status, "unavailable")
                raise ModelError(category)
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ModelError("invalid_response")
        data = json.loads(raw)
    except TimeoutError:
        raise ModelError("timeout") from None
    except (OSError, HTTPException):
        raise ModelError("unavailable") from None
    except (ValueError, RecursionError):
        raise ModelError("invalid_response") from None
    finally:
        connection.close()
    if not isinstance(data, dict):
        raise ModelError("invalid_response")
    return data


@contextmanager
def diagnostic(operation, role, choice):
    start = monotonic()
    request_id = uuid4()
    outcome = "ok"
    try:
        yield
    except ModelError as error:
        outcome = error.category
        raise
    except Exception:
        outcome = "error"
        raise
    finally:
        log.info("model_request id=%s operation=%s role=%s provider=%s duration_ms=%d outcome=%s",
                 request_id, operation, role, choice.provider, (monotonic() - start) * 1000, outcome)


class ModelRuntime:
    def __init__(self, env):
        self.choices = {role: read_choice(env, role) for role in (*CHAT_ROLES, "embedding")}
        self.endpoint = env.get("OLLAMA_URL", "http://ollama:11434")
        self.key_file = env.get("OPENAI_API_KEY_FILE", "")
        self.timeout = 180

    def disclosure(self):
        return {role: choice.public() for role, choice in self.choices.items()}

    def _openai(self, path, payload=None, timeout=PROBE_TIMEOUT):
        try:
            key = Path(self.key_file).read_text().strip() if self.key_file else ""
        except (OSError, UnicodeError):
            key = ""
        if not re.fullmatch(r"[!-~]+", key):
            raise ModelError("credentials_missing")
        headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
        return request_json(HTTPSConnection("api.openai.com", timeout=timeout), path, payload, headers)

    def _local_model(self, choice, capability):
        address = local_address(self.endpoint)
        runtime = request_json(HTTPConnection(*address, timeout=PROBE_TIMEOUT), "/api/status")
        cloud = runtime.get("cloud")
        if not isinstance(cloud, dict) or cloud.get("disabled") is not True:
            raise ModelError("local_only_required")
        info = request_json(HTTPConnection(*address, timeout=PROBE_TIMEOUT), "/api/show",
                            {"model": choice.model})
        if info.get("remote_model") or info.get("remote_host"):
            raise ModelError("local_only_required")
        capabilities = info.get("capabilities")
        if not isinstance(capabilities, list) or capability not in capabilities:
            raise ModelError("unsupported_model")
        return address

    @staticmethod
    def _check_choice(choice):
        if choice.provider == "invalid":
            raise ModelError("invalid_configuration")
        if not choice.model:
            raise ModelError("not_configured")

    def _status(self, role):
        choice = self.choices[role]
        try:
            with diagnostic("status", role, choice):
                self._check_choice(choice)
                if choice.provider == "ollama":
                    self._local_model(choice, "embedding" if role == "embedding" else "completion")
                else:
                    self._openai("/v1/models/" + quote(choice.model, safe=""))
            state = "available"
        except ModelError as error:
            state = error.category
        return {**choice.public(), "status": state}

    def status(self):
        with ThreadPoolExecutor(max_workers=len(self.choices)) as pool:
            return dict(zip(self.choices, pool.map(self._status, self.choices)))

    def chat(self, account, role, messages, *, schema=None):
        if role not in CHAT_ROLES:
            raise ValueError("Expected operator or analyst")
        choice = self.choices[role]
        with diagnostic("chat", role, choice):
            self._check_choice(choice)
            body = {"model": choice.model, "messages": messages, "stream": False}
            if choice.provider == "ollama":
                address = self._local_model(choice, "completion")
                if schema:
                    body.update(format=schema, think=False, options={"temperature": 0, "num_predict": 256})
                result = request_json(HTTPConnection(*address, timeout=self.timeout), "/api/chat", body)
                message = result.get("message")
                if result.get("done") is not True:
                    raise ModelError("invalid_response")
            else:
                state = hosted_state(account.db, account.user_id, self.disclosure())
                if state is not None:
                    raise ModelError(state)
                if schema:
                    body["response_format"] = {"type": "json_schema", "json_schema": {
                        "name": role, "strict": True, "schema": schema}}
                result = self._openai("/v1/chat/completions", {**body, "store": False}, self.timeout)
                choices = result.get("choices")
                message = choices[0].get("message") if (isinstance(choices, list) and choices
                                                        and isinstance(choices[0], dict)) else None
            if not isinstance(message, dict) or not isinstance(message.get("content"), str):
                raise ModelError("invalid_response")
            return message["content"]

    def embed(self, texts, timeout=None):
        choice = self.choices["embedding"]
        with diagnostic("embed", "embedding", choice):
            self._check_choice(choice)
            address = self._local_model(choice, "embedding")
            result = request_json(HTTPConnection(*address, timeout=timeout or self.timeout), "/api/embed",
                                  {"model": choice.model, "input": texts, "truncate": False})
            vectors = result.get("embeddings")
            if not isinstance(vectors, list) or len(vectors) != len(texts) or not vectors:
                raise ModelError("invalid_response")
            dimension = len(vectors[0]) if isinstance(vectors[0], list) else 0
            if not dimension or any(not isinstance(vector, list) or len(vector) != dimension
                                    or any(type(value) not in {float, int} or not isfinite(value)
                                           for value in vector) for vector in vectors):
                raise ModelError("invalid_response")
            return vectors


models = ModelRuntime(os.environ)
