"""Datei-Kanäle: eine Nachricht pro .json-Datei."""

import logging
import re
import time
from pathlib import Path

from translator.abstractions import InputChannel, OutputChannel
from translator.errors import ChannelError


class FileInputChannel(InputChannel):
    """Liest *.json-Dateien aus einem Ordner. Eine gelesene Datei wird nach 'processed' verschoben."""

    def __init__(self, directory):
        self.directory = Path(directory)
        self.processed = self.directory / "processed"

    def start(self):
        self.processed.mkdir(parents=True, exist_ok=True)
        logging.info("warte auf Dateien in %s", self.directory)

    def receive(self, timeout):
        files = sorted(self.directory.glob("*.json"))
        if not files:
            time.sleep(timeout)
            return None

        path = files[0]
        try:
            data = path.read_bytes()
            path.replace(self.processed / path.name)  # damit sie nicht zweimal gelesen wird
        except OSError as e:  # z. B. wenn die Datei gerade noch kopiert wird
            logging.warning("kann %s noch nicht lesen: %s", path.name, e)
            time.sleep(timeout)
            return None

        logging.info("Datei %s gelesen", path.name)
        return data


class FileOutputChannel(OutputChannel):
    """Schreibt jede Nachricht nach <directory>/<id>.json."""

    def __init__(self, directory):
        self.directory = Path(directory)

    def start(self):
        self.directory.mkdir(parents=True, exist_ok=True)

    def send(self, data, message_id):
        file_name = re.sub(r"[^\w.-]", "_", message_id) + ".json"  # nur sichere Zeichen im Dateinamen
        path = self.directory / file_name
        try:
            path.write_bytes(data)
        except OSError as e:
            raise ChannelError(f"kann {path} nicht schreiben: {e}")
        logging.info("Datei %s geschrieben", path)
