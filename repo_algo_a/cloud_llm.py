import json
import os
import time
from pathlib import Path
from urllib import error, request


def load_local_env_file(env_path=None):
    """Load key-value pairs from a local .env file without extra dependencies."""

    resolved_path = Path(env_path or ".env")
    if not resolved_path.exists():
        return

    for raw_line in resolved_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")

        if key and key not in os.environ:
            os.environ[key] = value


class CloudLLMClient:
    """Minimal OpenAI-compatible chat client for cloud API calls."""

    def __init__(self):
        load_local_env_file()
        self.api_key = os.getenv("STORYWEAVER_API_KEY") or os.getenv("OPENAI_API_KEY")
        self.base_url = (
            os.getenv("STORYWEAVER_BASE_URL")
            or os.getenv("OPENAI_BASE_URL")
            or "https://api.openai.com/v1"
        ).rstrip("/")

    def is_configured(self):
        return bool(self.api_key)

    def require_configuration(self):
        if not self.is_configured():
            raise RuntimeError(
                "Cloud API is not configured. Set STORYWEAVER_API_KEY "
                "or OPENAI_API_KEY first."
            )

    def _normalize_max_tokens(self, model, max_tokens):
        normalized = int(max_tokens)
        lowered_model = str(model).lower()

        # Reasoning-oriented models such as o4-mini may spend small budgets on
        # reasoning tokens and return an empty content string. Reserve a higher
        # floor so Algorithm A can get actual text back from compatible providers.
        if lowered_model.startswith("o4") or lowered_model.startswith("o3"):
            return max(normalized, 300)

        return normalized

    def chat_completion(self, model, messages, temperature=0.2, max_tokens=256):
        self.require_configuration()

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": self._normalize_max_tokens(model, max_tokens),
        }

        req = request.Request(
            url=f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )

        last_error = None
        for attempt in range(3):
            try:
                with request.urlopen(req, timeout=60) as response:
                    body = json.loads(response.read().decode("utf-8"))
                break
            except error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="ignore")
                last_error = RuntimeError(f"Cloud API request failed: HTTP {exc.code} {detail}")
                if exc.code in {429, 500, 502, 503, 504} and attempt < 2:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise last_error from exc
            except error.URLError as exc:
                last_error = RuntimeError(f"Unable to reach the cloud API: {exc.reason}")
                if attempt < 2:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise last_error from exc
        else:
            raise last_error or RuntimeError("Cloud API request failed without a response")

        try:
            return body["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(f"Unexpected cloud API response format: {body}") from exc
