# Audit di Microduck Studio

4 dicembre 2026 · HP Victus, Windows 11 e NVIDIA GeForce RTX 4050 Laptop. Le prove con scrittura di file usano profili di collaudo dedicati. I risultati storici sono conservati nelle evidenze di ciascuna versione.

## Verifiche per scheda

| Scheda | Evidenza osservata |
|---|---|
| Inizio | Avvio dal menu Start. La schermata mostra HOME a 250,000 mm, massa simulata 737,24 g e 15 attuatori. Le scorciatoie aprono le viste richieste. |
| Simula | Camminata, mouse, tastiera, spinta, rialzata, percorso e presa esercitati dalla copia installata. In Diagnostica la velocità media in Becco era 0,1464 m/s con 0,15 richiesti e 0,2517 m/s con 0,25 richiesti. Recupero dalla spinta dopo 0,58 s. Il banco ha misurato un sollevamento della bacchetta e la tenuta su entrambi i lati del becco. |
| Vita | Scelte da 1 a 4 e una scena a 32 paperotti con 480 attuatori. Tre caratteri, saluti, risposta, invito, rincorsa autonoma e reazione del timido. Il menu Umori agisce sull’animale inquadrato. Sbadiglio al termine di una rincorsa a 13,72 s simulati nella prova con tre paperotti. |
| Movimenti reali | Quattro umori provati dalla GUI con escursioni di testa e becco misurate. Il cursore ha mosso separatamente tutti i cinque giunti. Il test manuale del becco ha misurato estremi medi di −3,26° e +29,16°. La vista mostra le corse Pollen accanto agli angoli simulati in diretta. [Misure dei gesti](evidence/studio-013-motions.json) |
| Ambiente | Variazioni applicate a tensione, attrito, caduta di tensione, ritardo e gioco meccanico. Prove di scale, rampe e fondo scivoloso. In Vita l’editor salva e ricarica tre oggetti. Verificati attraversamento autonomo, deviazione e spostamento della palla di 15,13 mm con contatto. |
| Meccanica | Vista esplosa, scocca nascosta e posa di ispezione esercitate. In Produzione, esportazione FreeCAD e riapertura di cinque solidi STEP. Altezza dei due assiemi esportati di 250,0000005 mm. |
| Sensori | La camera renderizza la scena. La matrice ToF ha 64 zone e cambia con la posa della testa. Le due IMU restituiscono letture finite durante la prova. |
| Telemetria | Grafici e salvataggio CSV durante la marcia e le interazioni. Il CSV della prova registra comandi e misure dei giunti. |
| Addestra | Pollen mjlab ha eseguito 768 passi CUDA su 32 ambienti e salvato `model_2.pt`. La prova da pesi Pollen ha scritto `model_9.pt` dopo 10 aggiornamenti. Isaac Lab Newton ha completato la prova breve CUDA e ha prodotto checkpoint, confronto ed esportazione ONNX. |
| Risultati | Riaperti due confronti di velocità ottenuti da checkpoint reali. Esercitati riproduzione, pausa, cambio condizione, prova della rete nel gemello e ripristino della rete Pollen. I due file ONNX hanno hash distinti. |
| Progetto | Statistiche aggiornabili ed esportazione PDF. Assistente provato con registrazioni umane italiane, immagini e camera del gemello. Controllati anche filtro ed export della distinta. La rilevazione del 1 dicembre riporta €890,68 di voci quotate per il prototipo e 6 voci ancora da quotare. |
| Guida | Guida rapida, manuale, collegamento Addestra e scorciatoia F1 esercitati. Verificata anche la riattivazione della stessa finestra dopo tre avvii ravvicinati. |

Il collaudo audio ha rilevato sull’uscita Realtek dieci richiami di Vita appartenenti a sei tipi, con picco normalizzato 0,391. In Simula ha rilevato il verso della carezza con picco 0,351. Sono passati silenziamento e controlli di tastiera e gamepad virtuale SDL. Il gamepad si è fermato entro 31,8 ms dallo scollegamento simulato.

Diagnostica ha impiegato 96,16 s nel secondo collaudo. KiCad ha esportato schema e PCB della HAT D1. ngspice ha misurato nel circuito di test statico 22,05 A a 5 V con 15 motori in stallo su alimentatore ideale. Il runtime virtuale Pollen ha operato a 50 Hz su WSL2. [Contesto delle prove ingegneristiche](collaudo.md)

## Difetti e limiti emersi

- Vita poteva interrompersi dopo circa 94 minuti simulati perché il controllo confrontava il tempo accumulato con un conteggio ideale. L’errore cumulato supera la precedente soglia di 100 ns a 5.644,70 s. La verifica ora misura l’avanzamento di ogni passo. Le prove su un gemello e su una scena condivisa superano il punto di arresto e rilevano un reset reale di MuJoCo.
- In Studio 0.13.0 Statistiche e PDF attingevano ancora al collaudo delle emozioni della 0.7.0. In 0.13.1 mostrano le misure aggiornate e riportano anche Stanco. Il PDF è composto da quattro pagine A4 controllate a schermo.
- Diagnostica e l’esportazione dei checkpoint in un primo giro hanno oltrepassato i tempi assegnati dagli script di collaudo. Diagnostica è poi arrivata alla fine e la prova di Risultati ha riaperto il confronto prodotto dall’esportazione. Il piccolo confronto PPO è una prova della filiera. I pesi nuovi non raggiungono la velocità richiesta nel gemello.
- Nel runtime Pollen virtuale senza correzioni Studio, dopo 8 s sono stati rilevati 1 cm a 0,15 m/s richiesti e 92 cm a 0,25 m/s richiesti. Le due prove di velocità del controller Studio sono riportate separatamente.
- La RTX 4050 ha renderizzato Simula e Vita. Sotto il carico del collaudo, la scena Vita a 32 ha impiegato circa 6,21 s reali per avanzare di 1,50 s simulati. La resa grafica verificata e la velocità della fisica sono due misure distinte.

## Verifiche ancora aperte

Il perimetro del collaudo è il gemello su questo PC. Restano da provare il robot assemblato, il trasferimento e la calibrazione hardware, l’autonomia e la termica. Le coperture elettriche e gli assiemi di riferimento richiedono misure di banco e quote di produzione. Non era collegato un gamepad fisico. La voce è stata provata con campioni umani registrati. Il microfono con la voce del proprietario, l’addestramento completo da 2.000 aggiornamenti e la qualità di una rete qualificata richiedono prove distinte. L’imitazione da dimostrazioni e l’apprendimento continuo durante l’uso restano da realizzare. [Milestone](roadmap.md) · [Addestramento](../training/README.md)

In questo audit restavano aperte anche la prova lunga con la griglia a 128 e la ripresa da checkpoint.

## Aggiornamento dopo l’audit

L’audit è stato condotto sulla 0.13.0. In seguito Studio è stato aggiornato alla 0.13.1 e riaperto dal menu Start. Tutti i 22 file del profilo coincidevano prima e dopo l’installazione. La verifica della copia installata ha confermato Stanco in Statistiche e l’esportazione del PDF di Progetto. [Verifica dell’installazione](evidence/studio-0131-installation.json)
