# Primi passi con Microduck Studio

## Metti in moto il paperotto

1. Apri **Simula** e lascia la scena **Becco**. Premi **Cammina** per provare la marcia a 0,25 m/s.
2. Premi **Prova spinta laterale** per vedere la correzione di equilibrio, oppure **Prova rialzata** per vedere la caduta, la rialzata e la ripartenza. Attendi il risultato sotto la vista 3D. Le misure si riferiscono alla scena e alla rete in uso.
3. Premi **Fermo** per arrestare la marcia o **Ripristina** per tornare alla posa iniziale. Il cursore **Becco** muove la mandibola. Trovi **Presa a terra** nell’elenco dei comportamenti.

Premi **Percorso a ostacoli** per avviare una corsa con tre soglie e spinte casuali. Sotto la vista 3D puoi seguire caduta, rialzata e traguardo. Usa **Nuovo seme** per cambiare le spinte o reinserisci il seme per ripetere la corsa. **Vista completa** inquadra l’intera corsia.

Premi **Presa e sollevamento** per vedere il paperotto prendere la bacchetta dal banco. Studio misura la distanza dagli appoggi e la tenuta del becco, poi mette in pausa sulla posa finale. [Collaudo della presa](becco-presa.md)

Nella scena **Becco**, apri **Emozioni** sopra la vista 3D. **Accarezza** rende il paperotto contento, **Attira l’attenzione** lo incuriosisce e **Dai una spintarella** produce una spinta laterale. Due spintarelle ravvicinate possono farlo rimanere offeso. Per vedere qualsiasi gesto, apri **Prova un’emozione**. Lo stato appare accanto al menu. Dopo 18 secondi simulati da fermo senza interazioni il paperotto si annoia.

Per interagire direttamente nella vista, premi **Gioca col mouse**. Fai clic sul paperotto per accarezzarlo oppure trascina partendo dal suo corpo per spingerlo nella direzione del gesto. Puoi ruotare la camera trascinando sullo sfondo.

Premi **Segui cursore** e muovi il mouse dentro l’immagine. Il paperotto orienta la testa mentre la simulazione scorre e torna gradualmente alla posa normale quando esci dalla vista.

Nel selettore **Ambiente**, scegli **Terreno · scale, rampe e ghiaccio**. I gradini sono arancio, le rampe verdi e la superficie scivolosa azzurra. Scegli una corsia in **Partenza**, premi **Avvia** e lascia stabilizzare il paperotto per circa un secondo e mezzo. Premi quindi **Cammina** per provare l’attraversamento a 0,25 m/s richiesti. Usa **Vista d’insieme** per orientarti e **Centra camera** per seguire il paperotto da vicino.

## Prova i movimenti del Microduck

Apri **Simula → Movimenti reali** e premi **Contento**, **Spaventato**, **Curioso** o **Stanco**. La vista ravvicinata mostra la risata, lo scatto all’indietro, l’inclinazione curiosa e lo sbadiglio. **Suoni** controlla i versi della simulazione.

Seleziona un movimento nel menu sotto la tabella e sposta il cursore. **Corsa** mostra l’intervallo documentato da Pollen per quel giunto. **In diretta** mostra l’angolo del gemello rispetto allo zero del giunto, che può differire dalla posa a riposo. Il cursore usa una corsa ridotta per collo e testa. Per il becco mostra la percentuale di apertura. **Neutro** fa rientrare il comando.

## Osservali in Vita

Apri **Simula → Vita**. La scena si avvia con Pip, curioso, Luna, giocherellona, e Timo, timido. Il carattere e il comportamento attuale compaiono nell’elenco. Pip esplora anche gli oggetti più lontani. Luna può invitare un vicino a giocare dopo uno scambio di saluti. Se accetta, lo rincorre. Timo si tiene a distanza, si prende più tempo per rispondere e può restare a guardare.

Inserisci il numero che vuoi in **Paperotti** e premi **Applica**. Le scene affollate richiedono più memoria e tempo di calcolo. Da solo, il paperotto alterna esplorazione, soste e sguardi. I saluti, gli inviti e le rincorse compaiono in **Ultimi incontri**.

Con **Inquadra** puoi seguire un singolo paperotto e attivare **Segui cursore** per attirare il suo sguardo. **Pausa** ferma il tempo della scena e **Nuova scena** riparte con nuovi comportamenti.

Apri **Umori** per provare uno dei quattro gesti sul paperotto inquadrato. Dalla vista di gruppo Studio inquadra il primo. Dopo una rincorsa completata, i partecipanti possono fermarsi e sbadigliare.

Premi **Modifica percorso**, scegli palla, ostacolo, rampa o soglia e fai clic sul pavimento. **Ruota** cambia l’orientamento del prossimo oggetto. Puoi rimuovere un elemento selezionandolo dall’elenco e salvare il percorso come file JSON. Esci dalla modifica per vedere i paperotti interagire con gli oggetti. Quando cambi il numero di paperotti, il percorso resta disponibile.

