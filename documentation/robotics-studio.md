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
| Addestramento | Guarda il PPO in diretta, riprendi una sessione e confronta due checkpoint VelStand in 3D |
| Elettronica | Esegui ERC, DRC e SPICE sulla HAT D1. Apri gli schemi e il PCB esportati in SVG |
| Diagnostica | Esegui SHA-256, metrologia HOME e marcia. Leggi i log e apri le evidenze generate |
| Produzione | Esporta gli assiemi FreeCAD e le cinque parti di riferimento in STEP e STL |
| Componenti | Filtra la distinta e apri i dati di approvvigionamento |
| Runtime | Avvia il collaudo del runtime virtuale ufficiale su WSL2. Lo script chiude i processi della prova |

Il pannello **Produzione** usa il Python incluso in FreeCAD. Per un'installazione in un percorso personalizzato imposta `MICRODUCK_FREECAD_PYTHON` sul relativo `bin/python.exe`. Gli export riaprono il modello e verificano l'ingombro e i cinque solidi. Le mesh rimangono riferimenti per identificare la futura costruzione.

In **Addestramento**, scegli il task e premi **Avvia addestramento**. Il riquadro di sinistra riproduce le pose del primo ambiente CUDA inviate da mjlab durante il PPO. A destra Studio traccia la ricompensa media per episodio quando RSL-RL la emette. La ricompensa misura l'obiettivo del task. Velocità, appoggi e stabilità si misurano con la prova dei checkpoint. **Prova rapida** usa VelStand, 32 ambienti e 3 iterazioni per verificare la pipeline.

Con il task VelStand selezionato, **Parti dalla camminata Pollen** inizializza la sessione con un checkpoint pubblico Pollen a revisione fissata. Deseleziona l'opzione per partire con pesi inizializzati da mjlab.

A sessione VelStand conclusa, scegli **Confronta primo e ultimo checkpoint**. Le due repliche eseguono lo stesso comando, a 0,15 o 0,25 m/s, nella stessa scena Becco. La riproduzione sincronizzata mostra per ciascun modello velocità, errore, appoggi e inclinazione massima. Usa **Apri un confronto salvato** per rivedere il relativo `result.json` in `runs/policy-evaluation`.

**Riprendi checkpoint** cerca nelle sessioni WSL del task scelto. **Esporta ONNX** salva un nuovo file nella cartella locale `runs/trained`.

Con **Valuta ONNX VelStand** confronti la rete sullo stesso gemello a 0,15 e 0,25 m/s. Il log riporta velocità, appoggi e soglie fallite. **Prova nel gemello** carica la rete selezionata in una sessione in pausa. **Usa rete Pollen** torna alla rete di riferimento. [PPO, ripresa e valutazione](../training/README.md)

Per ripetere il collaudo dell'app esegui `python -m tests.verify_workspace --cad --runtime --training --electronics` e `python -m tests.verify_desktop`. Le opzioni esercitano FreeCAD, il runtime WSL2, PPO, KiCad e ngspice con la configurazione reale del PC. [Assistente, installazione e prove](../ai/README.md)
