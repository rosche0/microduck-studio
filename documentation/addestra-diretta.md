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
