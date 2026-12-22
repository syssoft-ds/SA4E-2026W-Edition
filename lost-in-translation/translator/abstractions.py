"""Die drei Abstraktionen, von denen der Übersetzungsdienst abhängt.

Der Dienst kennt nur diese Klassen. Die konkreten Umsetzungen liegen im Ordner
plugins und werden in der Konfigurationsdatei ausgewählt.
"""

from abc import ABC, abstractmethod


class InputChannel(ABC):
    """Empfängt Nachrichten (UTF-8-JSON als Bytes) von irgendwoher."""

    def start(self):
        pass

    @abstractmethod
    def receive(self, timeout):
        """Gibt die nächste Nachricht als Bytes zurück oder None, wenn in timeout Sekunden nichts kam."""

    def stop(self):
        pass


class OutputChannel(ABC):
    """Verschickt Nachrichten (UTF-8-JSON als Bytes) irgendwohin."""

    def start(self):
        pass

    @abstractmethod
    def send(self, data, message_id):
        """Verschickt eine Nachricht. Löst ChannelError aus, wenn das nicht klappt."""

    def stop(self):
        pass


class LLMProxy(ABC):
    """Zugriff auf ein Large Language Model. Nicht nur für Übersetzungen, jeder Prompt ist möglich."""

    @abstractmethod
    def complete(self, prompt, system=None):
        """Schickt einen Prompt (und optional eine System-Anweisung) und gibt den Antworttext zurück.
        Löst LLMError aus, wenn das LLM nicht benutzt werden kann."""
