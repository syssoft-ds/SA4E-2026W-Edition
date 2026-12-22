"""Selbstgebauter Kompositionsmechanismus (ohne DI-Framework).

Eine Komponente wird in der Konfiguration als "modul:Klassenname" angegeben, zum Beispiel
"plugins.ollama_proxy:OllamaProxy". Der Loader lädt das Modul erst zur Laufzeit,
holt die Klasse über ihren Namen, prüft, ob sie die erwartete Abstraktion umsetzt,
und erzeugt ein Objekt mit den Parametern aus der Konfiguration.
Der Loader kennt keine einzige konkrete Komponente.
"""

import importlib

from translator.errors import ComponentError


def create_component(section, expected_type, role):
    name = section["component"]
    parameters = section.get("parameters", {})

    if ":" not in name:
        raise ComponentError(f"{role}: '{name}' muss die Form 'modul:Klassenname' haben")
    module_name, class_name = name.split(":", 1)

    # 1. Modul zur Laufzeit laden und die Klasse über ihren Namen holen
    try:
        module = importlib.import_module(module_name)
    except ImportError as e:
        raise ComponentError(f"{role}: Modul '{module_name}' kann nicht geladen werden: {e}")
    if not hasattr(module, class_name):
        raise ComponentError(f"{role}: Modul '{module_name}' hat keine Klasse '{class_name}'")
    component_class = getattr(module, class_name)

    # 2. prüfen, ob die Klasse die erwartete Abstraktion umsetzt
    if not isinstance(component_class, type) or not issubclass(component_class, expected_type):
        raise ComponentError(f"{role}: '{name}' ist kein {expected_type.__name__}")

    # 3. Objekt mit den Parametern aus der Konfiguration erzeugen
    try:
        return component_class(**parameters)
    except Exception as e:
        raise ComponentError(f"{role}: '{name}' kann mit den Parametern {parameters} nicht erzeugt werden: {e}")
