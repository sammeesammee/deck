# Control Deck

Applicazione web locale progettata per controllare in tempo reale i livelli audio di sistema e delle singole applicazioni su ambiente Windows tramite dispositivi connessi alla stessa rete locale.

> **Nota sullo sviluppo:** L'intero codice sorgente di questo progetto è stato prodotto interamente tramite vibecoding (generazione assistita da intelligenza artificiale).

## Architettura e Funzionamento

Il sistema si compone di un backend Python asincrono e di un'interfaccia frontend modulare:

* **Backend (`server.py`, `audio_manager.py`):** Server HTTP e WebSocket basato su `aiohttp`. Interagisce con le API audio di Windows tramite la libreria `pycaw` per rilevare i processi audio attivi e modificarne il volume o lo stato di muto in tempo reale.
* **Frontend (`index.html`, `css/`, `js/`):** Interfaccia client-side sviluppata in HTML, CSS e JavaScript vanilla. Comunica in modo bidirezionale con il server tramite WebSocket per sincronizzare lo stato dei canali audio e inviare comandi di regolazione.
* **Script di gestione (`start_deck.bat`, `start_hidden.vbs`, `stop_deck.bat`):** Script di sistema per avviare il server con console visibile, avviarlo in background senza finestre attive o terminare il processo.

## Requisiti e Avvio

1. **Requisiti:** Sistema operativo Windows 10/11, Python 3.x e le dipendenze `aiohttp`, `pycaw`, `comtypes`.
2. **Esecuzione:** Avviare il server tramite `start_hidden.vbs` (background) o `start_deck.bat` (console).
3. **Accesso:** Raggiungere l'interfaccia via browser all'indirizzo `http://<IP_LOCALE_PC>:8080`.