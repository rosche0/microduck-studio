# Assistente locale

Apri **Assistente** in Studio. **Installa modelli** installa le dipendenze Windows e controlla i pesi con SHA-256. Lo stesso percorso si avvia con **Installa-Assistente.cmd**. Il primo download pesa circa 3,8 GB, inclusi i pacchetti CUDA. I modelli si riusano anche senza connessione.

| Funzione | Motore |
|---|---|
| Trascrizione italiana | Whisper small multilingue in CTranslate2, int8 su CPU |
| Sintesi vocale | Piper con voce italiana Paola. WAV mono, 22.050 Hz |
| Conversazione | Qwen3-4B Q4_K_M tramite llama.cpp sul loopback Windows. CUDA, con esecuzione CPU disponibile |
| Oggetti e persone | YOLOX COCO dagli RGB importati o dalla camera del gemello |
| Associazione di volti | YuNet e SFace, con profili aggiunti esplicitamente dall'interfaccia |
| Palla MuJoCo | Rilevamento di colore e forma nella scena Palla, calibrato sull'oggetto originale del modello Pollen |

**Parla** acquisisce fino a 12 secondi dal dispositivo di ingresso Windows. **Apri audio** trascrive un file locale. **Leggi le risposte** controlla la riproduzione dal dispositivo predefinito. **Camera del gemello** analizza un fotogramma alla volta. **Apri immagine** analizza una foto scelta dall'utente. La nota, la personalità, la cronologia e i vettori dei volti si salvano in `.runtime/assistant/assistant.sqlite3`. I fotogrammi e l'audio del microfono rimangono in memoria durante l'elaborazione. Le foto di registrazione servono a estrarre il vettore facciale e il database memorizza nome e vettore.

L'abilitazione del movimento vale nel gemello digitale. Frasi intere come **Cammina avanti**, **Cammina veloce**, **Guarda a destra**, **Siediti**, **Alzati**, **Apri il becco** e **Fermati** passano a richieste tipizzate. Il controller verifica coppia e postura e rinnova lease da 400 ms entro la durata massima dell'azione. La marcia vocale dura 1,8 s simulati. I risultati restituiti da Qwen entrano nella conversazione come testo. **Ferma il gemello** disarma il canale dell'assistente e azzera il movimento.

La pipeline di movimento mantiene i controlli pubblici `Twin.command`, `Twin.trigger` e `Twin.command_mouth`. Sul dispositivo fisico la controparte è la superficie di intenti Pollen in `robotd`. La verifica corrente copre il simulatore Windows, i dispositivi audio del PC e immagini di prova. Il riconoscimento su volti registrati è una stima di somiglianza usata per etichettare le immagini. Integrazione con la domotica, apprendimento continuo e addestramento da dimostrazioni restano attività distinte. [Intenti ufficiali e autonomia del Microduck](https://github.com/pollen-robotics/microduck/blob/1f24c194a72783e678b92df03f457db601e51544/docs/design/autonomous.md)

## Riproduzione delle prove

1. Installa i modelli da Studio o esegui `python -m ai.install`.
2. Esegui `python -m ai.fixtures` per acquisire i campioni pubblici con hash vincolati.
3. Esegui `python -m ai.verify_assistant --fixtures runs/assistant-fixtures`. Aggiungi `--audio-device` per acquisire 250 ms senza registrazione su disco e riprodurre la risposta generata.
4. Verifica l'interfaccia con `python -m tests.verify_assistant_desktop --fixtures runs/assistant-fixtures --audio runs/assistant/comando.wav`.

## Fonti

- Modello conversazionale Apache-2.0 e runtime llama.cpp MIT, con DLL NVIDIA della release CUDA pubblica. [Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B-GGUF) · [llama.cpp b12758](https://github.com/ggml-org/llama.cpp/releases/tag/b12758)
- Whisper small MIT e Piper GPL-3.0 con attribuzione del modello vocale, che indica dataset Paola CC0 e base Hi-Fi TTS. [Whisper small](https://huggingface.co/Systran/faster-whisper-small) · [Piper](https://github.com/OHF-Voice/piper1-gpl) · [Scheda Paola](https://huggingface.co/rhasspy/piper-voices/blob/a2a2ad2739cb8a08e4fca97d6d08cd635d8333b7/it/it_IT/paola/medium/MODEL_CARD)
- YOLOX, YuNet e SFace con licenze per modello. [OpenCV Zoo](https://github.com/opencv/opencv_zoo)
- Tre registrazioni italiane FLEURS CC BY 4.0 e immagini di esempio di detezione e riconoscimento. [Google FLEURS](https://huggingface.co/datasets/google/fleurs) · [Campione COCO](https://huggingface.co/datasets/huggingface/documentation-images/blob/447a7d2cbebe792590e88469dd79279323aa7721/coco_sample.png) · [Esempi dei volti](https://github.com/ageitgey/face_recognition/tree/9f3061aaeed9a8756d2c970f5dfe066617a8281d/examples)
