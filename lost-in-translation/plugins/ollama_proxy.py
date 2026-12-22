"""LLM-Proxy für ein Modell, das in Ollama läuft (nutzt die HTTP-Schnittstelle /api/generate)."""

import json
import urllib.error
import urllib.request

from translator.abstractions import LLMProxy
from translator.errors import LLMError


class OllamaProxy(LLMProxy):
    # 127.0.0.1 statt localhost: Unter Windows wird bei localhost zuerst IPv6 probiert,
    # Ollama hört aber nur auf IPv4. Dann dauert jede Anfrage ca. 2 Sekunden länger.
    def __init__(self, model, endpoint="http://127.0.0.1:11434", timeout=300, options=None):
        self.model = model
        self.endpoint = endpoint
        self.timeout = timeout
        self.options = options or {}

    def complete(self, prompt, system=None):
        body = {"model": self.model, "prompt": prompt, "stream": False, "options": self.options}
        if system:
            body["system"] = system
        request = urllib.request.Request(self.endpoint + "/api/generate",
                                         data=json.dumps(body).encode("utf-8"),
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                answer = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise LLMError(f"Ollama hat mit HTTP {e.code} geantwortet: {e.read().decode('utf-8', 'replace')}")
        except (urllib.error.URLError, OSError) as e:
            raise LLMError(f"Ollama ist unter {self.endpoint} nicht erreichbar: {e}")
        except json.JSONDecodeError as e:
            raise LLMError(f"Ollama hat eine ungültige Antwort geschickt: {e}")

        if "response" not in answer:
            raise LLMError("die Antwort von Ollama enthält kein Feld 'response'")
        return answer["response"]
