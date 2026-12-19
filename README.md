# dockerclean

Sicherer Docker-Speicher-Wächter für Linux-Server. Zeigt das exakte Sparpotenzial über Images, Container, Volumes und Build-Caches als Tabelle an und räumt im `--auto`-Modus ausschließlich Ressourcen auf, die länger als X Tage ungenutzt sind.

## Features
- Standardmäßig sicherer **Analyse-/Dry-Run-Modus** (löscht nichts ohne `--auto`)
- Zeitbasierte Bereinigung via `--days` (Standard: 14 Tage)
- Verwaiste Volumes werden nur mit explizitem `--volumes`-Flag angefasst
- Optionaler Discord-Report + fertiger `systemd`-Timer für wöchentliche Wartung

## Quick Start
```bash
# Nur Speicherverbrauch & Sparpotenzial analysieren
python3 dockerclean.py

# Ungenutzte Images, Container & Build-Cache älter als 14 Tage löschen
python3 dockerclean.py --auto --days 14

# Inklusive verwaister Volumes
python3 dockerclean.py --auto --days 14 --volumes
```
