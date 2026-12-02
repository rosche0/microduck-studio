# Microduck Robotics Studio

Apri **Apri-Microduck.cmd**. La panoramica mostra misure e stato del gemello in uso. Il simulatore Windows usa le mesh e le policy Pollen vincolate ai checksum del progetto.

La barra in alto apre **Simula**, **Addestra**, **Risultati** e **Progetto**. La pagina iniziale ha pulsanti diretti per guidare il robot, addestrarlo e rivedere le prove.

| Sezione | Operazioni |
|---|---|
| Panoramica | Leggi ambiente, HOME, massa, attuatori, tempo, velocità, stato BAM e contatti della sessione |
| Gemello digitale e Controllo | Scegli la scena, avanza a passi di 20 ms, guida, aziona il becco e avvia i comportamenti disponibili |
| Ambiente | Applica tensione virtuale, calo BAM, ritardo, modello di lettura encoder e attrito delle suole e del piano. L'applicazione ripristina la scena |
| Meccanica | Ispeziona mesh, parti nascoste, assieme esploso e giunti con una copia dello stato cinematica |
| Sensori e Telemetria | Guarda RGB, ToF 8×8 e IMU. Esporta la traccia a 50 Hz con comando richiesto e comando della policy |
| Assistente | Trascrivi un comando italiano, analizza un fotogramma e riproduci i versi Pollen |
| Addestramento | Guarda il PPO in diretta, riprendi una sessione e confronta due checkpoint VelStand in 3D |
| Risultati | Leggi le differenze misurate, apri un rapporto e riproduci le due traiettorie |
| Elettronica | Esegui ERC, DRC e SPICE sulla HAT D1. Apri gli schemi e il PCB esportati in SVG |
| Diagnostica | Esegui SHA-256, metrologia HOME e marcia. Leggi i log e apri le evidenze generate |
| Produzione | Esporta gli assiemi FreeCAD e le cinque parti di riferimento in STEP e STL |
| Componenti | Filtra la distinta e apri i dati di approvvigionamento |
| Runtime | Avvia il collaudo del runtime virtuale ufficiale su WSL2. Lo script chiude i processi della prova |

Il pannello **Produzione** usa il Python incluso in FreeCAD. Per un'installazione in un percorso personalizzato imposta `MICRODUCK_FREECAD_PYTHON` sul relativo `bin/python.exe`. Gli export riaprono il modello e verificano l'ingombro e i cinque solidi. Le mesh rimangono riferimenti per identificare la futura costruzione.

In **Addestra**, scegli il task e premi **Avvia addestramento**. Il riquadro di sinistra mostra insieme quattro ambienti CUDA o segue quello selezionato. Sotto la scena puoi scegliere la ricompensa, l'errore di velocità del task o la durata degli episodi. **Verifica la GPU** esegue tre iterazioni con 32 ambienti e conserva i parametri scelti. **Opzioni e checkpoint** apre i parametri e i file della sessione.

**Affina camminata ed equilibrio · Pollen** parte da un checkpoint pubblico con 32 ambienti e 45 iterazioni. **Camminata su piano · Isaac Lab e Newton** usa il task ufficiale NVIDIA e permette di scegliere quale dei primi quattro ambienti osservare. [Flusso NVIDIA, requisiti e misure](flusso-nvidia.md)

Con **Valuta al termine**, Studio esporta e confronta i checkpoint della camminata appena finisce l'addestramento. Puoi anche premere **Confronta i checkpoint** a mano. **Ferma al prossimo checkpoint** conclude la sessione dopo un salvataggio del trainer. Le due policy eseguono lo stesso comando a 0,15 e 0,25 m/s nella scena Becco. La riproduzione sincronizzata mostra velocità, errore, appoggi e inclinazione massima. Per le sessioni di più di tre iterazioni, Studio testa anche 12 condizioni variate per velocità.

In **Risultati** puoi rivedere un confronto o aprire il relativo `result.json`. Quando la rete ONNX è accanto al rapporto, **Prova in Simula** verifica lo SHA-256 e la carica nel gemello in pausa. Il grafico conservato mostra l'intera sessione, anche quando il checkpoint scelto è intermedio. In **Addestra**, **Usa rete Pollen** ripristina la rete di riferimento.

**Riprendi checkpoint** cerca nelle sessioni WSL del task scelto. **Esporta ONNX** salva un nuovo file nella cartella locale `runs/trained`.

Con **Valuta ONNX VelStand** confronti la rete sullo stesso gemello a 0,15 e 0,25 m/s. Il log riporta velocità, appoggi e soglie fallite. **Prova nel gemello** carica la rete selezionata in una sessione in pausa. **Usa rete Pollen** torna alla rete di riferimento. [PPO, ripresa e valutazione](../training/README.md)

Per ripetere il collaudo dell'app esegui `python -m tests.verify_workspace --cad --runtime --training --electronics` e `python -m tests.verify_desktop`. Le opzioni esercitano FreeCAD, il runtime WSL2, PPO, KiCad e ngspice con la configurazione reale del PC. [Assistente, installazione e prove](../ai/README.md)
