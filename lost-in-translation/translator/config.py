"""Liest und prüft die Konfigurationsdatei einer Dienst-Instanz."""

import json

from translator.errors import ConfigError


def load_config(path):
    try:
        with open(path, encoding="utf-8-sig") as file:
            config = json.load(file)
    except FileNotFoundError:
        raise ConfigError(f"Konfigurationsdatei nicht gefunden: {path}")
    except json.JSONDecodeError as e:
        raise ConfigError(f"Konfigurationsdatei {path} ist kein gültiges JSON: {e}")

    if not isinstance(config, dict):
        raise ConfigError("die Konfiguration muss ein JSON-Objekt sein")
    if not isinstance(config.get("targetLanguage"), str) or config["targetLanguage"].strip() == "":
        raise ConfigError("'targetLanguage' fehlt in der Konfiguration")

    for role in ["input", "output", "llm"]:
        section = config.get(role)
        if not isinstance(section, dict) or not isinstance(section.get("component"), str):
            raise ConfigError(f"Abschnitt '{role}' mit 'component' fehlt in der Konfiguration")
        if not isinstance(section.get("parameters", {}), dict):
            raise ConfigError(f"'{role}.parameters' muss ein JSON-Objekt sein")

    return config
