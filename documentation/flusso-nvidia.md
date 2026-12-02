# Il flusso Microduck della demo NVIDIA

La presentazione di riferimento è la demo GTC di Berlino del 21 ottobre 2026. NVIDIA mostra un percorso a ostacoli creato con gli strumenti Omniverse, fisica Newton, raccolta parallela di esperienze e aggiornamento della policy con Isaac Lab. La valutazione della policy viene eseguita dopo l'addestramento in un ambiente simulato. [Dimostrazione NVIDIA](https://www.youtube.com/watch?v=bXNTUB209KE) · [Descrizione tecnica NVIDIA](https://developer.nvidia.com/blog/using-ai-agents-to-teach-robots-like-microduck-to-walk-in-simulation/)

La ricetta ufficiale Microduck usa Newton con il solutore MJWarp, il modello servo BAM, il gioco degli ingranaggi opzionale e PPO tramite RSL-RL. Il task piano e quello irregolare permettono di partire dalla locomozione e aumentare la difficoltà quando la policy sopravvive e segue i comandi. L'actor usa 61 osservazioni e comanda 14 articolazioni. [Ricetta Isaac Lab](https://isaac-sim.github.io/IsaacLab/main/source/how-to/train_microduck.html) · [Esportazione e interfaccia Microduck](https://huggingface.co/blog/nvidia/microduck-isaac-lab-sim-to-real)

