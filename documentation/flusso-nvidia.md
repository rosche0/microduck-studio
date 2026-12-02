# Il flusso Microduck della demo NVIDIA

La presentazione di riferimento è la demo GTC di Berlino del 21 ottobre 2026. NVIDIA mostra un percorso a ostacoli creato con gli strumenti Omniverse, fisica Newton, raccolta parallela di esperienze e aggiornamento della policy con Isaac Lab. La valutazione della policy viene eseguita dopo l'addestramento in un ambiente simulato. [Dimostrazione NVIDIA](https://www.youtube.com/watch?v=bXNTUB209KE) · [Descrizione tecnica NVIDIA](https://developer.nvidia.com/blog/using-ai-agents-to-teach-robots-like-microduck-to-walk-in-simulation/)

La ricetta ufficiale Microduck usa Newton con il solutore MJWarp, il modello servo BAM, il gioco degli ingranaggi opzionale e PPO tramite RSL-RL. Il task piano e quello irregolare permettono di partire dalla locomozione e aumentare la difficoltà quando la policy sopravvive e segue i comandi. L'actor usa 61 osservazioni e comanda 14 articolazioni. [Ricetta Isaac Lab](https://isaac-sim.github.io/IsaacLab/main/source/how-to/train_microduck.html) · [Esportazione e interfaccia Microduck](https://huggingface.co/blog/nvidia/microduck-isaac-lab-sim-to-real)

La configurazione ufficiale descrive 4.096 ambienti per il piano e 16.384 per il terreno irregolare. Sul Victus la RTX 4050 Laptop espone 6.141 MiB di VRAM e il driver 621.24. Il numero di ambienti sostenibile e la qualità della rete si misurano per ogni profilo. Isaac Lab 3 fornisce un'installazione Newton senza l'interfaccia Isaac Sim. [Installazione kit-less Isaac Lab](https://docs.nvidia.com/isaaclab/3.0/isaac-lab/installation)

## Flusso in Microduck Studio

**Simula** apre il gemello e i controlli manuali. **Addestra** riunisce la scelta del task, l'avvio e il monitoraggio 3D. **Risultati** mostra le prove prima e dopo e permette di riprodurle. **Progetto** apre assistente, componenti, elettronica, FreeCAD, diagnostica e runtime.

**Verifica la GPU** esegue tre iterazioni con 32 ambienti. La configurazione scelta per una sessione di addestramento rimane disponibile. **Confronta i checkpoint** ripete una prova nominale a entrambe le velocità. Per le sessioni di più di tre iterazioni esegue anche dodici condizioni per velocità, uguali fra i due modelli, con tensione, caduta di tensione virtuale, attrito e ritardo variati.

## Risultato misurato con il backend Pollen

I checkpoint `model_0` e `model_44` della sessione di 45 iterazioni sono stati verificati con `training.evaluate_onnx --robust` sullo stesso gemello Becco. Le 24 condizioni usano i semi 12–23 e i comandi di 0,15 e 0,25 m/s. In entrambe le velocità 12 prove su 12 rientrano nelle soglie per ciascuna rete.

| Comando | Scarto medio prima | Scarto medio dopo |
|---|---:|---:|
| 0,15 m/s | 6,30 mm/s | 6,03 mm/s |
| 0,25 m/s | 4,16 mm/s | 1,30 mm/s |

Nella prova nominale con il solo comando di 0,15 m/s, lo scarto aumenta da 0,85 a 7,42 mm/s. [Sessione, metriche nominali e hash](addestramento-misure.md)
