# Microduck Robotics Studio

Apri il setup di **Microduck Studio** e premi **Installa**. Il setup include il simulatore e i modelli locali di voce e visione. Windows 11 salva il programma in `%LOCALAPPDATA%\Programs\Microduck Studio` e i dati in `%LOCALAPPDATA%\Microduck Studio`. Puoi riaprire Studio dal menu Start. In una copia di sviluppo usa **Apri-Microduck.cmd**.

La barra apre **Simula**, **Addestra**, **Risultati**, **Progetto** e **Guida**. Anche **F1** apre la guida. Il simulatore Windows usa le mesh e le policy Pollen fissate dai checksum del progetto. [Guida rapida](primi-passi.md)

| Sezione | Operazioni |
|---|---|
| Panoramica | Leggi ambiente, HOME, massa, attuatori, tempo, velocità, stato BAM e contatti della sessione |
| Gemello digitale e Controllo | Scegli la scena, avanza a passi di 20 ms, guida, aziona il becco e avvia le prove di spinta laterale e rialzata |
| Vita | Scegli quanti gemelli mettere nella scena, crea percorsi con oggetti e osserva come caratteri diversi si salutano e giocano da soli |
| Ambiente | Applica tensione virtuale, calo BAM, ritardo, modello di lettura encoder e attrito delle suole e del piano. L'applicazione ripristina la scena |
| Meccanica | Ispeziona mesh, parti nascoste, assieme esploso e giunti con una copia dello stato cinematica |
| Sensori e Telemetria | Guarda RGB, ToF 8×8 e IMU. Esporta la traccia a 50 Hz con comando richiesto e comando della policy |
| Assistente | Trascrivi un comando italiano, analizza un fotogramma e riproduci i versi Pollen |
| Addestramento | Guarda il PPO in diretta, riprendi una sessione e confronta due checkpoint VelStand in 3D |
| Risultati | Leggi le differenze misurate, apri un rapporto e riproduci le due traiettorie |
| Statistiche | Rileva le misure della scena e dei giunti, consulta collaudi, addestramento e distinta, esporta un PDF A4 |
| Elettronica | Esegui ERC, DRC e SPICE sulla HAT D1. Apri gli schemi e il PCB esportati in SVG |
| Diagnostica | Esegui SHA-256, metrologia HOME e marcia. Leggi i log e apri le evidenze generate |
| Produzione | Esporta gli assiemi FreeCAD e le cinque parti di riferimento in STEP e STL |
| Componenti | Filtra la distinta e apri i dati di approvvigionamento |
| Runtime | Avvia il collaudo del runtime virtuale ufficiale su WSL2. Lo script chiude i processi della prova |
| Guida | Segui i primi passi e apri la cartella dei tuoi dati e registri |

Il pannello **Produzione** usa il Python incluso in FreeCAD. Usa **Scegli FreeCAD** per indicare il relativo `bin/python.exe` se lo hai estratto in un percorso personalizzato. **Apri CAD locale** apre la destinazione dell’export nella sessione corrente. Gli export riaprono il modello e verificano l'ingombro e i cinque solidi.

## Spinta laterale

