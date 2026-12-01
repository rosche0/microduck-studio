# Assistente Microduck

Apri **Assistente** in Studio. **Installa modelli** installa le dipendenze Windows e controlla i pesi con SHA-256. Lo stesso percorso si avvia con **Installa-Assistente.cmd**. Il download dei modelli occupa circa 563 MB. I modelli si riusano anche senza connessione.

| Funzione | Motore |
|---|---|
| Trascrizione italiana | Whisper small multilingue in CTranslate2, int8 su CPU |
| Risposta acustica | Quattro WAV di emozioni originali Pollen, mono a 48 kHz |
| Oggetti e persone | YOLOX COCO dagli RGB importati o dalla camera del gemello |
| Associazione di volti | YuNet e SFace, con profili aggiunti esplicitamente dall'interfaccia |
| Palla MuJoCo | Colore e forma nella scena Palla, calibrati sull'oggetto originale del modello Pollen |

**Parla** acquisisce fino a 12 secondi dal dispositivo di ingresso Windows. **Apri audio** trascrive un file locale. **Camera del gemello** analizza un fotogramma alla volta e **Apri immagine** analizza una foto scelta dall'utente. La cronologia dei comandi e i vettori dei volti si salvano in `.runtime/assistant/assistant.sqlite3`. I fotogrammi e l'audio del microfono rimangono in memoria durante l'elaborazione. Le foto di registrazione servono a estrarre il vettore facciale e il database memorizza nome e vettore.

L'abilitazione del movimento vale nel gemello digitale. Frasi intere come **Vai avanti**, **Cammina veloce**, **Guarda a destra**, **Siediti**, **Alzati**, **Apri il becco** e **Fermati** passano a richieste tipizzate. Il controller verifica coppia e postura e rinnova comandi con 400 ms di validità entro la durata massima dell'azione. La marcia vocale dura 1,8 s simulati. **Ferma il gemello** disarma il canale dell'assistente e azzera il movimento.

| Evento | File originale | Durata |
|---|---|---:|
| Conferma di un comando accettato | `yes.wav` | 0,800 s |
| Errore o comando bloccato | `no.wav` | 1,470 s |
| Felicità, per esempio con «bravo» | `laugh.wav` | 2,422 s |
| Curiosità, per esempio con «cosa vedi?» | `curious.wav` | 1,424 s |

**Ascolta verso** riproduce il file scelto dal menu. La riproduzione blocca una nuova acquisizione dal microfono. I WAV sono quelli distribuiti con le emozioni di `robotd`, con hash del commit Pollen verificati. La mappa dei quattro eventi è di Studio. Le trascrizioni e gli esiti visibili appartengono alla diagnostica dell'app. [Emozioni e versi Pollen](https://github.com/pollen-robotics/microduck/blob/1f24c194a72783e678b92df03f457db601e51544/docs/robot/cheatsheet.md#emotions) · [Descrizione delle risposte non verbali](https://pollen-robotics.com/microduck/blog/introducing-microduck/)

Il controllo mantiene le interfacce già collaudate del gemello. La verifica corrente copre MuJoCo su Windows, i dispositivi audio del PC e le immagini di prova. Il riconoscimento su volti registrati è una stima di somiglianza usata per etichettare le immagini. Domotica, apprendimento continuo e addestramento da dimostrazioni restano attività distinte. [Intenti ufficiali e autonomia del Microduck](https://github.com/pollen-robotics/microduck/blob/1f24c194a72783e678b92df03f457db601e51544/docs/design/autonomous.md)

## Riproduzione delle prove

1. Installa i modelli da Studio o esegui `python -m ai.install`.
2. Esegui `python -m ai.fixtures` per acquisire i campioni pubblici con hash vincolati.
3. Esegui `python -m ai.verify_assistant --fixtures runs/assistant-fixtures`. Aggiungi `--audio-device` per acquisire 250 ms senza registrazione su disco e riprodurre i quattro versi.
4. Verifica l'interfaccia con `python -m tests.verify_assistant_desktop --fixtures runs/assistant-fixtures`.

## Fonti

- Whisper small MIT per il riconoscimento su CPU. [Whisper small](https://huggingface.co/Systran/faster-whisper-small)
- YOLOX, YuNet e SFace con licenze per modello. [OpenCV Zoo](https://github.com/opencv/opencv_zoo)
- Tre registrazioni italiane FLEURS CC BY 4.0 e una registrazione di comando pubblicata su Tatoeba da NM1. [Google FLEURS](https://huggingface.co/datasets/google/fleurs) · [Comando umano Tatoeba](https://tatoeba.org/en/sentences/show/1316963)
- Immagini di esempio di detezione e riconoscimento acquisite al momento del collaudo. [Campione COCO](https://huggingface.co/datasets/huggingface/documentation-images/blob/447a7d2cbebe792590e88469dd79279323aa7721/coco_sample.png) · [Esempi dei volti](https://github.com/ageitgey/face_recognition/tree/9f3061aaeed9a8756d2c970f5dfe066617a8281d/examples)
