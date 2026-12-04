# Microduck Robotics Studio

Gemello ingegneristico del Microduck di Pollen Robotics e Hugging Face, con modello MuJoCo, policy ONNX v10 e addestramento CUDA con Pollen mjlab o Isaac Lab e Newton su Windows 11 tramite WSL2. Il riferimento locale è il modello pubblico Alpha. Lo stato di maturità e le differenze osservate sono in [Collaudo](documentation/collaudo.md).

## Installa su Windows 11

Apri il programma di installazione completo **Microduck-Studio-…-Windows-x64-Setup.exe** e premi **Installa**. Il pacchetto offline contiene il simulatore, i comandi vocali e i modelli di visione. Per passare da 0.12.1 a 0.13.0 usa **Microduck-Studio-0.13.0-Aggiornamento.exe** a Studio chiuso. L’aggiornamento mantiene il profilo esistente. Apri **Microduck Studio** dal menu Start. L’addestramento CUDA e gli strumenti di ingegneria richiedono la configurazione descritta nel manuale.

Per partire apri **Guida** o premi **F1**. In una copia di sviluppo usa **Installa-Microduck.cmd** per preparare l’ambiente e **Apri-Microduck.cmd** per avviare Studio. [Guida rapida](documentation/primi-passi.md) · [Manuale](documentation/robotics-studio.md) · [Collaudo](documentation/collaudo.md) · [Distinta costi](manufacturing/distinta-costi.md)

- **Gemello digitale**. Premi **Cammina** per la prova a 0,25 m/s. In Piano e Becco il comando **Avanti** supporta il controllo della velocità e della direzione in marcia rettilinea. Per la prova lenta imposta **Avanti** a 0,15 m/s e premi **Avvia**. **Fermo** azzera il comando mantenendo l'equilibrio e **Passo** avanza di 20 ms.
- **Percorso a ostacoli**. In **Simula**, percorri tre soglie fisiche con spinte di lato casuali e osserva la rialzata e la ripartenza. [Uso](documentation/robotics-studio.md#percorso-a-ostacoli) · [Collaudo](documentation/collaudo-percorso-ostacoli.md)
- **Manovre direzionali**. In Piano e Becco, [rotazione, laterale, retromarcia e curva](documentation/manovre.md) usano il feedback del gemello agli intervalli indicati.
- **Meccanica**. Ruota la vista, scosta le parti e modifica i giunti nella posa di ispezione. La scocca può essere nascosta per osservare la struttura pubblicata.
- **HOME 250 mm**. In Piano e Becco la posa iniziale e il ripristino portano la scocca a 250 mm dal pavimento con la geometria Pollen. La [verifica dimensionale](documentation/correzioni-home-marcia.md) riporta anche l'altezza con la policy attiva.
- **FreeCAD**. Apri **Apri-CAD.cmd** per il modello di studio separato. Gli STEP e le STL verificati sono raccolti in `mechanical/reference`.
- **Becco ricostruito**. Studio si apre con 15 attuatori. In **Controllo** puoi muovere la mandibola con il cursore oppure scegliere **Presa a terra** per sincronizzarla con il corpo. [Verifica della presa a terra](documentation/becco-presa.md)
- **Sensori** e **Telemetria**. Ispeziona camera, ToF, IMU e tracce del controller. Il CSV registra a 50 Hz la velocità misurata, il comando richiesto e l'ingresso effettivo della policy.
- **Addestra e Risultati**. Avvia VelStand dai pesi Pollen o il task ufficiale Isaac Lab su Newton. Segui fino a 128 ambienti CUDA in griglia o scegli quello da osservare. Rivedi il confronto e prova nel gemello la rete misurata. [Flusso NVIDIA e prove](documentation/flusso-nvidia.md)
- **Assistente**. Usa i modelli locali per i comandi vocali italiani e l’analisi della camera. Studio risponde con i quattro versi originali del Microduck. [Uso, riproduzione delle prove e licenze](ai/README.md)

## Riproduzione delle prove

```powershell
& .\.venv\Scripts\python.exe -m models.sources --verify
& .\.venv\Scripts\python.exe -m simulation.verify
& .\.venv\Scripts\python.exe -m simulation.robustness
& .\.venv\Scripts\python.exe -m mechanical.verify_home
& .\.venv\Scripts\python.exe -m simulation.verify_gait
& .\.venv\Scripts\python.exe -m simulation.verify_maneuvers
& .\.venv\Scripts\python.exe -m pytest -q
```

Il collaudo del riferimento Alpha in `runs/reference/reference.json` comprende anche verifiche con esito negativo. Per le misure di Studio consulta [Verifica della HOME e della marcia](documentation/correzioni-home-marcia.md). La [roadmap](documentation/roadmap.md) definisce i passaggi tra simulazione, validazione, prototipo, assemblaggio e identificazione fisica.

## Cartelle

| Percorso | Contenuto |
|---|---|
| `models/` | Revisioni, checksum e download riproducibili |
| `simulation/` | Fisica, policy ONNX, sensori e collaudo |
| `desktop/` | Studio Windows |
| `training/` | Avvio mjlab, checkpoint ed esportazione ONNX |
| `firmware/` | Prova di integrazione dei demoni Pollen originali |
| `mechanical/` | Geometria, verifiche e modello CAD di riferimento |
| `electronics/` | Fonti di schemi, distinta di riferimento e calcolo elettrico |
| `ai/` | Confine tra azioni dell'assistente e controllo robot |
| `manufacturing/` | Condizioni di rilascio del pacchetto di produzione |
| `tests/` | Test automatici |
| `documentation/` | Provenienza, milestone e collaudi |

Il progetto è indipendente. Pollen Robotics conserva i diritti sui modelli, sul marchio e sul materiale ufficiale. Le mesh originali restano CC BY-NC-SA 4.0, il codice upstream e i pesi ufficiali riportano Apache-2.0. I riferimenti per singolo asset sono in [Fonti e licenze](documentation/fonti.md).
