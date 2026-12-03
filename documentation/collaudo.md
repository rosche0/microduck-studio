# Collaudo del riferimento Alpha

Prove del 1 dicembre 2026 su HP Victus, Intel Core i5-12450H, 32 GB RAM e NVIDIA RTX 4050 Laptop da 6 GB. Fisica CPU nativa Windows 11 e stack ufficiale Linux su WSL2. Tutti i risultati quantitativi del robot sono misure di simulazione.

Questo collaudo documenta la posa e i comandi del riferimento Alpha. Le misure di HOME e marcia dello Studio v0.1.2 sono in [Verifica della HOME e della marcia](correzioni-home-marcia.md).

## Presa e sollevamento · Studio 0.6.0

Il banco MuJoCo con bacchetta libera da 8 g dà **0 mm e 0,00 s** di tenuta con il becco aperto. Con la presa attiva misura **34,92 mm** a fine prova e **1,98 s** consecutivi di tenuta su entrambe le superfici. Il picco è 35,27 mm. La bacchetta scende sotto il piano degli appoggi in 0,16 s dopo la riapertura. [Condizioni, soglie e riproduzione](becco-presa.md#presa-e-sollevamento-in-studio-060)

Le sei funzioni di addestramento sono state misurate sulla RTX 4050 Laptop con 128 ambienti per funzione. I tempi delle ricette sono proiezioni dal rendimento osservato. [Misure e stime CUDA](addestramento-rtx4050.md)

## Metrologia e modello

| Misura | Modello pubblico, posa HOME | Riferimento |
|---|---:|---|
| Massa da inerzie MJCF | 737,24 g | Pollen dichiara meno di 800 g |
| Ingombro esterno X × Y × Z delle mesh | 122,69 × 142,06 × 271,62 mm | Scheda prodotto 140 mm di larghezza e 250 mm di altezza |
| Baricentro rispetto al centro del tronco X/Y/Z | +0,56 / −0,014 / +21,75 mm | Da verificare sul campione |
| Attuatori | 14 nel pubblico, 15 nella variante becco | 15 nel prodotto |

La larghezza rientra nella soglia del 5%. L'altezza HOME supera la quota dichiarata dell'8,6%. La posa e la revisione del campione vanno identificate prima di attribuire l'intero scostamento alla forma. Il modello include 70 istanze di mesh visive e 14 giochi di trasmissione passivi nel profilo backlash. Il confronto con 64 pose della fixture cinematica Pollen ha dato scostamenti massimi di 0,027 mm ai piedi, 0,85 mm al ToF e 3,77 mm alla camera. Le foto del press kit permettono un riscontro morfologico di guscio, ghiera, mandibola e supporti. Cablaggi, marcature, viti e finitura sono da verificare sulla revisione fisica. [Scheda e foto Pollen](https://pollen-robotics.com/microduck/press-kit/)

Il CAD FreeCAD riaperto riproduce le quote dell'MJCF entro 0,002 mm e il collo ha risposto di 5° a un comando di 5°. Cinque pezzi sono stati esportati, riaperti in STEP e controllati per volume e validità del solido. La scansione dei contatti a 11 punti per giunto ha rilevato penetrazioni fino a 28,0 mm con i collider completi. Il risultato include la forma convessa dei collider e pose estreme a giunti singoli. La clearance della replica si valuta con superfici e traiettorie fisiche.

## Policy, manovre e sensori

| Prova | Risultato |
|---|---|
| Runtime Pollen su WSL2 | `robotd`, `duck-body` e `tofd` collegati. Loop 50,0 Hz, 0 tick persi durante l'avvio. Fattore fisico 1,01× |
| Contratto ONNX v10 | 10/10 reti con ingressi float [1,61], uscite finite [1,14] e risposta a due stati MuJoCo distinti |
| Equilibrio e rialzata | Equilibrio statico per 5 s. In una partenza supina il tronco torna a 116 mm entro 8 s |
| Marcia a 0,25 m/s richiesti | +0,464 m in 5 s su Windows. 0,90 m in 8 s sul runtime ufficiale. Superata la soglia di avanzamento, fuori soglia il tracking |
| Marcia a 0,15 m/s richiesti | +0,005 m in 5 s su Windows. Circa 0,01 m in 8 s sul runtime ufficiale |
| Sensibilità della marcia | In 12 prove con attrito, caduta di tensione virtuale e ritardi variati, 12/12 avanzano almeno 30 cm in 5 s. 0/12 rientrano nella soglia di tracking del 25%. Distanza mediana 58,4 cm |
| Imbardata a 1 rad/s per 5 s | v10 +8,5°. Stesse condizioni con v8 +255,6°, con maggiore deriva durante la marcia lineare. v10 resta il riferimento del firmware |
| Comportamenti episodici | Seduta e rialzata completate. Nella presa a terra la punta del becco scende a 20,8 mm dal pavimento e il robot torna in piedi. I calci spostano la palla di 0,98 m e 1,04 m. Nella prova di rotolata v10 il robot termina a terra |
| Variante becco | Apertura simulata +29,29°, chiusura −3,29° dopo 2 s per comando. Massa e baricentro a 0° invariati entro precisione numerica |
| Telemetria | Coppia di picco 0,527 N·m per servo nella prova Windows a 0,25 m/s. Il lavoro meccanico si integra da coppia e velocità a 200 Hz. Camera renderizzata, 64 zone ToF e due IMU cinetiche |
| PPO | 3 iterazioni su 32 ambienti CUDA, 3 checkpoint. Ripresa da `model_2.pt` ed esportazione ONNX con normalizzatore. Inferenza CPU finita [1,61] → [1,14] |

La prova del becco non qualifica una presa meccanica. Le misure di camera e IMU riguardano il modello geometrico e la simulazione sensori. Il modello ufficiale BodyServer emette valori nominali per tensione e temperatura. Il controller Studio mostra coppia e cinematica e usa BAM per il calo di tensione virtuale. Autonomia e riscaldamento rimangono da caratterizzare su dati reali.

## Elettronica

La scheda HAT pubblica D1 si apre con KiCad CLI 9.0.9 e produce una netlist. ERC ha emesso 252 avvisi di libreria, nessun errore. DRC ha emesso 9 avvisi di libreria, nessun errore e nessuna rete scollegata. ngspice 42 ha riprodotto il limite statico a 5 V di 22,05 A e 110,25 W con 15 motori in stallo su alimentatore ideale. La corrispondenza con l'elettronica commerciale e i transitori di potenza richiedono identificazione.

## Evidenze

- `runs/reference/reference.json` e `samples.csv` conservano esiti, sweep delle collisioni e campioni a 50 Hz.
- `runs/reference/velstand-v8-v10.json` contiene le due prove a condizioni identiche.
- `runs/reference/robustness.json` contiene parametri, esiti e semi delle prove di sensibilità.
- `runs/mjlab/` contiene configurazioni, report, checkpoint e ONNX di prova.
- `runs/electronics/` contiene netlist e report ERC, DRC e SPICE locali.
- `mechanical/reference/verifica-cad.json` contiene il round trip FreeCAD e STEP.
- `runs/desktop/` documenta il test dell'interfaccia, inclusi il CSV, la vista della mandibola e una sessione PPO avviata dai controlli Windows.
- I riepiloghi di questa versione sono salvati in `documentation/evidence/`.

La ripetizione del test WSL2 ha dato 91 cm in 8 secondi a 0,25 m/s e ha chiuso i demoni e la porta del corpo virtuale. L'invocazione precedente attendeva una password di `sudo` durante la verifica di container in chiusura. Il wrapper ora usa comandi non interattivi e limita la durata della chiusura.
