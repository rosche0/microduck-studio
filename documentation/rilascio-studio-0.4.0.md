# Microduck Studio 0.4.0

Collaudo del 3 dicembre 2026 su Windows 11 Home x64, build 26300, con GPU NVIDIA GeForce RTX 4050 Laptop.

## Avvio e dati

Apri il setup e premi **Installa**. Per gli avvii successivi cerca **Microduck Studio** nel menu Start. In Studio premi **F1** per aprire la guida offline. Da lì puoi passare a Simula, Assistente, Addestra e al manuale tecnico.

Windows separa il programma in `%LOCALAPPDATA%\Programs\Microduck Studio` dai dati in `%LOCALAPPDATA%\Microduck Studio`. La cartella personale contiene rapporti, modelli esportati, registri e dati dell’assistente. Puoi riaprire un confronto di una copia precedente da **Risultati → Apri report**, scegliendo il relativo `result.json`.

Sul Victus la procedura grafica ha richiesto una conferma prima della copia. La copia è durata 95,20 s e il pulsante **Fine** ha aperto Studio. Il profilo di utilizzo contiene il confronto **Pollen qualifica indipendente**, con le misure e i modelli salvati da una sessione reale di 45 iterazioni.

## Pacchetto collaudato

- Revisione del pacchetto `0eb4c646cf29a9f51392a7431b2e655b9edbedb6`.
- Setup di 780.875.504 byte con SHA-256 `329dba068fefafae6fe0318fef9bf4c56ac7303817a9a99051cadf0b9799a796`.
- Installazione in 73,48 s in una cartella di prova vuota, senza riavvio di Windows. Le risorse del simulatore e i sette artefatti del riconoscimento hanno superato la verifica SHA-256 usando il Python incluso nel pacchetto.
- Il primo avvio nel profilo di prova è durato 8,65 s. Tre ulteriori lanci, incluso uno durante il caricamento, sono tornati alla stessa finestra. Dopo un'interruzione forzata Studio si è riaperto in 6,18 s.
- Le quattro scene composte in fase di build sono identiche alle versioni che Studio generava. Tutte le sei scene si sono aperte dal programma installato.
- La guida si apre da F1, resta navigabile a 1010 × 670 e apre il manuale e le pagine collegate. È stato riaperto e riprodotto un confronto con dati reali.
- La vista 3D del programma installato ha misurato 71,3 fps in 30 s sulla RTX 4050. Il 95% degli intervalli tra fotogrammi è rimasto entro 17,3 ms. Il test ha rilevato una posa ripetuta e due salti di posa oltre 30 ms. Il tempo simulato è avanzato a 0,999× rispetto al tempo reale.
- La riparazione ha ripristinato il checksum di un file alterato in 91,15 s. La disinstallazione ha rimosso la cartella del programma, il collegamento e la voce di Windows in 4,24 s. Tutti e nove i file generati dall'addestramento hanno mantenuto lo stesso SHA-256 dopo riparazione e disinstallazione.

[Misure in formato JSON](evidence/studio-04.json)

## Prove CUDA dal programma installato

| Prova | Risultato misurato |
|---|---|
| Pollen PPO | 3 iterazioni, 768 passi CUDA e 14 aggiornamenti delle pose ricevuti |
| Isaac Lab e Newton | 3 iterazioni, 1.152 passi CUDA e 15 aggiornamenti delle pose, con 4 ambienti visibili |
| Esportazione e valutazione | Checkpoint convertiti in ONNX, eseguiti nel gemello e confrontati a 0,15 e 0,25 m/s |
| Arresto con salvataggio | Pollen ha salvato `model_20.pt` dopo 21 iterazioni e Newton `model_3760.pt` dopo 11 |
| Strumenti avanzati | Due assiemi FreeCAD a 250 mm e cinque solidi STEP riaperti, runtime virtuale Pollen completato, sei pagine di schemi e un PCB esportati con KiCad |

Le sessioni brevi verificano l'esecuzione dei trainer e la riproducibilità delle misure. La rete Pollen partita da zero ha fallito le soglie di camminata dopo tre iterazioni. La qualità di una rete nuova si decide dopo un addestramento più lungo e un confronto sulle stesse condizioni.

## Verifica da checkout pulito

La revisione del pacchetto ha completato 17 procedure, tra cui 23 test automatici. Il checkout è rimasto pulito. Il collaudo confronta le misure di Studio con il riferimento pubblico Alpha e conserva separatamente le soglie che il riferimento grezzo manca.

| Prova | Risultato misurato |
|---|---|
| Altezza HOME in Studio | 250,000 mm |
| Marcia su piano, comando di 0,15 m/s | 0,1464 m/s |
| Marcia su piano, comando di 0,25 m/s | 0,2517 m/s |
| Recupero dopo spinta laterale, scena Becco | 0,58 s, velocità finale 0,2565 m/s |
| Rialzata dopo caduta, scena Becco | 1,46 s dal contatto a terra, poi 0,742 m in 3 s |
| Voce e visione | 8 verifiche, 2,13% di errore parole sui campioni italiani della prova e quattro versi Pollen distinti |

La posa di reset di Studio usa i vertici Pollen e una configurazione dei giunti quotata a 250 mm. Il riferimento Alpha grezzo misura 279,433 mm dal piano nella sua posa iniziale. La quota commerciale in esercizio richiede una misura su un esemplare. [Verifica della HOME e della marcia](correzioni-home-marcia.md)

## Condizioni ancora aperte

- **Distribuzione.** Servono una firma Authenticode, una verifica delle licenze di redistribuzione e un collaudo del setup e degli aggiornamenti su un secondo Windows 11, con profilo e driver indipendenti.
- **Prima installazione di Addestra.** Pollen e Newton richiedono la distribuzione WSL 2 configurata e i driver CUDA. Su un altro PC il setup di Studio installa simulatore, voce e visione. La preparazione dell’ambiente CUDA e degli strumenti FreeCAD e KiCad/SPICE resta un passaggio separato. [Ambiente di addestramento](../training/README.md)
- **Dispositivi e fedeltà fisica.** La prova voce usa registrazioni umane e quella visiva usa immagini e la camera simulata. Restano il collaudo su microfono e altoparlanti, la calibrazione del modello su un esemplare e il sollevamento trattenuto di un oggetto con il becco. [Presa a terra](becco-presa.md)
- **Modalità di apprendimento.** Studio addestra con PPO e verifica le reti esportate. Manca l’addestramento da dimostrazioni o correzioni dell’utente. Il confronto con il riferimento resta necessario per qualificare una nuova rete nelle condizioni di marcia previste. [Esperienza, dimostrazioni e comandi](../training/README.md#esperienza-dimostrazioni-e-comandi)
