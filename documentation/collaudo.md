# Collaudo del riferimento Alpha

Prove del 1 dicembre 2026 su HP Victus, Intel Core i5-12450H, 32 GB RAM e NVIDIA RTX 4050 Laptop da 6 GB. Fisica CPU nativa Windows 11 e stack ufficiale Linux su WSL2. Tutti i risultati quantitativi del robot sono misure di simulazione.

Questo collaudo documenta la posa e i comandi del riferimento Alpha. Le misure di HOME e marcia dello Studio v0.1.2 sono in [Verifica della HOME e della marcia](correzioni-home-marcia.md).

## Gioco, terreno, statistiche e guida · Studio 0.9.0

Il pacchetto aggiornato da 0.8.0 è stato aperto dal menu Start sul profilo abituale. I 18 file del profilo presenti prima dell’aggiornamento hanno mantenuto lo stesso SHA-256. Alla riapertura di verifica sono stati confrontati tutti i 21 file a quel punto presenti. In lettura sono stati aperti i registri JSON, due modelli ONNX esportati e il database SQLite. Il collaudo di interfaccia usa un profilo isolato.

| Prova nella versione installata | Misura |
|---|---|
| Carezza col mouse | Escursione del becco di 18,10° e stato Contento |
| Trascinamento sul paperotto | 0,184 N·s al tronco nella direzione del gesto. 4,16 mm di spostamento durante la spinta |
| Scale, rampe e tratto scivoloso | Rispettivamente 1,86 m in 6,48 s, 1,86 m in 6,90 s e 1,67 m in 6,72 s simulati |
| Statistiche di Progetto | 250,000 mm in HOME, 15 giunti e aggiornamento della telemetria al nuovo campione |
| Rapporto PDF | Quattro pagine A4 salvate, riaperte e controllate a schermo, anche con una sessione locale nel rapporto |
| Tastiera | 0,492 m in avanti, 0,105 m di passo laterale e rotazione di 62,19° |
| Gamepad virtuale SDL | 0,488 m in avanti, rotazione di 52,82° e azzeramento del comando in 54,8 ms dopo il distacco |
| Fluidità della scena Becco | 71,45 fotogrammi/s per 8,01 s sulla RTX 4050, 960 × 640 e MSAA 4× |

Sono state esercitate la pausa, l’uscita dalla finestra e la precedenza delle prove sui comandi manuali. Il test gamepad usa la mappatura e gli eventi del runtime SDL con un dispositivo virtuale. L’interfaccia è stata verificata anche alla larghezza di 1.010 px.

La prima esecuzione del collaudo grafico ha raggiunto il limite di tempo nella prova di rialzata. La prova isolata ha riprodotto il recupero in 1,46 s simulati e la ripartenza di 0,744 m. La ripetizione del collaudo da checkout pulito ha superato tutte e 27 le procedure. Sono passati anche i sei controlli sul pacchetto installato. [Misure del pacchetto e collaudo da checkout pulito](evidence/studio-090.json)

## Ambienti in diretta · Studio 0.8.0

L'osservazione delle sessioni CUDA attribuisce i grandi arretramenti misurati ai reset di episodio. La vista ora indica separatamente reset e spinte. È stata corretta una persistenza di 2,02° sui giunti passivi fra due task. Dal checkout pulito sono passate 23 procedure. Sia dal checkout sia dalla versione Windows installata, Pollen e Newton hanno completato sessioni da 156.672 passi con verifica delle dieci combinazioni di vista e salvataggio dei checkpoint. [Diagnosi e collaudo della griglia](addestra-diretta.md)

## Emozioni in Simula · Studio 0.7.0

Il collaudo del 3 dicembre 2026 ha esercitato i menu di Simula sul gemello MuJoCo con becco articolato. La testa è misurata rispetto al tronco, dalla posa iniziale all'angolo massimo. Per il becco è misurata l'escursione fra minimo e massimo.

| Emozione | Testa | Becco |
|---|---:|---:|
| Offeso | 39,97° | 8,10° |
| Contento | 10,62° | 19,79° |
| Spaventato | 14,59° | 28,52° |
| Curioso | 22,51° | 11,85° |
| Annoiato | 9,74° | 16,64° |

Sono state verificate carezza, richiamo, due spinte leggere da 0,184 N·s ciascuna e 18,00 s simulati di inattività. Una prova in marcia ha causato paura con una spinta, contatto a terra a 3,52 s e rialzata in 1,46 s. A robot fermo e nuovamente in piedi è stato misurato un gesto del becco con escursione di 30,17°. Posa espressiva e pausa, protezione della presa e taglio di coppia sono stati esercitati da Studio. L'umore e l'origine della reazione sono stati riletti dal CSV.

