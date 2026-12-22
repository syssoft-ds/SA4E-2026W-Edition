"""Mock-LLM-Proxy (Aufgabe 6): feste, vorhersagbare Antworten, kein echtes LLM nötig.

Wurde nachträglich als neues Plugin hinzugefügt. Um ihn zu benutzen, ändert man nur die Konfiguration:
"llm": {"component": "plugins.mock_proxy:MockLLMProxy"}
"""

from translator.abstractions import LLMProxy


class MockLLMProxy(LLMProxy):
    def __init__(self, prefix="[mock] "):
        self.prefix = prefix

    def complete(self, prompt, system=None):
        # für denselben Prompt kommt immer dieselbe Antwort
        return self.prefix + prompt
