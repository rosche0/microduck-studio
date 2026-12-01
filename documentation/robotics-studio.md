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
| Addestramento | Avvia PPO, riprendi un checkpoint locale e verifica l'esportazione ONNX con l'ambiente WSL configurato |
| Elettronica | Esegui ERC, DRC e SPICE sulla HAT D1. Apri gli schemi e il PCB esportati in SVG |
| Diagnostica | Esegui SHA-256, metrologia HOME e marcia. Leggi i log e apri le evidenze generate |
| Produzione | Esporta gli assiemi FreeCAD e le cinque parti di riferimento in STEP e STL |
| Componenti | Filtra la distinta e apri i dati di approvvigionamento |
| Runtime | Avvia il collaudo del runtime virtuale ufficiale su WSL2. Lo script chiude i processi della prova |

Il pannello **Produzione** usa il Python incluso in FreeCAD. Per un'installazione in un percorso personalizzato imposta `MICRODUCK_FREECAD_PYTHON` sul relativo `bin/python.exe`. Gli export riaprono il modello e verificano l'ingombro e i cinque solidi. Le mesh rimangono riferimenti per identificare la futura costruzione.

In **Addestramento** scegli il task e il numero di iterazioni. Le prime tre iterazioni costituiscono la prova breve. Il selettore checkpoint usa le sessioni della distro `Microduck-Ubuntu` con il task corrispondente. **Esporta ONNX** usa l'esportatore Pollen e registra il percorso nel log. Il checkpoint resta un candidato da valutare. La policy di marcia del gemello resta quella selezionata dal banco ufficiale. [PPO, ripresa e valutazione](../training/README.md)

Per ripetere il collaudo dell'app esegui `python -m tests.verify_workspace --cad --runtime --training --electronics` e `python -m tests.verify_desktop`. Le opzioni esercitano FreeCAD, il runtime WSL2, PPO, KiCad e ngspice con la configurazione reale del PC. [Assistente, installazione e prove](../ai/README.md)
