# Beiträge zu Steervo

Danke für das Interesse. Steervo ist in einer frühen Phase — bevor du Arbeit investierst, lies bitte die folgenden Punkte.

## Contributor License Agreement (CLA)

Steervo wird doppelt lizenziert: öffentlich unter der PolyForm Noncommercial License 1.0.0 und zusätzlich unter einer kommerziellen Lizenz. Damit das zweite möglich ist, braucht das Projekt von dir das Recht, deinen Beitrag unter beiden Lizenzen zu verwenden.

**Für jeden Pull Request ist deshalb die Zustimmung zum [CLA](CLA.md) erforderlich.** Das Eigentum an deinem Code bleibt bei dir — du überträgst keine Rechte, sondern erteilst eine Lizenz.

So läuft es ab:

1. Du eröffnest einen Pull Request.
2. Ein Bot kommentiert und verweist auf das CLA, falls du es noch nicht unterzeichnet hast.
3. Du liest [CLA.md](CLA.md) und schreibst als Kommentar genau diesen Satz:

   ```
   I have read the CLA Document and I hereby sign the CLA
   ```

4. Die Statusprüfung wird grün. Deine Unterschrift wird im Branch `cla-signatures` unter `signatures/version1/cla.json` festgehalten und gilt auch für alle künftigen Beiträge — du machst das nur einmal.

Wenn du dem CLA nicht zustimmen willst, ist das in Ordnung. Issues, Fehlerberichte und Diskussionsbeiträge sind auch ohne CLA willkommen.

## Bevor du etwas baust

Eröffne zuerst ein Issue und beschreibe, was du vorhast. Das Projekt hat eine klare Richtung, und ein fertiger Pull Request, der nicht hineinpasst, ist für beide Seiten verlorene Zeit.

Besonders willkommen sind:

- Fehlerberichte mit nachvollziehbarer Beschreibung
- Verbesserungen an Evaluationen, Kandidaten, Offerten, Kostenplanung und Zugriffsrechten mit nachvollziehbarer Prüfung
- Verbesserungen an Bedienbarkeit und Barrierefreiheit auf Desktop und Mobilgeräten
- Korrekturen an Dokumentation und Übersetzungen

## Was nicht in dieses Repository gehört

- Interne Dokumente, private Quelltexte, lokale Konfiguration, Zugangsdaten oder echte Benutzerdaten.
- Unbenutzte Erweiterungspunkte, Plugin-Schnittstellen und Konfigurationsschalter. Die Anwendung bleibt für ihren beschriebenen Umfang in sich geschlossen.
- Eine öffentliche, dokumentierte Programmierschnittstelle. Für den Datenaustausch gibt es Import und Export.

## Tests

Die Start- und Prüfbefehle stehen in der [README](README.md#prüfen). Benötigt werden ein vorhandenes .NET-11-SDK, Docker Compose und für Browserprüfungen Node.js mit Playwright.

Fachregeln und Zugriffsrechte werden mit automatisierten Tests geprüft, einschliesslich ungültiger Eingaben, gleichzeitiger Änderungen und unzulässiger direkter Requests. Die Integrationstests verwenden eigene Datenbanken auf PostgreSQL 17 und 18. Berechnungsänderungen mit unabhängig hergeleiteten Erwartungen für Zahlungszeitpunkte, Zinseszins, Restschuld und offene Angaben prüfen. Dokumenttests verwenden einen separaten S3-Testserver. Niemals eine Produktivdatenbank als Testinstanz verwenden.

Änderungen an der Oberfläche mit Playwright auf Desktop und Mobilgeräten prüfen. Bei Sortierung und Formularen gehören Tastaturfokus, Scrollposition und erhaltene Eingaben zur Prüfung. Die Browserprüfungen verwenden isolierte Kontexte; Screenshots, Logs und Testdaten unter `.artifacts/` werden nicht eingecheckt.

## Stil

Formatierung und Lesbarkeit sind in [Code-Stil und Lesbarkeit](docs/code-style.md) festgelegt. `./scripts/format.sh` formatiert mit CSharpier und Prettier; `./scripts/format.sh --check` muss vor einem Pull Request fehlerfrei durchlaufen. Aufräumen und inhaltliche Änderung gehören in getrennte Pull Requests.

Code, Kommentare und Datenbankbezeichner bleiben Englisch. Die Oberfläche ist zuerst Deutsch; sichtbare Texte gehören in die Ressourcen unter `src/Steervo.Web/Resources/Ui.resx`.

## Pull Requests, Prüfungen und Versionen

Auf `main` und `release/*` gelangen Änderungen nur über einen Pull Request. Gemergt wird per Squash; der Titel des Pull Requests wird zur Commit-Meldung und bleibt deshalb kurz (höchstens 50 Zeichen).

Jeder Pull Request durchläuft zwei Pflichtprüfungen:

- **build-and-test** führt `scripts/test.sh --browser` aus: Formatierung, Build ohne Warnungen mit gesperrten Abhängigkeiten, alle Tests und die Browserprüfungen. Zusätzlich dürfen die Änderungen keine Leerzeichenfehler enthalten (`git diff --check`).
- **release-label** verlangt genau eines dieser Labels. Es bestimmt die nächste Version:

| Label | Bedeutung | Beispiel nach 0.3.0 |
|---|---|---|
| `release:major` | inkompatible Änderung, etwa an Betrieb, Austauschformat ohne Rückweg oder Konfiguration | 1.0.0 |
| `release:minor` | neue Funktion, kompatibel | 0.4.0 |
| `release:patch` | Fehlerbehebung | 0.3.1 |
| `release:none` | ohne Einfluss auf die Anwendung, etwa Dokumentation oder CI | – |

Der Pull Request muss auf dem aktuellen Stand von `main` sein; so entspricht `main` immer dem geprüften Stand. Wie aus den Labels Images und Releases werden, steht in [Betrieb](docs/operations.md#images-und-versionen).
