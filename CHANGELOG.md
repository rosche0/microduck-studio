# Changelog

## 0.13.1

- **Statistiche** e il rapporto PDF includono Stanco e le misure di testa e becco del collaudo 0.13.0.

## 0.13.0

- **Simula → Movimenti reali** inquadra collo, testa e becco. Mostra le cinque corse documentate, gli angoli in diretta e i comandi per provare ciascun movimento.
- Risata, curiosità, spavento e sbadiglio muovono i giunti del gemello. **Umori** applica il gesto al paperotto inquadrato in **Vita**. Una rincorsa completata può terminare con uno sbadiglio.
- Simula controlla il progresso del tempo a ogni passo fisico. Evita l’arresto dopo una sessione lunga dovuto all’arrotondamento del tempo accumulato.

## 0.12.1

- L’elenco di Vita mostra per intero i tre caratteri iniziali anche con il ridimensionamento del testo impostato in Windows.

## 0.12.0

- In **Vita** partono un paperotto curioso, uno giocherellone e uno timido. Il carattere influisce su distanza, risposta, esplorazione e disponibilità al gioco.
- Il giocherellone può invitare un vicino dopo un incontro. Quando l’altro accetta, i due corrono e si seguono attraverso la scena.
- **Suoni** usa le voci del sintetizzatore Microduck per saluti, risposte, movimento, gioco, allerta, riposo e scoperte. È possibile silenziare un verso in corso.

## 0.11.0

- **Suoni** attiva i versi Pollen in Simula e durante gli incontri di Vita.
- In **Vita** inserisci il numero di paperotti e premi **Applica**. Le scene grandi vengono preparate in sottofondo.
- **Modifica percorso** permette di posare, orientare, salvare e riaprire oggetti. I paperotti possono spingere la palla, attraversare rampe e soglie, e aggirare gli ostacoli.

## 0.10.0

- **Segui cursore** orienta i giunti di testa mentre il mouse si sposta nella scena.
- **Simula → Vita** mette da uno a quattro gemelli nella stessa scena MuJoCo con batterie simulate separate, marcia Pollen e comportamenti autonomi.
- Con più paperotti, gli incontri dipendono da distanza, orientamento, spazio disponibile e aperture del becco osservate.

## 0.9.0 · 3 dicembre 2026

- **Gioca col mouse** accarezza il paperotto con un clic o lo spinge nella direzione del trascinamento. Le emozioni hanno anche gesti più contenuti durante la marcia.
- **Terreno** offre tre corsie con gradini, rampe e un pavimento a basso attrito. Il punto di partenza e la vista d’insieme si scelgono in Simula.
- **Progetto → Statistiche** riunisce misure del gemello, collaudi, addestramento e distinta, con esportazione in PDF A4.
- In **Simula** il selettore **Guida manuale** permette di scegliere tastiera e gamepad. I comandi tornano a zero in pausa, cambiando finestra o scollegando il gamepad.

## 0.8.0 · 3 dicembre 2026

- **Ambienti in diretta** permette di seguire 1, 4, 32, 64 o 128 ambienti in griglia oppure di sceglierne uno a schermo.
- La vista segnala i reset di episodio e le spinte registrate da Pollen mjlab e Isaac Lab Newton.
- Corretto il riuso dei valori dei giunti passivi passando a un task che invia solo i giunti attivi.

## 0.7.0 · 3 dicembre 2026

- Cinque emozioni in Simula con gesti distinti di testa e becco e indicazione dello stato accanto alla vista 3D.
- Carezza, richiamo, spintarella e prove manuali dal menu **Emozioni**. Reazioni automatiche a spinte, cadute e inattività.
- Stato ed evento registrati nella telemetria di Studio. Le manovre e la presa hanno precedenza sui gesti emotivi.

## 0.6.0 · 3 dicembre 2026

- Prova **Presa e sollevamento** in Simula con oggetto libero, misura della tenuta e collaudo con riapertura del becco.
- Sei obiettivi spiegati in Addestra, profili breve e lungo, budget delle ricette e stime locali da misure CUDA sulla RTX 4050.
- Checkpoint confermati a schermo, arresto dopo il salvataggio e ripresa dell’ultimo checkpoint dopo la riapertura.
- Ripristinata l’apertura di **Opzioni e checkpoint** e **Mostra log** in Addestra.
- Valutazioni ONNX singole riproducibili in Risultati, selezione di FreeCAD portatile e apertura della cartella CAD effettiva.

