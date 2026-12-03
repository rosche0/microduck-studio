# Addestramento di Microduck Studio sulla RTX 4050

Il 3 dicembre 2026 la RTX 4050 Laptop del Victus ha completato sei sessioni CUDA indipendenti in WSL2. Ogni sessione ha eseguito 14 aggiornamenti PPO da zero con 128 ambienti, 24 passi per ambiente per aggiornamento e seme 42. Sono 43.008 passi per funzione. La diretta ha ricevuto da 158 a 226 pacchetti di pose per sessione.

| Obiettivo in Addestra | Cosa impara | Passi/s mediani | Tempo misurato, 14 iterazioni | Iterazioni della ricetta | Stima da zero, 128 ambienti |
|---|---|---:|---:|---:|---:|
| Camminata ed equilibrio · Pollen | Seguire i comandi, rimanere in equilibrio da fermo, proteggersi quando cade e rialzarsi | 1.067 | 66,13 s | 6.000 | 4 h 42–4 h 58 |
| Camminata su piano · Pollen | Seguire velocità lineare e rotazione con appoggi e postura stabili | 1.497 | 49,23 s | 50.000 | 27 h 15–29 h 33 |
| Camminata su piano · Isaac Lab e Newton | Seguire velocità e direzione con la dinamica Newton | 1.948 | 46,99 s | 50.000 | 20 h 52–22 h 50 |
| Rialzata da terra | Tornare in piedi da seduto, dalla pancia e, progredendo, dalla schiena | 1.620 | 45,02 s | 15.000 | 6 h 59–7 h 58 |
| Seduta e rialzata | Sedersi e tornare in piedi a comando | 1.941 | 42,01 s | 15.000 | 6 h 31–7 h 54 |
| Gesto di presa a terra | Abbassare punta del becco e corpo, poi tornare in piedi | 1.454 | 47,45 s | 20.000 | 11 h 34–12 h 20 |

Le stime usano il 25º e il 75º percentile dei passi/s delle ultime 11 iterazioni, senza includere la preparazione e la valutazione successiva. Le ricette indicano il budget delle revisioni upstream fissate. Studio lo applica a 128 ambienti, con un volume di esperienze per aggiornamento diverso dalle configurazioni upstream con più ambienti. La qualità della policy va misurata sul compito dopo il training. Temperature, dati di partenza e contesa della GPU possono spostare i tempi osservati. [Misure complete](evidence/addestramento-rtx4050.json) · [Task Pollen alla revisione fissata](https://github.com/pollen-robotics/microduck_rl/tree/0daab160d3fb1c2cbaba16a4a19052f36709dd9e/src/mjlab_microduck/tasks) · [Ricetta Isaac Lab](https://isaac-sim.github.io/IsaacLab/main/source/how-to/train_microduck.html)

## Sessioni e checkpoint

**Sessione breve** propone 32 ambienti e 45 iterazioni. **Sessione lunga** propone 128 ambienti e 2.000 iterazioni, pari a 6.144.000 passi. **Budget della ricetta** applica l'obiettivo della tabella. **Opzioni e checkpoint** consente di regolare ambienti, iterazioni e intervallo di salvataggio. **Verifica la GPU** usa sempre 32 ambienti, 8 passi per ambiente e 3 iterazioni.

La barra usa le iterazioni comunicate dal trainer. La stima residua usa la mediana delle ultime velocità osservate. Il pannello mostra il nome e la dimensione del checkpoint dopo averlo letto da disco. Il trainer pubblica il file `.pt` soltanto dopo aver concluso la scrittura. **Ferma al prossimo checkpoint** lascia terminare il salvataggio. **Riprendi ultimo checkpoint** recupera quel file con lo stesso obiettivo dopo la riapertura di Studio. Le iterazioni scelte alla ripresa sono aggiuntive.

Il registro su disco conserva le misure di tutte le iterazioni e un campione delle prime 220 pose della diretta. Il confronto esportato salva le due traiettorie complete della prova in Simula.

Il checkpoint `.pt` contiene stato di addestramento. Il file `.onnx` esportato si usa per l’inferenza. Pollen mjlab conserva anche il contatore del curriculum nella ripresa della stessa sessione. Le prove PPO riguardano il comportamento specificato nella tabella. La bacchetta del banco usa una sequenza del servo e contatti MuJoCo verificati in **Simula**. [Checkpoint Pollen](https://github.com/pollen-robotics/microduck_rl/blob/0daab160d3fb1c2cbaba16a4a19052f36709dd9e/docs/training_checkpoints.md) · [Collaudo del becco](becco-presa.md)