Il pulsante **Suoni** usa l’uscita audio predefinita di Windows. In Vita sentirai versi diversi mentre i paperotti si salutano, si rispondono, camminano, giocano o scoprono un oggetto. Ognuno dei tre caratteri ha una voce riconoscibile.

## Guidalo tu

Sotto la vista 3D apri **Guida manuale** e scegli **Tastiera**. Premi **Avvia**. Tieni premuti **WASD** o le **frecce** per avanzare, arretrare e spostarti di lato. Usa **Q/E** per girare e **Spazio** per fermarti. Se hai usato un altro controllo nella finestra, fai clic nella vista 3D per riprendere la guida.

Per usare un gamepad USB o Bluetooth scegli **Joystick**. Se Windows lo rende disponibile a Studio, il suo nome compare sotto **Avvia**. Sceglilo, avvia la simulazione e lascia che le levette tornino al centro. Con la sinistra o la croce direzionale sposti il paperotto, con la destra lo fai girare e con il pulsante in basso lo fermi. La guida si arresta in pausa, quando cambi finestra o quando si scollega il gamepad.

## Leggi le statistiche e salva il rapporto

Apri **Progetto → Statistiche** per leggere misure, collaudi, giunti, prezzi registrati e l’ultima sessione di Addestra disponibile nel profilo. Premi **Aggiorna** per rilevare di nuovo la scena. **Esporta rapporto PDF** salva quattro pagine A4 con le misure e i riferimenti di progetto. **Apri ultimo PDF** apre il file appena salvato.

## Prova la voce e la visione

Apri **Progetto → Assistente**. Scrivi «cammina» oppure premi **Parla** e pronuncialo. Il microfono parte quando lo chiedi. Puoi provare lo stesso comando con **Apri audio**. Le risposte sonore sono i quattro versi Pollen per conferma, errore, felicità e curiosità. Puoi sentirli con **Ascolta verso**.

Premi **Camera del gemello** per analizzare l’inquadratura simulata, oppure **Apri immagine** per una foto dal PC. Voce e visione lavorano in locale. Registra un volto solo con il consenso della persona. **Cancella volti** rimuove i volti registrati.

## Addestra e confronta

Apri **Addestra** e premi **Verifica la GPU** dopo aver configurato l’ambiente di addestramento. Scegli l’obiettivo e leggi cosa impara il robot. **Sessione lunga** usa 128 ambienti, 2.000 aggiornamenti e un checkpoint ogni 50. Premi **Avvia addestramento** per vedere le pose e i grafici. **Ferma al prossimo checkpoint** conclude con un salvataggio. **Riprendi ultimo checkpoint** riapre la sessione selezionata anche dopo aver chiuso Studio. [Tempi misurati sulla RTX 4050](addestramento-rtx4050.md)

Nel riquadro **Ambienti in diretta** scegli quanti ambienti seguire e la disposizione **In griglia** oppure **Uno alla volta**. In quest'ultima puoi scegliere l'ambiente da osservare. La lettera **R** indica che è iniziato un nuovo episodio. La **S** indica una spinta del simulatore.

In **Risultati**, confronta le traiettorie e le misure alle stesse velocità. **Prova in Simula** apre il checkpoint scelto nel gemello. Per ripristinare il controller di riferimento vai in **Addestra** e premi **Usa rete Pollen**.

## Installazione e dati

Su Windows 11 a 64 bit apri il setup e scegli **Installa**. Al termine puoi avviare Studio dalla procedura o dal menu Start. Simulazione, voce e visione sono incluse nel setup offline. L’addestramento richiede il runtime Linux per WSL 2 e una GPU NVIDIA compatibile con CUDA. Le prove CAD, del runtime e di elettronica richiedono anche i rispettivi strumenti descritti nel manuale.

**Apri dati e registro** apre la cartella personale. I rapporti, i file CSV e i modelli esportati si trovano in `runs`. La cronologia dell’assistente e i volti registrati si trovano in `assistant`. Puoi copiare queste cartelle per fare un backup prima di spostarti su un altro PC.

## Se qualcosa si blocca

- **Studio si riapre nella stessa finestra.** Se la finestra è ridotta a icona, usa la voce nel menu Start per riportarla in primo piano.
- **Un file del programma manca o è danneggiato.** Chiudi Studio e riapri il setup nella stessa posizione. Il setup riscrive i file dell’app e conserva la cartella personale.
- **La vista è lenta.** Controlla in **Impostazioni → Sistema → Schermo → Grafica** che Studio usi la GPU ad alte prestazioni. In modalità batteria ripeti la prova con l’alimentatore collegato.
- **Il microfono non risponde.** Verifica il dispositivo di ingresso e l’accesso per le app desktop nelle impostazioni di Windows. **Apri audio** permette di provare il riconoscimento su un file.
- **L’app non parte.** Apri `%LOCALAPPDATA%\Microduck Studio\runs\startup\studio.log` per trovare l’errore di avvio. In una copia di sviluppo il registro si trova dentro la cartella del progetto.