## 0.5.0 · 3 dicembre 2026

- Percorso a ostacoli in Simula con tre soglie fisiche, spinte di lato riproducibili, rialzata e ripartenza.
- Controlli per cambiare il seme delle spinte, vedere l’intero tragitto e leggere i progressi fino al traguardo.

## 0.4.0 · 3 dicembre 2026

- Setup offline per Windows 11 x64 con avvio dal menu Start. Rapporti e dati dell’assistente sono salvati in una cartella personale.
- Panoramica aggiornata e guida accessibile dalla barra e da F1, con collegamenti diretti alle operazioni principali.
- Una finestra per cartella dati. Un nuovo avvio può riaprire la finestra, la guida o un rapporto nella stessa sessione.
- Indicazione di avvio durante la verifica degli asset. La disinstallazione rimuove il runtime e conserva i dati personali.
- Prove di spinta laterale e rialzata in Simula, con misure di recupero e ripresa della camminata.

## 0.3.0 · 2 dicembre 2026

- Navigazione rifatta con Simula, Addestra, Risultati e Progetto. Opzioni avanzate e checkpoint raccolti nel pannello sessione.
- Studio visualizza la posa reale dell'ambiente mjlab durante PPO e traccia la ricompensa RSL-RL.
- Confronto grafico riapribile tra due checkpoint VelStand con prove a 0,15 e 0,25 m/s.
- Avvio VelStand dai pesi della camminata Pollen con curriculum di addestramento reinizializzato.
- Task Microduck ufficiale con Isaac Lab e Newton MJWarp su CUDA, quattro ambienti osservabili ed esportazione ONNX con pesi incorporati.
- Griglia di quattro ambienti realmente in esecuzione. Grafico con ricompensa, errore di velocità e durata dell'episodio.
- Valutazione automatica dopo l'addestramento e apertura del rapporto in Risultati.
- Salvataggio delle metriche della sessione con il rapporto e arresto del PPO al prossimo checkpoint.
- Confronto su 12 condizioni variate per ciascuna velocità, identiche per i due checkpoint.

## 0.2.0 · 1 dicembre 2026

- Assistente locale con comandi vocali italiani, risposta tramite quattro versi originali Pollen, cronologia ed etichette visive.
- Robotics Studio con panoramica, configurazione dinamica, export CAD, collaudo KiCad/SPICE e runtime virtuale WSL2.
- Avvio PPO, ripresa da checkpoint ed esportazione ONNX dai controlli desktop.
- Distinta costi con prezzi retail, fornitori, export CSV e voci aperte. Collaudo integrato di rilascio.

## 0.1.2 · 1 dicembre 2026

- HOME a 250 mm in Studio e negli assiemi FreeCAD Alpha e Becco. La verifica misura anche la postura di equilibrio dopo l'avvio.
- Feedback di velocità e direzione per la marcia rettilinea di VelStand nelle scene Piano e Becco.
- Collaudo a 0,15 e 0,25 m/s con distanza percorsa, appoggi dei piedi e 12 configurazioni di validazione. Telemetria dei comandi richiesti e applicati.

## 0.1.1 · 1 dicembre 2026

- Sweep riproducibile di sensibilità della marcia su 12 semi, con latenza, attrito e parametri BAM.
- Chiusura del simulatore WSL2 senza prompt e con verifica della porta.
- Workflow GitHub con Python 3.12 disponibile sui runner e sweep di sensibilità.
- Camera corretta già in pausa. Aggiunte le misure di contatto mancato nella presa a terra e di spostamento della palla.

## 0.1.0 · 1 dicembre 2026

- Revisioni upstream e policy ufficiali verificate con hash.
- Collaudo nativo MuJoCo con BAM, v10, integrazione `robotd` e benchmark v8.
- Studio Windows con ispezione 3D, scene, comandi, sensori e telemetria esportabile.
- Becco ricostruito con quindicesimo attuatore e separazione delle inerzie.
- FreeCAD di riferimento e cinque solidi STEP verificati con importazione di ritorno.
- Verifica della HAT D1 con KiCad e prova statica in ngspice.
- Train PPO locale, checkpoint, ripresa e verifica dell'ONNX esportato.