In **Simula**, scegli **Becco** o **Piano** e premi **Prova spinta laterale** sopra la vista 3D. Il gemello riparte da HOME, si stabilizza per 1,5 s e marcia per 1,5 s con un comando di 0,25 m/s. La freccia arancione indica una forza di 2,2 N applicata al tronco per 0,16 s, orizzontale e perpendicolare alla direzione di marcia. [Forze cartesiane in MuJoCo](https://mujoco.readthedocs.io/en/3.4.0/computation/#user-inputs)

Studio osserva altri 3 s. Per confermare il recupero richiede 0,40 s consecutivi entro 8° di inclinazione, con uno scarto medio di velocità al massimo di 0,045 m/s. L'ultimo secondo deve rispettare le stesse soglie e contenere almeno tre appoggi alternati. Il pannello misura il tempo dalla fine della spinta, il picco di inclinazione e la velocità media nel secondo prima e nel secondo finale. Dopo la prova il comando di marcia prosegue. **Fermo** interrompe la prova e azzera il comando.

`python -m simulation.verify_push` confronta entrambe le scene con il controllo a spinta zero e con un impulso più forte. Salva il rapporto e la traiettoria a 50 Hz in `runs/reference/lateral-push`.

## Rialzata dopo una caduta

In **Simula**, scegli **Becco** o **Piano** e premi **Prova rialzata**. Il gemello parte da HOME e cammina con un comando di 0,25 m/s. Una spinta laterale di 4 N per 0,16 s provoca la caduta. Studio conferma il contatto a terra se una parte diversa dai piedi carica il pavimento, il tronco scende a 91 mm o meno e si inclina di almeno 60°.

Finita la spinta, la rialzata usa VelStand Pollen a velocità richiesta zero e con i motori attivi. Quando il tronco rimane per 0,40 s ad almeno 100 mm dal pavimento ed entro 8° dalla verticale, con il carico del corpo sui piedi, Studio ripristina la rete di marcia selezionata e il comando di avanzamento. Osserva tre secondi di ripartenza e verifica distanza, velocità, inclinazione e alternanza degli appoggi. Il tempo mostrato parte dal primo contatto a terra qualificato. [Manifest delle reti Pollen](https://github.com/pollen-robotics/microduck/blob/1f24c194a72783e678b92df03f457db601e51544/docs/policy-manifest.md)

`python -m simulation.verify_getup` salva traiettorie e misure in `runs/reference/getup`. La prova di controllo ripete la caduta e toglie la coppia appena rileva il contatto. Una seconda prova di controllo usa forza zero.

## Percorso a ostacoli

Premi **Percorso a ostacoli** sopra la vista 3D di **Simula**. Il gemello parte dalla HOME e punta al traguardo a 2,12 m, attraversando tre soglie arrotondate alte 6, 8 e 9 mm. Le soglie sono superfici di collisione. Il rapporto registra i contatti dei piedi sulle soglie oltre al loro passaggio.

Il **seme delle spinte** sceglie i punti di innesco, le direzioni e le forze dei tre impulsi laterali. Usa **Nuovo seme** per variare la corsa. Con **Vista completa** puoi inquadrare partenza, soglie e traguardo. La freccia arancione indica quando agisce la spinta. [Geometrie e collisioni MuJoCo](https://mujoco.readthedocs.io/en/3.10.0/XMLreference.html#body-geom)

La corsa parte con il becco chiuso. Quando il tronco inclina e il corpo carica il suolo, Studio usa VelStand Pollen e concede fino a otto secondi per la rialzata. Dopo l’appoggio stabile orienta il robot verso la corsia e riattiva la rete di marcia. Stato, ostacoli superati, impulsi e seme restano visibili fino al traguardo. **Fermo** interrompe la prova.

`python -m simulation.verify_course` ripete la corsa con lo stesso seme, esegue un controllo senza spinte e salva le misure di 32 semi indipendenti. `python -m tests.verify_course_desktop --video` registra una corsa reale dall’interfaccia Qt e salva la traiettoria usata nel video.

## Presa e sollevamento

In **Simula**, premi **Presa e sollevamento** per avviare il banco di prova. Il becco prende la bacchetta e la solleva sopra i due appoggi. Studio mostra la distanza dal banco e il tempo di tenuta misurato prima di mettere in pausa. **Ripristina** rimette la bacchetta nella posizione di partenza. [Collaudo della presa](becco-presa.md)

## Emozioni in Simula

In **Emozioni** puoi accarezzare il paperotto, richiamare la sua attenzione o dargli una spintarella. Nel sottomenu **Prova un’emozione** scegli uno dei cinque gesti. Per usare i gesti completi serve un ambiente con la mandibola articolata, come **Becco**.

| Stato | Evento | Gesto |
|---|---|---|
| Contento | Accarezza | Due cenni con due aperture del becco |
| Curioso | Attira l’attenzione | Inclina la testa ed esplora a destra e a sinistra |
| Spaventato | Prima spinta, spinta forte o caduta confermata | Alza la testa e spalanca il becco |
| Offeso | Altra spintarella entro 10 s mentre è in equilibrio | Gira la testa di lato e chiude il becco con un gesto breve |
| Annoiato | 18 s simulati da fermo senza interazioni | Abbassa lentamente la testa e sbadiglia |

Lo stato compare accanto alla vista 3D appena Studio rileva l’evento. I gesti usano i servo simulati di testa e becco. Durante la marcia, Studio riduce il movimento della testa e lascia esprimere il becco mentre il robot è in equilibrio. Durante una manovra o una caduta il controller di movimento ha la precedenza. La presa resta sotto il controllo del suo servo finché trattiene la bacchetta. **Pausa** ferma il tempo delle reazioni e **Ripristina** torna allo stato neutro. Il CSV della telemetria include stato e causa.

## Gioco, terreno e guida

**Gioca col mouse** riconosce le mesh del paperotto nell’immagine. Un clic richiama la carezza. Il trascinamento applica al tronco una forza orizzontale di 1,15 N per otto passi di controllo da 20 ms, con direzione calcolata dalla camera. Le prove in corso conservano il controllo del gemello.

**Terreno · scale, rampe e ghiaccio** usa quattro gradini da 12 mm, una pedana a 48 mm, rampe fisiche e una superficie con coefficiente di attrito di 0,28 contro 1,0 sul piano. **Partenza** posiziona il gemello all’ingresso o davanti a una corsia. Per ripetere il collaudo seleziona la corsia, stabilizza il corpo con **Avvia** e dopo circa 1,4 s simulati premi **Cammina**. [Misure dei contatti e dei tragitti](evidence/terreno-studio.json)

In modalità **Tastiera** o **Joystick**, Studio usa lo stesso comando di marcia del pannello Simula. La velocità avanti richiesta è fino a 0,25 m/s, quella laterale fino a 0,08 m/s e la rotazione sul posto fino a 1 rad/s. Il gamepad usa il runtime SDL 3 incluso nel pacchetto e una zona neutra del 16%. [Mappatura dei gamepad SDL](https://wiki.libsdl.org/SDL3/CategoryGamepad)

I collaudi nativi si ripetono con `python -m tests.verify_mouse_play`, `python -m tests.verify_terrain_desktop`, `python -m tests.verify_project_desktop` e `python -m tests.verify_drive_desktop`. L’ultima prova usa anche un gamepad virtuale nativo SDL per misurare gli assi, il pulsante di arresto e la disconnessione.

## Addestramento

Per eseguire il trainer servono WSL 2 e la distribuzione `Microduck-Ubuntu` con CUDA. I riferimenti per preparare e verificare l’ambiente sono nel [manuale di addestramento](../training/README.md). L’installazione di FreeCAD, KiCad e ngspice serve per i rispettivi collaudi in **Progetto**.

In **Addestra**, scegli il task e premi **Avvia addestramento**. Nel riquadro **Ambienti in diretta** puoi scegliere 1, 4, 32, 64 o 128 ambienti. **In griglia** mostra le pose dello stesso passo PPO. **Uno alla volta** permette di scegliere quale ambiente inquadrare. Il numero di ambienti calcolati dal trainer si imposta in **Opzioni e checkpoint**. Se ne sono attivi meno di quelli richiesti nella vista, Studio mostra tutti quelli disponibili.

Il bordo **R** segnala una ripartenza di episodio. In vista singola Studio indica se l'episodio è arrivato alla durata massima oppure è terminato prima. Il bordo **S** segnala una spinta registrata dal simulatore. Le griglie più dense riducono la frequenza e il dettaglio grafico dei riquadri. La vista usa le pose ricevute e applica lo stesso aggiornamento a tutta la griglia. Il trainer prosegue quando si apre un'altra scheda.

Sotto la scena puoi scegliere la ricompensa, l'errore di velocità del task o la durata degli episodi. **Verifica la GPU** esegue tre iterazioni con 32 ambienti e conserva i parametri scelti. **Opzioni e checkpoint** apre i parametri e i file della sessione.

**Sessione breve** parte con 32 ambienti e 45 aggiornamenti. **Sessione lunga** parte con 128 ambienti e 2.000 aggiornamenti, con checkpoint ogni 50. **Budget della ricetta** carica il conteggio di iterazioni della configurazione upstream mantenendo 128 ambienti per il profilo RTX 4050 misurato. Il tempo mostrato prima dell’avvio è una stima. Durante la sessione Studio lo aggiorna in base ai passi CUDA ricevuti. [Obiettivi, requisiti e tempi](addestramento-rtx4050.md)

Con **Valuta al termine**, Studio esporta e confronta i checkpoint della camminata appena finisce l'addestramento. Puoi anche premere **Confronta i checkpoint** a mano. **Ferma al prossimo checkpoint** conclude la sessione dopo un salvataggio del trainer. Le due policy eseguono lo stesso comando a 0,15 e 0,25 m/s nella scena Becco. La riproduzione sincronizzata mostra velocità, errore, appoggi e inclinazione massima. Per le sessioni di più di tre iterazioni, Studio testa anche 12 condizioni variate per velocità.

In **Risultati** puoi rivedere un confronto o aprire il relativo `result.json`. Quando la rete ONNX è accanto al rapporto, **Prova in Simula** verifica lo SHA-256 e la carica nel gemello in pausa. Il grafico conservato mostra l'intera sessione, anche quando il checkpoint scelto è intermedio. In **Addestra**, **Usa rete Pollen** ripristina la rete di riferimento.

**Riprendi ultimo checkpoint** recupera l’ultimo salvataggio dello stesso obiettivo anche dopo la riapertura. **Riprendi checkpoint** permette di scegliere un file delle sessioni WSL. Le iterazioni impostate alla ripresa sono aggiornamenti aggiuntivi. **Esporta ONNX** salva un nuovo file nella cartella locale `runs/trained`.

Con **Valuta ONNX VelStand** confronti la rete sullo stesso gemello a 0,15 e 0,25 m/s. Il log riporta velocità, appoggi e soglie fallite. **Prova nel gemello** carica la rete selezionata in una sessione in pausa. **Usa rete Pollen** torna alla rete di riferimento. [PPO, ripresa e valutazione](../training/README.md)

Per ripetere il collaudo dell'app esegui `python -m tests.verify_workspace --cad --runtime --training --electronics` e `python -m tests.verify_desktop`. Le opzioni esercitano FreeCAD, il runtime WSL2, PPO, KiCad e ngspice con la configurazione reale del PC. [Assistente, installazione e prove](../ai/README.md)
