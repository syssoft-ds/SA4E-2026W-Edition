"""Startet eine Dienst-Instanz:  python -m translator <config.json>

Das ist die einzige Stelle, an der alles zusammengesteckt wird: Konfiguration lesen,
die Komponenten mit dem Loader erzeugen und sie in den Dienst injizieren.
"""

import logging
import sys

from translator.abstractions import InputChannel, LLMProxy, OutputChannel
from translator.config import load_config
from translator.errors import ChannelError, ComponentError, ConfigError
from translator.loader import create_component
from translator.service import TranslationService


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        datefmt="%H:%M:%S")
    if len(sys.argv) != 2:
        print("Aufruf: python -m translator <config.json>")
        return 1

    try:
        config = load_config(sys.argv[1])
        input_channel = create_component(config["input"], InputChannel, "input")
        output_channel = create_component(config["output"], OutputChannel, "output")
        llm = create_component(config["llm"], LLMProxy, "llm")
    except (ConfigError, ComponentError) as e:
        logging.error("%s: %s", type(e).__name__, e)
        return 1

    logging.info("Eingang: %s, Ausgang: %s, LLM: %s", config["input"]["component"],
                 config["output"]["component"], config["llm"]["component"])

    service = TranslationService(config["targetLanguage"], input_channel, output_channel, llm)
    try:
        service.run()
    except ChannelError as e:  # z. B. wenn der Port schon belegt ist
        logging.error("ChannelError: %s", e)
        return 1
    except KeyboardInterrupt:
        logging.info("Dienst beendet")
    return 0


if __name__ == "__main__":
    sys.exit(main())