La configurazione ufficiale descrive 4.096 ambienti per il piano e 16.384 per il terreno irregolare. Sul Victus la RTX 4050 Laptop espone 6.141 MiB di VRAM e il driver 621.24. Il numero di ambienti sostenibile e la qualità della rete si misurano per ogni profilo. Isaac Lab 3 fornisce un'installazione Newton senza l'interfaccia Isaac Sim. [Installazione kit-less Isaac Lab](https://docs.nvidia.com/isaaclab/3.0/isaac-lab/installation)

## Flusso in Microduck Studio

**Simula** apre il gemello e i controlli manuali. **Addestra** riunisce la scelta del task, l'avvio e il monitoraggio 3D. **Risultati** mostra le prove prima e dopo e permette di riprodurle. **Progetto** apre assistente, componenti, elettronica, FreeCAD, diagnostica e runtime.

**Verifica la GPU** esegue tre iterazioni con 32 ambienti. La configurazione scelta per una sessione di addestramento rimane disponibile. **Confronta i checkpoint** ripete una prova nominale a entrambe le velocità. Per le sessioni di più di tre iterazioni esegue anche dodici condizioni per velocità, uguali fra i due modelli, con tensione, caduta di tensione virtuale, attrito e ritardo variati.

**Valuta al termine** avvia automaticamente esportazione e confronto. La sessione conserva misure e log. **Ferma al prossimo checkpoint** conclude la raccolta dopo il salvataggio della rete. **Prova in Simula** controlla l'hash del checkpoint misurato e lo carica nel gemello in pausa.

## Risultato misurato con il backend Pollen

I checkpoint `model_0` e `model_44` della sessione di 45 iterazioni sono stati verificati con `training.evaluate_onnx --robust` sullo stesso gemello Becco. Le 24 condizioni usano i semi 12–23 e i comandi di 0,15 e 0,25 m/s. In entrambe le velocità 12 prove su 12 rientrano nelle soglie per ciascuna rete.

| Comando | Scarto medio prima | Scarto medio dopo |
|---|---:|---:|
| 0,15 m/s | 6,30 mm/s | 6,03 mm/s |
| 0,25 m/s | 4,16 mm/s | 1,30 mm/s |

Nella prova nominale con il solo comando di 0,15 m/s, lo scarto aumenta da 0,85 a 7,42 mm/s. [Sessione, metriche nominali e hash](addestramento-misure.md)

## Qualifica indipendente delle reti esportate

Tre candidate, una da Pollen mjlab e due da Newton, sono state valutate sul gemello Becco con i semi 12–23. La rete `model_44.onnx`, ottenuta da VelStand Pollen in 45 aggiornamenti e 34.560 passi, ha ottenuto lo scarto medio minore tra le candidate con tutte le prove entro soglia. Il confronto con il checkpoint Pollen di partenza `model_3750.onnx` è stato ripetuto con dodici semi distinti, da 72 a 83.

| Comando | Prima | Dopo | Scarto medio prima → dopo |
|---|---:|---:|---:|
| 0,15 m/s | 12 su 12 | 12 su 12 | 6,01 → 5,49 mm/s |
| 0,25 m/s | 12 su 12 | 12 su 12 | 2,66 → 1,55 mm/s |

Nella singola prova nominale la rete selezionata ha camminato a 0,14258 e 0,24872 m/s. La rete iniziale ha misurato 0,14784 e 0,24862 m/s. La prima velocità nominale peggiora dello 0,00526 m/s e resta entro le soglie. Il rapporto locale è in `runs/policy-evaluation/Pollen-qualifica-indipendente/result.json`.

## Newton da zero e trasferimento al gemello Becco

| Sessione | Aggiornamenti | Passi raccolti | Durata media a inizio e fine addestramento |
|---|---:|---:|---:|
| Piano, comandi generali, 128 ambienti | 640 | 1.966.080 | 20,08 → 91,73 passi |
| Piano, marcia avanti, 256 ambienti | 720 | 4.423.680 | 13,33 → 504,82 passi |

Nella sessione a 256 ambienti i comandi lineari erano compresi tra 0,08 e 0,28 m/s, con laterale e imbardata a zero. La ricompensa media per episodio passa da 1,76 a 54,31 durante l'addestramento. Il miglior candidato al confronto di trasferimento è `model_480.onnx`. Nel gemello Becco i suoi 24 casi indipendenti restano fuori soglia. Nelle prove nominali raggiunge 0,02762 e 0,02676 m/s. Anche il miglior candidato della sessione a 128 ambienti rimane fuori soglia in tutti i 24 casi. Le traiettorie e le curve di entrambe le sessioni sono disponibili in **Risultati**.

Il valutatore ufficiale Newton ha ripetuto i primi episodi in 32 ambienti con il seme indipendente 371, usando lo stesso profilo di comandi avanti. Dal checkpoint 0 al 480 la durata media passa da **0,766 a 12,035 s** e la ricompensa da **4,441 a 102,376**. Le cadute passano da **32 a 26 su 32**. Sei episodi raggiungono il limite di 20 s.

Nella seconda esecuzione con ripresa delle pose la durata media passa da 0,766 a 10,981 s e le cadute da 32 a 25 su 32. Il video locale `runs/studio-03/Newton-prima-dopo.mp4` mostra il primo ambiente delle due reti, con episodi di 0,86 e 5,54 s.

Partendo dai pesi Pollen col profilo Newton conservativo, 60 aggiornamenti e 46.080 passi producono 12 prove su 12 entro soglia per velocità sui semi 12–23. Rispetto alla partenza, lo scarto medio passa da 6,38 a 6,78 mm/s e da 3,57 a 9,42 mm/s. Il profilo con aggiornamenti più aggressivi riduce i casi riusciti a 1 su 12 e 0 su 12. Il checkpoint Pollen affinato resta la scelta supportata dalle misure sul gemello.

## Prestazioni della vista a quattro ambienti

Due prove prima e dopo hanno ripetuto le stesse 60 pose in quattro ambienti registrati da Newton. Il nuovo renderer unisce le quattro viste in un solo framebuffer e legge i pixel una volta. Sulla RTX 4050 Laptop il 95º percentile scende da 29,50 a 25,35 ms nella prima prova e da 39,43 a 32,48 ms nella seconda. La risoluzione di ogni riquadro passa da 720 × 480 a 480 × 320. Il test richiede quattro immagini distinte con contenuto e verifica che la riproduzione delle pose lasci invariato il contatore della fisica locale.
