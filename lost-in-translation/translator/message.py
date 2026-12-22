"""Das Nachrichtenformat: {"id": ..., "language": ..., "text": ...} als UTF-8-JSON."""

import json
from dataclasses import dataclass

from translator.errors import MessageError

MANDATORY_ATTRIBUTES = ["id", "language", "text"]


@dataclass
class Message:
    id: str
    language: str
    text: str

    @staticmethod
    def from_json(data):
        """Erzeugt eine Message aus empfangenen Bytes. Löst MessageError aus, wenn die Nachricht ungültig ist."""
        try:
            content = json.loads(data.decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise MessageError(f"Nachricht ist kein gültiges UTF-8-JSON: {e}")

        if not isinstance(content, dict):
            raise MessageError("Nachricht muss ein JSON-Objekt sein")
        for attribute in MANDATORY_ATTRIBUTES:
            if attribute not in content:
                raise MessageError(f"Pflichtattribut '{attribute}' fehlt")
            if not isinstance(content[attribute], str) or content[attribute].strip() == "":
                raise MessageError(f"Attribut '{attribute}' muss ein nicht-leerer String sein")

        return Message(content["id"], content["language"], content["text"])

    def to_json(self):
        """Wandelt die Nachricht in UTF-8-JSON-Bytes um. Es werden nur die drei Attribute verschickt, keine Historie."""
        content = {"id": self.id, "language": self.language, "text": self.text}
        return json.dumps(content, ensure_ascii=False, indent=2).encode("utf-8")
