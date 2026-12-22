# Lost in Translation – SA4E Übung 1

Übersetzungsdienst in Python. Jede laufende Instanz empfängt eine JSON-Nachricht, übersetzt
den Text mit einem LLM und leitet das Ergebnis weiter. Mehrere Instanzen hintereinander
bilden eine Übersetzungs-Pipeline.

**Voraussetzungen**
- Python 3.10 oder neuer (getestet mit 3.12.10 unter Windows). Es wird nur die Standardbibliothek benutzt, also ist kein `pip install` und kein Build-Schritt nötig.
- [Ollama](https://ollama.com) (getestet mit 0.40.22) mit dem Modell `qwen2.5:7b`: `ollama pull qwen2.5:7b`

Alle Befehle sind für die Windows-PowerShell gedacht und müssen **in diesem Ordner** (`lost-in-translation`) ausgeführt werden.
Unter Linux/macOS heißt der Befehl `python3` statt `python`, und statt `Copy-Item` nimmt man `cp`.

## Projektstruktur

```
translator/          Anwendungslogik und Kompositionsmechanismus
  abstractions.py    InputChannel, OutputChannel, LLMProxy
  message.py         Nachrichtenformat und Prüfung
  config.py          Konfiguration lesen und prüfen
  loader.py          selbstgebauter Loader (dynamisches Laden mit importlib)
  service.py         TranslationService (Anwendungslogik)
  errors.py          eigene Fehlerklassen
  __main__.py        Start: python -m translator <config.json>
plugins/             konkrete Komponenten, werden nur über die Konfiguration geladen
  file_channels.py   FileInputChannel, FileOutputChannel
  http_channels.py   HttpInputChannel, HttpOutputChannel
  ollama_proxy.py    OllamaProxy
  mock_proxy.py      MockLLMProxy
configs/             Beispielkonfigurationen (einzelne Instanz + Pipeline)
experiment/input/    die 5 Texte für das Experiment
experiment/output/   die Ergebnisse des Experiments
samples/             eine gültige und zwei ungültige Nachrichten zum Testen
```

Der Ordner `runtime/` (Ein- und Ausgabeordner der Dienste) entsteht erst beim Ausführen und gehört nicht zur Abgabe.

## Softwarearchitektur

```mermaid
classDiagram
    class Main {
        liest die Konfiguration
        erzeugt Komponenten mit dem Loader
        injiziert sie in den Dienst
    }
    class Loader {
        create_component(section, expected_type, role)
    }
    class TranslationService {
        target_language
        run()
        process(data)
        translate(message)
    }
    class InputChannel {
        <<abstract>>
        start()
        receive(timeout)
        stop()
    }
    class OutputChannel {
        <<abstract>>
        start()
        send(data, message_id)
        stop()
    }
    class LLMProxy {
        <<abstract>>
        complete(prompt, system)
    }
    Main ..> Loader : benutzt
    Main ..> TranslationService : injiziert Komponenten
    TranslationService --> InputChannel
    TranslationService --> OutputChannel
    TranslationService --> LLMProxy
    InputChannel <|-- FileInputChannel
    InputChannel <|-- HttpInputChannel
    OutputChannel <|-- FileOutputChannel
    OutputChannel <|-- HttpOutputChannel
    LLMProxy <|-- OllamaProxy
    LLMProxy <|-- MockLLMProxy
```

- **TranslationService** enthält die Anwendungslogik. Der Dienst wartet auf eine Nachricht und prüft sie.
  Die Quellsprache nimmt er aus der Nachricht, die Zielsprache aus der Konfiguration. Dann baut er die
  Anfrage an das LLM, prüft die Antwort, baut daraus die neue Nachricht und verschickt sie.
  Er kennt nur die drei Abstraktionen, nie die konkreten Klassen.
- **InputChannel / OutputChannel** empfangen und verschicken Nachrichten als Bytes (UTF-8-JSON).
  Der gesamte technikspezifische Code (Dateien, HTTP) steckt in diesen Komponenten.
- **LLMProxy** versteckt, wie auf ein LLM zugegriffen wird. Er hat nur eine allgemeine Methode,
  `complete(prompt, system)`. Er ist also nicht speziell für Übersetzungen gebaut und könnte auch woanders verwendet werden.
- **`__main__.py`** ist die einzige Stelle, an der alles zusammengesteckt wird.

Der Dienst erzeugt seine Komponenten nicht selbst, er bekommt sie über den Konstruktor
(Dependency Injection). Welche Komponenten benutzt werden, entscheidet die Konfiguration
und nicht der Dienst (Inversion of Control).

## Komposition der Komponenten

In der Konfiguration wird jede Komponente als `"modul:Klassenname"` plus Parameter angegeben:

```json
"llm": {
  "component": "plugins.ollama_proxy:OllamaProxy",
  "parameters": {"model": "qwen2.5:7b", "endpoint": "http://127.0.0.1:11434"}
}
```

`create_component()` in `loader.py` macht dann Folgendes:

1. Es lädt das Modul zur Laufzeit mit `importlib.import_module("plugins.ollama_proxy")`.
2. Es holt die Klasse über ihren Namen mit `getattr(module, "OllamaProxy")`.
3. Es prüft mit `issubclass`, ob die Klasse die erwartete Abstraktion umsetzt (hier `LLMProxy`).
4. Es erzeugt das Objekt mit den Parametern aus der Konfiguration: `OllamaProxy(**parameters)`.

Danach übergibt `__main__.py` die drei Objekte an den Konstruktor von `TranslationService`.

Der Loader kennt keine konkrete Klasse und braucht deshalb kein if/else für jede Komponente.

**Neue Komponente hinzufügen:** Man schreibt eine Klasse, die von `InputChannel`, `OutputChannel` oder
`LLMProxy` erbt, legt die Datei in `plugins/` und trägt sie in eine Konfiguration ein. Keine vorhandene Datei muss geändert werden.

**Aufgabe 6 – MockLLMProxy:** Der Mock wurde genau so als zusätzliches Plugin hinzugefügt:

1. `plugins/mock_proxy.py` mit `class MockLLMProxy(LLMProxy)` anlegen. Er antwortet immer mit `prefix + prompt`.
2. In der Konfiguration `"llm": {"component": "plugins.mock_proxy:MockLLMProxy"}` eintragen
   (siehe `configs/single-mock.json`; die Datei unterscheidet sich von `configs/single-ollama.json` nur im `llm`-Teil).
3. Den Dienst mit dieser Konfiguration starten.

Der Dienst, der Loader und die anderen Komponenten wurden dafür nicht verändert.

## Kommunikationstechnologien

Alle Kanäle benutzen das Nachrichtenformat aus der Aufgabe: ein UTF-8-JSON-Objekt mit
`id`, `language` (BCP 47) und `text`. Der Dienst leitet nur diese drei Attribute weiter.

**Dateien** (`plugins.file_channels`)
- `FileInputChannel(directory)` liest jede `*.json`-Datei in `directory`, eine Nachricht pro Datei,
  in alphabetischer Reihenfolge. Nach dem Lesen wird die Datei nach `directory/processed/` verschoben,
  damit sie nicht noch einmal gelesen wird. Das passiert auch bei ungültigen Dateien; der Fehler steht dann im Log.
- `FileOutputChannel(directory)` schreibt jede Nachricht nach `directory/<id>.json`. Zeichen in der id,
  die keine Buchstaben, Ziffern, `.`, `_` oder `-` sind, werden durch `_` ersetzt.

**HTTP** (`plugins.http_channels`)
- `HttpInputChannel(port, host="127.0.0.1", path="/messages")` startet einen kleinen HTTP-Server.
- `HttpOutputChannel(url, timeout=30)` schickt jede Nachricht an `url`.
- Konvention: `POST http://<host>:<port>/messages`, der Body ist die JSON-Nachricht, mit dem
  Header `Content-Type: application/json; charset=utf-8`. Eine Nachricht pro Request.
- Der Empfänger antwortet mit `202 Accepted`, das heißt, die Nachricht wird danach verarbeitet. Ein falscher
  Pfad bekommt `404`. Ungültige Nachrichten werden auch mit 202 angenommen, aber vom Dienst abgelehnt;
  der Fehler steht dann im Log des empfangenden Dienstes.
- Für Dienste auf verschiedenen Rechnern: `"host": "0.0.0.0"` setzen und in der `url` die IP-Adresse des anderen Rechners verwenden.

Beispiel, um eine Nachricht von Hand zu schicken:
```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8102/messages -ContentType "application/json; charset=utf-8" -InFile samples/message.json
```

## LLM-Anbindung

- **`OllamaProxy`** benutzt die HTTP-Schnittstelle von Ollama (`POST <endpoint>/api/generate` mit `model`, `prompt`,
  `system`, `"stream": false` und `options`) und gibt das Feld `response` der Antwort zurück.
  Parameter:
  - `model` (Pflicht)
  - `endpoint` (Standard `http://127.0.0.1:11434`)
  - `timeout` (Standard 300 Sekunden, weil die erste Antwort lange dauern kann, während das Modell geladen wird)
  - `options` (wir benutzen `{"temperature": 0, "seed": 42}`, damit die Ergebnisse wiederholbar sind)
- **`MockLLMProxy`** braucht kein LLM. Er gibt `prefix + prompt` zurück und hat einen Parameter, `prefix` (Standard `"[mock] "`).
- Die Anweisung an das LLM (`SYSTEM_PROMPT` in `service.py`) ist auf Englisch, weil Sprachmodelle englische Anweisungen am zuverlässigsten befolgen.
- **Zugangsdaten:** Ein lokales Ollama braucht keine. API-Keys dürfen nie im Code oder in einer Konfigurationsdatei stehen.

## Konfiguration und Ausführung

Eine Konfigurationsdatei enthält die Zielsprache und die drei Komponenten:

```json
{
  "targetLanguage": "fr",
  "input":  {"component": "modul:Klassenname", "parameters": {}},
  "output": {"component": "modul:Klassenname", "parameters": {}},
  "llm":    {"component": "modul:Klassenname", "parameters": {}}
}
```

Relative Pfade beziehen sich auf den Ordner, aus dem der Dienst gestartet wird. Derselbe Code
kann mehrmals mit verschiedenen Konfigurationsdateien gestartet werden. Ein Dienst wird mit
`python -m translator <config.json>` gestartet und mit `Strg+C` beendet.

**Einzelne Instanz** (Dateien rein und raus):
```powershell
python -m translator configs/single-mock.json      # oder configs/single-ollama.json
# zweites Fenster:
Copy-Item samples/message.json runtime/single/input/
# Ergebnis: runtime/single/output/<id>.json
```

**Pipeline (Aufgabe 7):** drei unabhängige Prozesse, Datei → HTTP → HTTP → Datei

```
runtime/pipeline/input/*.json
  -> Dienst 1 en->ja (configs/pipeline/1-en-ja.json)
  -> HTTP 127.0.0.1:8102 -> Dienst 2 ja->fr (configs/pipeline/2-ja-fr.json)
  -> HTTP 127.0.0.1:8103 -> Dienst 3 fr->en (configs/pipeline/3-fr-en.json)
  -> runtime/pipeline/output/<id>.json
```

Ein PowerShell-Fenster pro Dienst, mit dem letzten Dienst anfangen, damit jeder Empfänger schon läuft:
```powershell
python -m translator configs/pipeline/3-fr-en.json   # Fenster 1
python -m translator configs/pipeline/2-ja-fr.json   # Fenster 2
python -m translator configs/pipeline/1-en-ja.json   # Fenster 3
Copy-Item experiment/input/*.json runtime/pipeline/input/   # Fenster 4
```

## Fehlerbehandlung

| Situation | Verhalten |
|---|---|
| Konfigurationsdatei fehlt, ist kein gültiges JSON, `targetLanguage` oder eine Komponente fehlt | Dienst startet nicht, `ConfigError` mit Grund |
| Komponente kann nicht geladen werden (Modul oder Klasse nicht gefunden, Klasse setzt die Abstraktion nicht um, falsche Parameter) | Dienst startet nicht, `ComponentError` mit Grund |
| Port schon belegt | Dienst startet nicht, `ChannelError` |
| Nachricht ist kein gültiges UTF-8-JSON | `MessageError`, Nachricht wird nicht weitergeleitet |
| Pflichtattribut fehlt oder ist leer | `MessageError`, Nachricht wird nicht weitergeleitet |
| Ollama nicht erreichbar oder antwortet mit einem Fehler | `LLMError`, Nachricht wird nicht weitergeleitet |
| Leere Antwort vom LLM | `LLMError`, Nachricht wird nicht weitergeleitet |
| Nächster Dienst nicht erreichbar | `ChannelError`, Nachricht wird nicht weitergeleitet |

Fehler beim Verarbeiten einer Nachricht werden mit `-> Nachricht NICHT weitergeleitet` ins Log geschrieben.
Der Dienst läuft weiter und wartet auf die nächste Nachricht. Fehlgeschlagene Nachrichten werden nicht erneut versucht.

Ausprobiert mit `configs/single-ollama.json`: zuerst eine kaputte JSON-Datei (`samples/invalid-json.json`, schließende
Klammer fehlt), dann eine Nachricht ohne `text` (`samples/missing-text.json`), dann eine gültige Nachricht
(`samples/message.json`), während Ollama beendet war. In allen drei Fällen kam eine verständliche Fehlermeldung,
und es wurde keine Ausgabedatei geschrieben, also nichts weitergeleitet:

```
15:07:14 INFO Eingang: plugins.file_channels:FileInputChannel, Ausgang: plugins.file_channels:FileOutputChannel, LLM: plugins.ollama_proxy:OllamaProxy
15:07:14 INFO warte auf Dateien in runtime\single\input
15:07:14 INFO Dienst bereit, Zielsprache: de
15:07:30 INFO Datei invalid-json.json gelesen
15:07:30 ERROR MessageError: Nachricht ist kein gültiges UTF-8-JSON: Expecting ',' delimiter: line 5 column 1 (char 136) -> Nachricht NICHT weitergeleitet
15:08:12 INFO Datei missing-text.json gelesen
15:08:12 ERROR MessageError: Pflichtattribut 'text' fehlt -> Nachricht NICHT weitergeleitet
15:08:53 INFO Datei message.json gelesen
15:08:55 ERROR LLMError: Ollama ist unter http://127.0.0.1:11434 nicht erreichbar: <urlopen error [WinError 10061] Es konnte keine Verbindung hergestellt werden, da der Zielcomputer die Verbindung verweigerte> -> Nachricht NICHT weitergeleitet
15:09:35 INFO Dienst beendet
```

## Validierung und Ergebnisse

**Mock-Test (Aufgabe 6)**

Dienst mit `configs/single-mock.json` gestartet, danach `samples/message.json` nach `runtime/single/input/` kopiert:

```
14:32:31 INFO Eingang: plugins.file_channels:FileInputChannel, Ausgang: plugins.file_channels:FileOutputChannel, LLM: plugins.mock_proxy:MockLLMProxy
14:32:31 INFO warte auf Dateien in runtime\single\input
14:32:31 INFO Dienst bereit, Zielsprache: de
14:33:43 INFO Datei message.json gelesen
14:33:43 INFO Datei runtime\single\output\550e8400-e29b-41d4-a716-446655440000.json geschrieben
14:33:43 INFO id 550e8400-e29b-41d4-a716-446655440000: en -> de
    ein: The early bird catches the worm.
    aus: [mock] The early bird catches the worm.
14:35:49 INFO Dienst beendet
```

Ergebnisdatei `runtime/single/output/550e8400-e29b-41d4-a716-446655440000.json`:

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "language": "de",
  "text": "[mock] The early bird catches the worm."
}
```

Der Mock wurde nur über die Konfiguration ausgewählt, konfiguriert (`prefix`) und in den Dienst injiziert.
Dienst, Loader und die anderen Komponenten blieben unverändert. Die `id` ist gleich geblieben, die Sprache wurde auf `de` gesetzt.

**Pipeline (Aufgabe 7)**

Drei unabhängige Prozesse in drei PowerShell-Fenstern, gestartet in der Reihenfolge Dienst 3 → Dienst 2 → Dienst 1,
danach `Copy-Item experiment/input/*.json runtime/pipeline/input/`. Alle 5 Nachrichten waren nach etwa 10 Sekunden
durch die Pipeline (14:55:09 erste Datei gelesen, 14:55:18 letzte Datei geschrieben).

- Start und Ende sind Dateien, dazwischen läuft die Kommunikation über HTTP.
- Jeder Dienst wechselt die Sprache (en → ja → fr → en), am Ende ist die Sprache wieder `en`.
- Die `id` bleibt bei jeder Nachricht über alle drei Dienste gleich.
- Alle Übersetzungen kommen vom echten LLM (`qwen2.5:7b` über Ollama).

Dienst 1 (en → ja, `configs/pipeline/1-en-ja.json`):
```
14:54:51 INFO Eingang: plugins.file_channels:FileInputChannel, Ausgang: plugins.http_channels:HttpOutputChannel, LLM: plugins.ollama_proxy:OllamaProxy
14:54:51 INFO warte auf Dateien in runtime\pipeline\input
14:54:51 INFO Dienst bereit, Zielsprache: ja
14:55:09 INFO Datei 01-simple.json gelesen
14:55:11 INFO Nachricht b62d1e5e-90e2-4f91-8130-13db0bf02f21 an http://127.0.0.1:8102/messages gesendet (HTTP 202)
14:55:11 INFO id b62d1e5e-90e2-4f91-8130-13db0bf02f21: en -> ja
    ein: The library opens at nine o'clock in the morning and closes at six in the evening.
    aus: 図書館は朝9時から開館し、夕方6時まで開館します。
14:55:11 INFO Datei 02-idiom.json gelesen
14:55:12 INFO Nachricht 1ac97f40-9ff3-426b-93ae-ae82fc744049 an http://127.0.0.1:8102/messages gesendet (HTTP 202)
14:55:12 INFO id 1ac97f40-9ff3-426b-93ae-ae82fc744049: en -> ja
    ein: Break a leg tonight, and don't let the cat out of the bag before the show starts.
    aus: 今夜は運命を破って、公演が始まる前に猫を袋から出さないで。
14:55:12 INFO Datei 03-metaphor.json gelesen
14:55:17 INFO Nachricht 3c4a6082-74e4-4609-abb4-2de903d3884e an http://127.0.0.1:8102/messages gesendet (HTTP 202)
14:55:17 INFO id 3c4a6082-74e4-4609-abb4-2de903d3884e: en -> ja
    ein: Time is a thief that quietly steals our evenings.
    aus: 時間は静かに私たちの夕暮れを盗む贼である。
14:55:17 INFO Datei 04-ambiguous.json gelesen
14:55:17 INFO Nachricht f14555cb-d987-4f14-bc6a-152bbcc3d83e an http://127.0.0.1:8102/messages gesendet (HTTP 202)
14:55:17 INFO id f14555cb-d987-4f14-bc6a-152bbcc3d83e: en -> ja
    ein: I saw the man on the hill with the telescope.
    aus: lescopeで丘にいる男を見ました。
14:55:17 INFO Datei 05-joke.json gelesen
14:55:17 INFO Nachricht a8078e17-d437-4911-a6f0-4592e39a4dc9 an http://127.0.0.1:8102/messages gesendet (HTTP 202)
14:55:17 INFO id a8078e17-d437-4911-a6f0-4592e39a4dc9: en -> ja
    ein: Why don't skeletons fight each other? They don't have the guts.
    aus: なぜ骨はお互いに戦わないのか？ guts（胆）がないからだ。
```

Dienst 2 (ja → fr, `configs/pipeline/2-ja-fr.json`):
```
14:54:34 INFO Eingang: plugins.http_channels:HttpInputChannel, Ausgang: plugins.http_channels:HttpOutputChannel, LLM: plugins.ollama_proxy:OllamaProxy
14:54:34 INFO warte auf HTTP-Nachrichten unter http://127.0.0.1:8102/messages
14:54:34 INFO Dienst bereit, Zielsprache: fr
14:55:11 INFO Nachricht b62d1e5e-90e2-4f91-8130-13db0bf02f21 an http://127.0.0.1:8103/messages gesendet (HTTP 202)
14:55:11 INFO id b62d1e5e-90e2-4f91-8130-13db0bf02f21: ja -> fr
    ein: 図書館は朝9時から開館し、夕方6時まで開館します。
    aus: La bibliothèque ouvre à 9h du matin et reste ouverte jusqu'à 18h.
14:55:17 INFO Nachricht 1ac97f40-9ff3-426b-93ae-ae82fc744049 an http://127.0.0.1:8103/messages gesendet (HTTP 202)
14:55:17 INFO id 1ac97f40-9ff3-426b-93ae-ae82fc744049: ja -> fr
    ein: 今夜は運命を破って、公演が始まる前に猫を袋から出さないで。
    aus: Ce soir, ne libère pas le chat du sac avant que la représentation ne commence.
14:55:17 INFO Nachricht 3c4a6082-74e4-4609-abb4-2de903d3884e an http://127.0.0.1:8103/messages gesendet (HTTP 202)
14:55:17 INFO id 3c4a6082-74e4-4609-abb4-2de903d3884e: ja -> fr
    ein: 時間は静かに私たちの夕暮れを盗む贼である。
    aus: Le temps est un voleur qui enlève nos couchers de soleil dans le silence.
14:55:18 INFO Nachricht f14555cb-d987-4f14-bc6a-152bbcc3d83e an http://127.0.0.1:8103/messages gesendet (HTTP 202)
14:55:18 INFO id f14555cb-d987-4f14-bc6a-152bbcc3d83e: ja -> fr
    ein: lescopeで丘にいる男を見ました。
    aus: J'ai vu un homme sur la colline avec un télescope.
14:55:18 INFO Nachricht a8078e17-d437-4911-a6f0-4592e39a4dc9 an http://127.0.0.1:8103/messages gesendet (HTTP 202)
14:55:18 INFO id a8078e17-d437-4911-a6f0-4592e39a4dc9: ja -> fr
    ein: なぜ骨はお互いに戦わないのか？ guts（胆）がないからだ。
    aus: Pourquoi les os se battent-ils les uns contre les autres ? C'est parce qu'ils n'ont pas de courage (guts).
```

Dienst 3 (fr → en, `configs/pipeline/3-fr-en.json`):
```
14:54:17 INFO Eingang: plugins.http_channels:HttpInputChannel, Ausgang: plugins.file_channels:FileOutputChannel, LLM: plugins.ollama_proxy:OllamaProxy
14:54:17 INFO warte auf HTTP-Nachrichten unter http://127.0.0.1:8103/messages
14:54:17 INFO Dienst bereit, Zielsprache: en
14:55:12 INFO Datei runtime\pipeline\output\b62d1e5e-90e2-4f91-8130-13db0bf02f21.json geschrieben
14:55:12 INFO id b62d1e5e-90e2-4f91-8130-13db0bf02f21: fr -> en
    ein: La bibliothèque ouvre à 9h du matin et reste ouverte jusqu'à 18h.
    aus: The library opens at 9am and remains open until 6pm.
14:55:17 INFO Datei runtime\pipeline\output\1ac97f40-9ff3-426b-93ae-ae82fc744049.json geschrieben
14:55:17 INFO id 1ac97f40-9ff3-426b-93ae-ae82fc744049: fr -> en
    ein: Ce soir, ne libère pas le chat du sac avant que la représentation ne commence.
    aus: Tonight, don't let the cat out of the bag until the performance starts.
14:55:18 INFO Datei runtime\pipeline\output\3c4a6082-74e4-4609-abb4-2de903d3884e.json geschrieben
14:55:18 INFO id 3c4a6082-74e4-4609-abb4-2de903d3884e: fr -> en
    ein: Le temps est un voleur qui enlève nos couchers de soleil dans le silence.
    aus: Time is a thief that steals our sunsets in silence.
14:55:18 INFO Datei runtime\pipeline\output\f14555cb-d987-4f14-bc6a-152bbcc3d83e.json geschrieben
14:55:18 INFO id f14555cb-d987-4f14-bc6a-152bbcc3d83e: fr -> en
    ein: J'ai vu un homme sur la colline avec un télescope.
    aus: I saw a man on the hill with a telescope.
14:55:18 INFO Datei runtime\pipeline\output\a8078e17-d437-4911-a6f0-4592e39a4dc9.json geschrieben
14:55:18 INFO id a8078e17-d437-4911-a6f0-4592e39a4dc9: fr -> en
    ein: Pourquoi les os se battent-ils les uns contre les autres ? C'est parce qu'ils n'ont pas de courage (guts).
    aus: Why do the bones fight against each other? Because they lack courage (guts).
```

Beispiel für eine Eingabe- und die zugehörige Ausgabenachricht (Text 1):

`experiment/input/01-simple.json`
```json
{
  "id": "b62d1e5e-90e2-4f91-8130-13db0bf02f21",
  "language": "en",
  "text": "The library opens at nine o'clock in the morning and closes at six in the evening."
}
```

`experiment/output/b62d1e5e-90e2-4f91-8130-13db0bf02f21.json`
```json
{
  "id": "b62d1e5e-90e2-4f91-8130-13db0bf02f21",
  "language": "en",
  "text": "The library opens at 9am and remains open until 6pm."
}
```

**Experiment (Aufgabe 8)**

Pipeline en → ja → fr → en mit `qwen2.5:7b`. Die Eingabedateien liegen in `experiment/input/`, die
Ergebnisse in `experiment/output/` (nach dem Lauf aus `runtime/pipeline/output/` kopiert). Die Texte selbst sind auf Englisch, weil die Pipeline mit Englisch beginnt und endet.

| # | Art | Original | Japanisch | Französisch | Zurück auf Englisch |
|---|---|---|---|---|---|
| 1 | einfacher Satz | The library opens at nine o'clock in the morning and closes at six in the evening. | 図書館は朝9時から開館し、夕方6時まで開館します。 | La bibliothèque ouvre à 9h du matin et reste ouverte jusqu'à 18h. | The library opens at 9am and remains open until 6pm. |
| 2 | Redewendungen | Break a leg tonight, and don't let the cat out of the bag before the show starts. | 今夜は運命を破って、公演が始まる前に猫を袋から出さないで。 | Ce soir, ne libère pas le chat du sac avant que la représentation ne commence. | Tonight, don't let the cat out of the bag until the performance starts. |
| 3 | Metapher | Time is a thief that quietly steals our evenings. | 時間は静かに私たちの夕暮れを盗む贼である。 | Le temps est un voleur qui enlève nos couchers de soleil dans le silence. | Time is a thief that steals our sunsets in silence. |
| 4 | mehrdeutiger Satz | I saw the man on the hill with the telescope. | lescopeで丘にいる男を見ました。 | J'ai vu un homme sur la colline avec un télescope. | I saw a man on the hill with a telescope. |
| 5 | Witz | Why don't skeletons fight each other? They don't have the guts. | なぜ骨はお互いに戦わないのか？ guts（胆）がないからだ。 | Pourquoi les os se battent-ils les uns contre les autres ? C'est parce qu'ils n'ont pas de courage (guts). | Why do the bones fight against each other? Because they lack courage (guts). |

**Beobachtungen**

1. **Einfacher Satz:** Der Satz bleibt erhalten und ist verständlich, ohne dass Informationen verloren gehen.
   Stilistisch hat sich etwas verändert: Ausgeschriebene Uhrzeiten wurden zu Kurzformen, im Französischen wurde sogar
   das 24-Stunden-Format verwendet. Teilweise wurde die Perspektive des Textes geändert („closes at six“ → „remains open
   until 6pm“), die eigentliche Aussage blieb aber erhalten, sodass keine Verständnisprobleme entstehen.
2. **Redewendungen:** Im Japanischen werden die Redewendungen wörtlich übersetzt und ergeben dadurch keinen Sinn mehr.
   Im Französischen sind Teile der Redewendungen gar nicht mehr vorhanden: „Break a leg“, im Japanischen wörtlich
   etwa „das Schicksal brechen“, ist in der französischen Fassung komplett weggefallen. Daraus lässt sich schließen,
   dass das Modell Redewendungen nicht als solche erkennt.
3. **Metapher:** Die Grundmetapher (die Zeit als Dieb) bleibt erhalten, es entsteht aber eine Bedeutungsverschiebung:
   Aus „evenings“ wurde „sunsets“. Dadurch wird die Aussage poetischer und sagt sogar etwas anderes aus.
   Überraschend ist, dass das Modell ein chinesisches Schriftzeichen (贼) in den japanischen Text mischt, was an sich
   schon problematisch ist.
4. **Mehrdeutiger Satz:** Im Japanischen ist die Mehrdeutigkeit nicht mehr vorhanden, was man am Ende aber nicht mehr
   sieht. Aus „the“ wurde „a“, denn im Japanischen gibt es keine Artikel. Dadurch ging die Information verloren, dass
   ein bestimmter Mann gemeint ist. Überraschend ist außerdem, dass Wörter zerstückelt wurden: Aus „telescope“ wurde
   „lescope“. Der nächste Dienst hat das einfach hingenommen und stillschweigend repariert, nach dem Motto „hat ja
   keiner mitbekommen“.
5. **Witz:** Im Japanischen wird das Wortspiel erklärt, anstatt es als solches zu erhalten, was unschön ist.
   Außerdem wird die Bedeutung umgekehrt: Aus „why don't“ wird „why do“, also das Gegenteil, wodurch der Witz
   unlogisch wird. „guts“ bleibt am Ende wie eine Übersetzer-Fußnote in Klammern stehen, was ebenfalls schade ist.

**Fazit:** Sobald ein Text sprachlich komplexer wird oder sogar Wortwitze enthält, also sobald er in der jeweiligen
Sprache „etwas für den Kopf“ ist, ist die Übersetzung zwar möglich, führt aber in allen unseren Beispielen dazu,
dass Kernelemente verschluckt, verdreht oder missverstanden werden. Daher gilt: Je einfacher ein Text ist, desto
besser lässt er sich übersetzen.

## Nutzung von KI

Diese Lösung wurde mit Hilfe eines KI-Assistenten (Claude) erstellt. Ich habe den Code selbst gelesen und getestet.
Die Beobachtungen im Experiment stammen von mir; beim Verstehen der japanischen Zwischenschritte hat mir die KI geholfen,
weil ich kein Japanisch spreche.
