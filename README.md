# PartialsLab

Narzędzie w Pythonie (`PySide6`) do analizy widmowej, edycji składowych sinusoidalnych (McAulay–Quatieri) oraz eksportu danych m.in. do SDIF, JSON i formatów tekstowych pod OpenMusic.

## Uruchomienie

python -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py

## Eksport danych

- SDIF (`1NVT` / `1TRC`)
- OM JSON (`times`, `freqs`, `amps`, `phases`)
- TXT (kolumny pod dalsze przetwarzanie, np. `TEXTFILE` w OpenMusic)
