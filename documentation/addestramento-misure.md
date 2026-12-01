# Misure dell'addestramento VelStand

Il 1º dicembre 2026 due sessioni mjlab hanno usato 32 ambienti CUDA e 24 passi per ambiente per iterazione sulla RTX 4050 Laptop. Ogni rete esportata è stata eseguita in scena Becco, con 1,5 s di assestamento e 5 s di marcia. Il confronto usa il primo checkpoint salvato e quello finale. Le pose per la riproduzione affiancata sono campionate a 25 Hz. [Misure, semi e hash ONNX](evidence/ppo-microduck.json)

## Partenza dalla camminata Pollen

La sessione ha completato 45 iterazioni e 34.560 passi. La ricompensa media per episodio registrata da RSL-RL è passata da 1,45 a 47,50 mentre la durata media degli episodi è passata da 15 a 415,91 passi. La valutazione separata in MuJoCo misura il comportamento dei due checkpoint alle stesse velocità.

| Comando | Velocità prima → dopo | Errore di velocità prima → dopo | Inclinazione massima prima → dopo | Appoggi sin./des. prima → dopo |
|---|---:|---:|---:|---:|
| 0,15 m/s | 0,1492 → 0,1426 m/s | 0,0008 → 0,0074 m/s | 4,31° → 3,57° | 14/15 → 14/14 |
| 0,25 m/s | 0,2544 → 0,2487 m/s | 0,0044 → 0,0013 m/s | 5,06° → 4,75° | 14/15 → 14/15 |

Entrambi i checkpoint hanno superato le soglie di velocità, stabilità e appoggi in entrambe le prove. L'errore è diminuito del 70,7% a 0,25 m/s ed è aumentato a 0,15 m/s. La rete di riferimento nel pannello Controllo rimane la v10 Pollen. La prova copre le due condizioni nominali in simulazione.

## Partenza con pesi inizializzati da mjlab

La sessione ha completato 120 iterazioni e 92.160 passi. A entrambi i comandi l'inclinazione massima è scesa da 76,97° a 44,38°. La velocità è rimasta circa −0,0008 m/s ed entrambi i checkpoint hanno registrato zero appoggi alternati. Le prove di marcia sono fuori soglia.

## Riproduzione

Il launcher **Apri-Microduck.cmd** accetta `--addestramento` per aprire il pannello e `--confronto <result.json>` per aprire un report con le pose di entrambi i checkpoint. Puoi riaprire lo stesso report dal pannello con **Apri un confronto salvato**. [Istruzioni e comandi di verifica](../training/README.md)

La prova Windows da checkout pulito `3bb6283` ha avviato dal pulsante una sessione da 10 iterazioni. Studio ha disegnato 125 pose e mostrato la curva mentre il processo era attivo. Il trainer ha registrato 7.680 passi e scritto `model_9.pt`. Sulla stessa installazione Studio ha riprodotto i due confronti salvati.
