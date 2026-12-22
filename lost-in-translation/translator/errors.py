"""Eigene Fehlerklassen, damit man im Log sieht, welche Art von Fehler passiert ist."""


class ConfigError(Exception):
    """Die Konfigurationsdatei fehlt oder ist unvollständig."""


class ComponentError(Exception):
    """Eine Komponente aus der Konfiguration konnte nicht geladen oder erzeugt werden."""


class MessageError(Exception):
    """Eine empfangene Nachricht ist kein gültiges JSON oder ein Attribut fehlt."""


class ChannelError(Exception):
    """Eine Nachricht konnte nicht empfangen oder gesendet werden."""


class LLMError(Exception):
    """Das LLM ist nicht erreichbar oder hat keine brauchbare Antwort geliefert."""
