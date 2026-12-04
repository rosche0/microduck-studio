# Collaudo del riferimento Alpha

Prove del 1 dicembre 2026 su HP Victus, Intel Core i5-12450H, 32 GB RAM e NVIDIA RTX 4050 Laptop da 6 GB. Fisica CPU nativa Windows 11 e stack ufficiale Linux su WSL2. Tutti i risultati quantitativi del robot sono misure di simulazione.

Questo collaudo documenta la posa e i comandi del riferimento Alpha. Le misure di HOME e marcia dello Studio v0.1.2 sono in [Verifica della HOME e della marcia](correzioni-home-marcia.md).

## Testa e becco · Studio 0.13.0

La scheda **Simula → Movimenti reali** legge la corsa dei giunti dall’Alpha caricato nel gemello. Il modello cinematico Pollen e il modello di simulazione Pollen coincidono sui quattro assi di collo e testa. Il comando del servo del becco definisce −5° chiuso e +30° aperto. Il cursore di prova usa una corsa ridotta per collo e testa e mostra l’apertura del becco come percentuale. [Cinematica Alpha](https://github.com/pollen-robotics/microduck/blob/1f24c194a72783e678b92df03f457db601e51544/kinematics/assets/alpha/robot_walk.xml) · [Comando del becco](https://github.com/pollen-robotics/microduck/blob/1f24c194a72783e678b92df03f457db601e51544/duck-control/src/model.rs)

**Contento** e **Curioso** adattano i passaggi di testa e becco di `laugh` e `curious` di Pollen al controller 14+1 dello Studio. **Stanco** usa lo sbadiglio silenzioso del firmware, con tre secondi di durata, inclinazione massima richiesta di −0,15 rad e apertura richiesta al 60%. Nel gemello singolo emerge dopo 47 s simulati da fermo. In Vita può seguire una rincorsa conclusa. **Spaventato** è la reazione locale a spinte e cadute. Usa gli stessi giunti e il recupero dell’equilibrio ha la precedenza. [Risata](https://github.com/pollen-robotics/microduck/blob/1f24c194a72783e678b92df03f457db601e51544/robotd/emotions/laugh.json) · [Curiosità](https://github.com/pollen-robotics/microduck/blob/1f24c194a72783e678b92df03f457db601e51544/robotd/emotions/curious.json) · [Sbadiglio](https://github.com/pollen-robotics/microduck/blob/1f24c194a72783e678b92df03f457db601e51544/robotd/src/idle_head.rs)

I gesti passano per i bersagli angolari degli attuatori BAM, con il controller di equilibrio attivo. Gli angoli in diretta provengono dallo stato fisico di MuJoCo. La corsa pubblicata riguarda i singoli giunti. Il collaudo sul robot assemblato resta da eseguire.

## Caratteri, richiami e gioco · Studio 0.12.0

Vita usa 72 campioni diversi a 48 kHz, ottenuti con le ricette vocali originali. I tre timbri corrispondono a tre semi del sintetizzatore Microduck. [Sorgente delle ricette Pollen](https://github.com/pollen-robotics/microduck/blob/1f24c194a72783e678b92df03f457db601e51544/sounds/src/lib.rs)

In tre prove con il gruppo iniziale, la prima rincorsa è partita tra 7,10 e 7,80 s simulati dopo un incontro e un invito. Nella prova iniziale il paperotto inseguito ha percorso 1,02 m e quello che lo seguiva 0,78 m. Le risposte del timido hanno richiesto tra 0,52 e 0,78 s dal saluto ricevuto. In una prova separata, il timido ha ricevuto l’invito e ha preferito osservare.

Nel primo collaudo della soglia, il movimento aggiuntivo del becco durante i versi ha lasciato il robot a X = 0,030 m dopo 15,0 s simulati. Con la postura calibrata attiva vicino agli elementi del percorso, il robot ha superato la soglia e ha raggiunto X = 0,611 m dopo 7,74 s, continuando a emettere richiami. Sono passati anche l’attraversamento della rampa, la deviazione attorno all’ostacolo e il contatto con la palla.

Nella copia installata, il collaudo ha misurato sull’uscita Realtek 25 versi in 33,32 s simulati, compresi saluti, risposte, inviti, richiami in marcia e versi durante la rincorsa. Il picco normalizzato del segnale è stato 0,397. È stato verificato anche lo spegnimento del suono mentre la scena continua.

Con 64 paperotti visibili sulla RTX 4050 sono partite 11 rincorse in 8,42 s simulati. Il banco ha registrato 46 saluti, 43 risposte e 9,65 fotogrammi/s. Le nove procedure da checkout pulito includono il percorso, la scena Vita, l’uscita audio e 29 prove unitarie.

L’aggiornamento in-place ha conservato i 23 file del profilo trovati prima del passaggio alla 0.12.0. La rifinitura 0.12.1 ha mantenuto i 22 file presenti prima della sua installazione, dopo la normale chiusura di Studio. Il collaudo della rifinitura ha verificato l’elenco al 125% e ha riaperto il programma dal menu Start sul profilo abituale. In Vita i nomi, i caratteri e gli stati di tutti e tre i paperotti iniziali sono interamente visibili. [Dati e revisioni delle prove](evidence/studio-012.json)

## Vita, suoni e percorsi · Studio 0.11.0

Il collaudo del 4 dicembre 2026 usa checkout puliti e un’anteprima Windows con profilo dedicato. L’anteprima si avvia in Vita con due paperotti. Ogni paperotto usa il modello articolato con 15 attuatori e il controller Pollen, con moto e contatti nel mondo MuJoCo condiviso.

| Prova | Misura |
|---|---|
| Testa guidata dal puntatore | Escursione di 55,50° in imbardata e 29,33° in inclinazione. Errore di 3,12° dopo il ritorno verso il centro |
| Comportamento autonomo | Nove prove con gruppi da uno a quattro. Prima risposta visibile a 3,62 s simulati nella prova a quattro. Zero risposte quando il segnale tra paperotti viene escluso. Picco di contatto tra due paperotti di 2,21 N |
| Uscita audio Windows | 116.254 campioni del verso della carezza. Picco normalizzato di 0,380 sull’uscita Realtek. Anche il pulsante Suoni è stato esercitato |
| Palla nell’editor | Spostamento di 16,85 mm rilevato dopo il contatto da 0,388 N |
| Rampa e soglia | Attraversamenti in 7,16 s e 7,72 s simulati. Picchi di altezza del tronco di 140,28 mm e 141,49 mm |
| Ostacolo | Deviazione laterale di 188,88 mm prima di raggiungere e spostare la palla oltre l’ostacolo |
| Scena con 32 paperotti | 480 attuatori e percorso con tre oggetti conservato durante il cambio di quantità. Controllate anche l’inquadratura di gruppo e la selezione del 32º paperotto |
| Scena con 64 paperotti su RTX 4050 | 960 attuatori e 64 paperotti visibili nell’inquadratura. In 4,52 s simulati sono stati registrati 36 saluti e 30 risposte. 61 paperotti si sono spostati di oltre 2 cm |

Il selettore accetta un numero digitato. La memoria e il tempo di calcolo determinano la capacità pratica. La vista delle scene affollate usa le mesh originali, con meno effetti grafici e intervalli di ridisegno che lasciano tempo ai passi di fisica. Nella prima prova su Intel UHD con 64 paperotti, il tempo simulato era di 1,52 s al limite di circa 245 s dall’avvio della finestra, preparazione compresa. Con la regolazione adattiva su Intel, la scena è pronta in 90,06 s e avanza di 1,52 s nei successivi 12,20 s. Per 4,52 s simulati sono serviti 39,22 s reali dopo la preparazione.

L’anteprima consegnata è associata alla GPU ad alte prestazioni nelle impostazioni Windows per l’app. Al successivo avvio il renderer ha riportato NVIDIA GeForce RTX 4050 Laptop GPU. [Assegnazione della GPU per applicazione in Windows](https://www.nvidia.com/content/Control-Panel-Help/vLatest/en-us/mergedProjects/3D%20Settings/Setting_the_Preferred_Graphics_Processor.htm)

Sulla RTX la stessa scena con 64 paperotti e tre oggetti è pronta in 80,14 s. I primi 1,52 s simulati richiedono 7,46 s reali e i 4,52 s complessivi ne richiedono 22,70 dopo la preparazione. La vista produce 225 fotogrammi, pari a 9,91 fotogrammi/s, con 17,38 ms di tempo di rendering mediano per fotogramma. In questa prova la simulazione avanza a circa un quinto del tempo reale.

Le prime 28 procedure di regressione sono passate dalla revisione `101a755`. La prova dei dialoghi aveva trovato file di un collaudo precedente. È stata ripetuta con un profilo di verifica vuoto dalla revisione `2f9dd29`, da cui sono passati anche il controllo delle 18 sezioni, l’esecuzione della distinta e la misura audio. La revisione finale è stata ricollaudata per sguardo, autonomia, quantità, editor e avvio. [Dati e revisioni delle prove](evidence/studio-011.json)

### Aggiornamento della copia nel menu Start

Il setup leggero ha aggiornato la 0.9.0 esistente alla 0.11.0 con la revisione `fd1b4ff`. Sono stati verificati i checksum dei 22 file del pacchetto e dei 22 file del profilo presenti prima dell’aggiornamento. I file del profilo avevano gli stessi checksum dopo l’installazione. Dopo la riapertura dal menu Start sono stati ricontrollati i 21 file personali. Il registro di avvio è stato aggiornato dal programma.

La finestra aperta dal collegamento esistente mostra **Simula → Vita** e usa la RTX 4050. Una richiesta secondaria inviata durante il caricamento ha mostrato un avviso. La finestra principale ha aperto Vita, come verificato a schermo. Dalla copia installata sono passate le prove di gioco col mouse, sguardo, comportamento autonomo, editor e audio Realtek. Nel collaudo con 64 paperotti visibili sono stati osservati 36 saluti e 30 risposte. Dopo la preparazione, 4,52 s simulati hanno richiesto 22,06 s reali e la vista ha prodotto 10,25 fotogrammi/s. [Dati del collaudo installato](evidence/studio-011.json)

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
