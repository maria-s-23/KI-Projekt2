# Orbital Watch – Space Debris Alert (Python)

Dieses kleine Programm löst **Challenge 1** und **Challenge 2** aus der Aufgabenstellung.

## Voraussetzungen

- Python 3.10+ (keine externen Libraries)

## Dateien

- `main.py`: Implementierung
- `space_debris_positions.csv`: muss im Projektordner liegen (oder per Argument übergeben werden)

Die CSV benötigt eine Header-Zeile und Spalten für:

- Latitude: `latitude` oder `lat`
- Longitude: `longitude` oder `lon`/`lng`/`long`
- Altitude (in **Meter**): `altitude` oder `alt`/`height`/`h`/`msl`

Latitude/Longitude werden im DMS-Format erwartet, z.B. `11°37'44N`.

## Ausführen

Im Projektordner:

```bash
python main.py
```

Oder mit Pfad:

```bash
python main.py path/to/space_debris_positions.csv
```

## Erwartete Kontrollwerte

- Challenge 1: `2436297.459044`
- Challenge 2: `-359776.16973`