Dalla revisione pulita `d714297e634a4c881f34b036ad57ec50c62d3645` sono passate 23 procedure. Sul pacchetto della stessa revisione sono state ripetute le prove di emozioni, percorso, controlli e prestazioni. L'aggiornamento ha conservato 16 file del profilo e Studio si è riaperto dal menu Start. Le misure riguardano il gemello digitale. [Misure e dati del pacchetto](evidence/emozioni-studio.json)

## Presa e sollevamento · Studio 0.6.0

Il banco MuJoCo con bacchetta libera da 8 g dà **0 mm e 0,00 s** di tenuta con il becco aperto. Con la presa attiva misura **34,92 mm** a fine prova e **1,98 s** consecutivi di tenuta su entrambe le superfici. Il picco è 35,27 mm. La bacchetta scende sotto il piano degli appoggi in 0,16 s dopo la riapertura. [Condizioni, soglie e riproduzione](becco-presa.md#presa-e-sollevamento-in-studio-060)

Le sei funzioni di addestramento sono state misurate sulla RTX 4050 Laptop con 128 ambienti per funzione. I tempi delle ricette sono proiezioni dal rendimento osservato. [Misure e stime CUDA](addestramento-rtx4050.md)

## Collaudo di Microduck Studio 0.6.0 su Windows

Il pacchetto della revisione `719331daf71575b4a921ed0685f3409dded8ca7e` si è installato in 98,83 s e ha conservato gli stessi SHA-256 per otto file del profilo esistente. Dal checkout pulito della stessa revisione sono passate 22 procedure, che includono 24 test unitari. Il collaudo del pacchetto ha aperto 16 sezioni e 8 ambienti, ha letto tutte le 64 zone ToF, ha salvato il CSV della telemetria e ha esercitato i dialoghi dei comandi vocali, le foto, l'iscrizione di un volto di prova e la cancellazione dei dati di prova.

| Flusso | Prima della correzione | Verifica dopo la correzione |
|---|---|---|
| Valutazione ONNX singola | La versione 0.5.0 misurava due prove e il selettore Risultati scartava il rapporto | Entrambe le traiettorie sono disponibili e la riproduzione sincronizzata parte da Risultati |
| FreeCAD portatile | La versione 0.5.0 installata non rilevava il FreeCAD già presente | Il selettore salva il percorso e il pulsante apre la destinazione effettiva dell'export |
| Opzioni di addestramento e registro | Nella prima build 0.6.0 i due pulsanti producevano un errore al clic | La build finale apre entrambi i pannelli, anche dopo la riapertura di Studio |

Il collaudo installato ha riaperto due assiemi FreeCAD da 250 mm e cinque solidi STEP, prodotto sei pagine di schema e il PCB in SVG e completato il runtime virtuale Pollen. La prova audio con i dispositivi Windows ha acquisito 0,25 s dal microfono e ha scritto i campioni dei quattro versi Pollen agli altoparlanti. La trascrizione dei campioni di prova ha dato il 2,13% di errore di parola. La demo riprende dalla versione installata la bacchetta, la presa e la misura finale. Il file H.264 è di 7,72 s, a 1.536 × 864 e 25 fps.

La modalità lunga ha eseguito 51 aggiornamenti con 128 ambienti per Pollen mjlab e per Isaac Lab Newton, pari a 156.672 passi per backend. In entrambi i casi Studio si è fermato dopo avere salvato `model_50.pt`. Dopo la riapertura sono stati eseguiti altri 18.432 passi per backend, fino a `model_55.pt`. I checkpoint letti da disco contengono i tensori delle reti e 17 stati dell'ottimizzatore. Il pacchetto finale ha ripreso il checkpoint Pollen della prima build, ha eseguito altri 12.288 passi CUDA e ha salvato `model_58.pt`. I risultati qui documentano il funzionamento della pipeline. La qualità delle reti prodotte si misura con prove distinte dopo l'intero addestramento.

Su una prova di marcia di 8 s, il visualizzatore installato ha usato la RTX 4050 Laptop e misurato una media di 68,5 fps, due intervalli fra pose oltre 30 ms e un rapporto fra tempo simulato e reale di 0,998. Studio è stato riaperto dal menu Start con il profilo esistente. [Evidenza del collaudo installato](evidence/studio-060.json)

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

La prova Alpha misura l'articolazione della mandibola. La presa sul banco è documentata nella sezione Studio 0.6.0. Le misure di camera e IMU riguardano il modello geometrico e la simulazione sensori. Il modello ufficiale BodyServer emette valori nominali per tensione e temperatura. Il controller Studio mostra coppia e cinematica e usa BAM per il calo di tensione virtuale. Autonomia e riscaldamento rimangono da caratterizzare su dati reali.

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
