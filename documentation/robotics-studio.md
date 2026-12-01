# Microduck Robotics Studio

Apri **Apri-Microduck.cmd**. La panoramica mostra misure e stato del gemello in uso. Il simulatore Windows usa le mesh e le policy Pollen vincolate ai checksum del progetto.

| Sezione | Operazioni |
|---|---|
| Panoramica | Leggi ambiente, HOME, massa, attuatori, tempo, velocità, stato BAM e contatti della sessione |
| Gemello digitale e Controllo | Scegli la scena, avanza a passi di 20 ms, guida, aziona il becco e avvia i comportamenti disponibili |
| Ambiente | Applica tensione virtuale, calo BAM, ritardo, modello di lettura encoder e attrito delle suole e del piano. L'applicazione ripristina la scena |
| Meccanica | Ispeziona mesh, parti nascoste, assieme esploso e giunti con una copia dello stato cinematica |
| Sensori e Telemetria | Guarda RGB, ToF 8×8 e IMU. Esporta la traccia a 50 Hz con comando richiesto e comando della policy |
| Assistente | Trascrivi un comando italiano, analizza un fotogramma e riproduci i versi Pollen |
| Addestramento | Avvia PPO locale, riprendi un checkpoint, esporta e confronta una rete VelStand con quella Pollen |
| Elettronica | Esegui ERC, DRC e SPICE sulla HAT D1. Apri gli schemi e il PCB esportati in SVG |
| Diagnostica | Esegui SHA-256, metrologia HOME e marcia. Leggi i log e apri le evidenze generate |
| Produzione | Esporta gli assiemi FreeCAD e le cinque parti di riferimento in STEP e STL |
| Componenti | Filtra la distinta e apri i dati di approvvigionamento |
| Runtime | Avvia il collaudo del runtime virtuale ufficiale su WSL2. Lo script chiude i processi della prova |

Il pannello **Produzione** usa il Python incluso in FreeCAD. Per un'installazione in un percorso personalizzato imposta `MICRODUCK_FREECAD_PYTHON` sul relativo `bin/python.exe`. Gli export riaprono il modello e verificano l'ingombro e i cinque solidi. Le mesh rimangono riferimenti per identificare la futura costruzione.

In **Addestramento**, usa **Prova rapida** per partire con VelStand, 32 ambienti e 3 iterazioni sulla RTX. Per una sessione personalizzata scegli l'obiettivo, gli ambienti e le iterazioni, poi premi **Avvia addestramento**. **Riprendi checkpoint** cerca nelle sessioni WSL del task scelto. **Esporta ONNX** salva un nuovo file nella cartella locale `runs/trained`.

Con **Valuta ONNX VelStand** confronti la rete sullo stesso gemello a 0,15 e 0,25 m/s. Il log riporta velocità, appoggi e soglie fallite. **Prova nel gemello** carica la rete selezionata in una sessione in pausa. **Usa rete Pollen** torna alla rete di riferimento. [PPO, ripresa e valutazione](../training/README.md)

Per ripetere il collaudo dell'app esegui `python -m tests.verify_workspace --cad --runtime --training --electronics` e `python -m tests.verify_desktop`. Le opzioni esercitano FreeCAD, il runtime WSL2, PPO, KiCad e ngspice con la configurazione reale del PC. [Assistente, installazione e prove](../ai/README.md)
