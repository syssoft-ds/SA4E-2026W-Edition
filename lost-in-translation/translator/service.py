"""Anwendungslogik des Übersetzungsdienstes.

Der Dienst benutzt nur die Abstraktionen InputChannel, OutputChannel und LLMProxy.
Die konkreten Objekte werden außerhalb erzeugt und dem Konstruktor übergeben
(Dependency Injection). Der Dienst erzeugt sie nie selbst.
"""

import logging

from translator.errors import ChannelError, LLMError, MessageError
from translator.message import Message

# Die Anweisung an das LLM bleibt auf Englisch: Sie ist kein Kommentar, sondern Teil der
# Funktion, und Sprachmodelle befolgen englische Anweisungen am zuverlässigsten.
SYSTEM_PROMPT = ("You are a translator. Translate the text of the user from the language "
                 "'{source}' into the language '{target}' (BCP 47 language codes). "
                 "Answer only with the translation, without explanations.")


class TranslationService:
    def __init__(self, target_language, input_channel, output_channel, llm):
        self.target_language = target_language
        self.input_channel = input_channel
        self.output_channel = output_channel
        self.llm = llm

    def run(self):
        """Wartet auf Nachrichten und verarbeitet sie, bis Strg+C gedrückt wird."""
        self.output_channel.start()
        self.input_channel.start()
        logging.info("Dienst bereit, Zielsprache: %s", self.target_language)
        try:
            while True:
                data = self.input_channel.receive(timeout=1)
                if data is not None:
                    self.process(data)
        finally:
            self.input_channel.stop()
            self.output_channel.stop()

    def process(self, data):
        """Verarbeitet eine Nachricht. Wenn etwas schiefgeht, wird die Nachricht nicht weitergeleitet."""
        try:
            incoming = Message.from_json(data)
            translated_text = self.translate(incoming)
            outgoing = Message(incoming.id, self.target_language, translated_text)
            self.output_channel.send(outgoing.to_json(), outgoing.id)
        except (MessageError, LLMError, ChannelError) as e:
            logging.error("%s: %s -> Nachricht NICHT weitergeleitet", type(e).__name__, e)
            return

        logging.info("id %s: %s -> %s\n    ein: %s\n    aus: %s",
                     outgoing.id, incoming.language, outgoing.language, incoming.text, outgoing.text)

    def translate(self, message):
        """Baut die Anfrage an das LLM und prüft dessen Antwort."""
        system = SYSTEM_PROMPT.format(source=message.language, target=self.target_language)
        answer = self.llm.complete(message.text, system)
        if answer is None or answer.strip() == "":
            raise LLMError("das LLM hat eine leere Antwort geliefert")
        return answer.strip()
