# Microduck Studio

Gemello ingegneristico del Microduck di Pollen Robotics e Hugging Face, con modello MuJoCo originale, policy ONNX v10 e addestramento mjlab su Windows 11 tramite WSL2. Il riferimento locale è il modello pubblico Alpha. Lo stato di maturità e le differenze osservate sono in [Collaudo](documentation/collaudo.md).

## Avvio sul Victus

Apri **Apri-Microduck.cmd**. L'ambiente Python e le risorse ufficiali sono già presenti in questa cartella. In una nuova copia esegui **Installa-Microduck.cmd** con Python Launcher o `uv` e la rete disponibile per la prima installazione.

- **Gemello digitale**. Premi **Cammina** per la prova a 0,25 m/s. Usa **Fermo** per azzerare il comando mantenendo l'equilibrio. **Passo** avanza di 20 ms.
- **Meccanica**. Ruota la vista, scosta le parti e modifica i giunti nella posa di ispezione. La scocca può essere nascosta per osservare la struttura pubblicata.
- **HOME 250 mm**. In Piano e Becco la posa iniziale e il ripristino portano la scocca a 250 mm dal pavimento con la geometria Pollen. La [verifica dimensionale](documentation/correzioni-home-marcia.md) riporta anche l'altezza con la policy attiva.
- **FreeCAD**. Apri **Apri-CAD.cmd** per il modello di studio separato. Gli STEP e le STL verificati sono raccolti in `mechanical/reference`.
- **Becco ricostruito**. Seleziona l'ambiente dedicato per aprire o chiudere la mandibola con un quindicesimo attuatore. Il riferimento Alpha resta disponibile nell'ambiente **Piano · backlash**.
- **Sensori** e **Telemetria**. Ispeziona camera, ToF, IMU e tracce del controller. L'esportatore CSV registra i campioni a 50 Hz di simulazione.
- **Addestramento**. Avvia la prova PPO locale oppure passa i parametri del task allo script mjlab. Checkpoint e file TensorBoard restano nella distro `Microduck-Ubuntu`.

## Riproduzione delle prove

```powershell
& .\.venv\Scripts\python.exe -m models.sources --verify
& .\.venv\Scripts\python.exe -m simulation.verify
& .\.venv\Scripts\python.exe -m simulation.robustness
& .\.venv\Scripts\python.exe -m pytest -q
```

Il report completo comprende anche verifiche con esito negativo. `runs/reference/reference.json` contiene le metriche e `runs/reference/samples.csv` contiene i campioni grezzi. La [roadmap](documentation/roadmap.md) definisce i passaggi tra simulazione, validazione, prototipo, assemblaggio e identificazione fisica.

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
