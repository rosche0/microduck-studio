# Ambienti in diretta e reset di episodio

## Come usare la vista

Apri **Addestra**. In **Ambienti in diretta** scegli **1**, **4**, **32**, **64** o **128 ambienti**. **In griglia** mostra le pose dello stesso passo PPO. **Uno alla volta** permette di selezionare un ambiente per numero. Se la sessione usa meno ambienti, Studio mostra quelli disponibili. Il numero di simulazioni usato per addestrare si imposta in **Opzioni e checkpoint**.

**R** segnala una ripartenza di episodio. In vista singola compare anche il motivo, durata massima oppure fine anticipata. **S** segnala una spinta registrata dal simulatore. Nella stessa vista la posizione X in metri è relativa all'origine dell'ambiente selezionato.

## Verifica del movimento all'indietro

Il 3 dicembre 2026 sono state registrate le pose e gli eventi di 128 ambienti sulla RTX 4050 Laptop. La prova Pollen mjlab VelStand è partita dal checkpoint Pollen e ha eseguito 51 aggiornamenti. Newton piano è partito da zero e ne ha eseguiti 32. Entrambi hanno usato il seme 42. La posizione della radice e i giunti sono letti dopo il passo del simulatore. Un reset può quindi essere già compreso nella nuova posa. La diagnosi incrocia le posizioni fra campioni consecutivi con i reset e le spinte avvenuti nell'intervallo, anche quando il visualizzatore salta un passo PPO.

| Misura sulla registrazione | Pollen mjlab | Isaac Lab Newton |
|---|---:|---:|
| Aggiornamenti PPO | 51 | 32 |
| Fotogrammi trasmessi | 695 | 361 |
| Intervalli fra pose, sommati sui 128 ambienti | 88.832 | 46.080 |
| Arretramenti sull'asse X di almeno 8 cm | 83 | 1.206 |
| Arretramenti sull'asse X di almeno 8 cm coincisi con un reset | 83 | 1.206 |
| Salto sul piano di almeno 8 cm, coinciso con un reset | 182 su 182 | 2.851 su 2.851 |
| Spinte registrate | 1.090 | 0 |
| Massimo spostamento sul piano in un singolo passo senza reset o spinta | 18,33 mm | 16,68 mm |
| Massima variazione di un giunto in un singolo passo senza reset o spinta | 20,98° | 17,71° |

Un esempio Newton ha riprodotto il comportamento segnalato. Nell'ambiente 47 il reset al passo 19 ha spostato X da +0,236 m a −0,046 m. Al passo 44, 0,50 s simulati dopo, il tronco era a 34,4 mm da terra con inclinazione di circa 64°. Nell'intervallo il simulatore ha registrato zero reset ulteriori e zero spinte. Nella prova Pollen, una spinta al passo 276 nell'ambiente 113 è coincisa con una discesa del tronco da 80,6 a 72,3 mm nello stesso intervallo, senza reset. La vista visualizza questi eventi e le pose ricevute.

In una seconda prova Newton, avviata dal checkpoint Pollen e durata 26 aggiornamenti, sono state registrate 259 spinte. La prima visibile nei campioni è avvenuta al passo 154 nell'ambiente 29. Il contatore è stato letto dal simulatore fino al passo 623. La sessione ha completato 79.872 passi CUDA e salvato `model_3775.pt`.

È stato riprodotto un difetto separato con due registrazioni reali di task Pollen. Passando da VelStand con 28 angoli pubblicati alla camminata con 14, il modello grafico conservava fino a 2,02° sui giunti passivi della posa precedente. Con il ripristino alla posizione neutra dei giunti assenti, lo scarto residuo misurato è 0,00°.

## Prove da checkout pulito

Sono passate 23 procedure, inclusi 29 test unitari. Il collaudo della diretta ha aperto tutte le dieci combinazioni con Pollen e Newton, selezionato l'ambiente 128 e lasciato attiva la griglia completa fino al checkpoint. Ogni sessione ha completato 51 aggiornamenti da 128 ambienti per 156.672 passi PPO. Le due griglie da 128 hanno prodotto 128 immagini distinte con un solo riferimento temporale per griglia. Il confronto delle posizioni delle mesh con la cinematica MuJoCo a parità di posa ha misurato uno scarto di 0 m.

| Misura con la griglia da 128 | Pollen mjlab | Isaac Lab Newton |
|---|---:|---:|
| Aggiornamenti grafici al secondo | 4,44 | 4,85 |
| Intervallo al 95º percentile del timer Qt impostato a 16 ms | 23,80 ms | 23,35 ms |
| Passi CUDA al secondo, mediana nella parte finale con griglia | 1.110 | 1.636 |
| Aggiornamenti PPO considerati per la mediana | 40 | 35 |

Il passaggio alla **Guida** ha sospeso il disegno mentre arrivavano altre pose dal trainer. Tornando in **Addestra** la vista ha ripreso dall'ultimo campione ricevuto. Dopo il salvataggio di `model_50.pt` è rimasta disponibile l'ultima posa. [Dati e revisioni dei collaudi](evidence/addestra-diretta.json)

## Prove sulla versione Windows installata

L'aggiornamento alla 0.8.0 ha richiesto 87,17 s e ha mantenuto invariati gli SHA-256 di tutti e 16 i file controllati del profilo. Le dieci combinazioni della diretta sono state riprovate con entrambi i trainer dal pacchetto installato. Ognuno ha eseguito 156.672 passi CUDA e salvato `model_50.pt`.

| Misura sulla RTX 4050 Laptop con griglia da 128 | Pollen mjlab | Isaac Lab Newton |
|---|---:|---:|
| Immagini distinte in ogni griglia della prova | 128 | 128 |
| Aggiornamenti grafici al secondo | 4,43 | 4,92 |
| Intervallo al 95º percentile del timer Qt impostato a 16 ms | 22,22 ms | 22,33 ms |
| Passi CUDA al secondo, mediana nella parte finale con griglia | 1.272 | 1.693 |

Con la stessa ricetta Pollen, le due esecuzioni da riga di comando hanno misurato una mediana di 1.279,5 passi/s con il flusso di quattro pose e di 1.253,5 passi/s con il flusso compatto da 128. Entrambe hanno completato 51 aggiornamenti. Il dato della sessione con la griglia aperta è misurato separatamente nella tabella. [Dati e revisioni dei collaudi](evidence/addestra-diretta.json)

Con 60 pose identiche di quattro ambienti e trainer fermo, il 95º percentile del tempo di aggiornamento è stato 10,25 e 10,95 ms nella 0.7.0 e 10,50 e 10,49 ms nella 0.8.0. Il 95º percentile per 60 griglie da 128 riquadri è stato 39,15 ms. In diretta una griglia da 128 usa le pose di tutti i 128 ambienti del campione mostrato. La vista limita la frequenza degli aggiornamenti grafici per lasciare risorse al trainer.

Nel pacchetto hanno passato il collaudo aggiuntivo anche le emozioni, i controlli nativi e la fluidità di Simula. La misura delle emozioni ripetuta nel pacchetto 0.8.0 coincide con quella della 0.7.0. Studio è stato riaperto dal menu Start sulla scheda Addestra con il profilo esistente.
