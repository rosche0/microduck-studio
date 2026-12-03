# Addestramento locale su RTX 4050

La distro WSL2 `Microduck-Ubuntu` usa il checkout Pollen in `/opt/microduck/microduck_rl`, con il proprio `uv.lock`. PyTorch 2.9.1 + CUDA 12.8 e MuJoCo Warp hanno completato la prova locale. Il profilo di verifica usa 32 ambienti, 8 step per ambiente e 3 iterazioni. Lo script per sessioni più lunghe parte da 128 ambienti, con parametri sovrascrivibili. La capacità massima a 6 GB va misurata per ciascun task.

Il task predefinito è `Mjlab-VelStand-Flat-Backlash-MicroDuck`, con domain randomization, BAM e ritardi come da configurazione Pollen. La prova ha eseguito il bootstrap con i checkpoint esperti Pollen pubblici. I log TensorBoard, i file di configurazione e i checkpoint della prova sono in `runs/mjlab` e nella distro. L'ONNX di prova incorpora il normalizzatore e ha superato un'inferenza CPU su osservazione MuJoCo [1,61] → [1,14]. La qualità dei pesi di prova richiede addestramento e valutazione ulteriori.

## Esperienza, dimostrazioni e comandi

Una sessione PPO aggiorna i pesi con le traiettorie simulate e le ricompense del task. In **Addestra**, **Verifica la GPU** avvia il profilo breve VelStand. Dopo aver esportato un checkpoint, **Valuta ONNX VelStand** esegue entrambe le reti sul gemello Becco e salva il confronto con l'hash del file. Il pulsante **Prova nel gemello** permette di guidare la rete candidata. La marcia durante un normale utilizzo usa pesi fissi. I comandi vocali chiedono azioni al controller con una scadenza.

L'addestramento da dimostrazioni richiede una traccia sincronizzata di osservazioni e azioni dell'insegnante, un algoritmo di imitazione e prove di validazione distinte. La telemetria di Studio documenta il controllo eseguito. La pipeline di imitazione e l'aggiornamento dei pesi durante l'uso rimangono da sviluppare.

## Diretta e confronto tra checkpoint

I trainer inviano la posa della radice, gli angoli dei giunti e gli eventi fino ai primi 128 ambienti CUDA, al massimo 10 volte al secondo. La frequenza dipende dai passi effettivamente eseguiti durante la raccolta delle esperienze. Studio mostra 1, 4, 32, 64 o 128 ambienti e può inquadrare ciascuno singolarmente. La griglia aggiorna insieme tutti i riquadri con dati dello stesso passo e limita il lavoro grafico per mantenere reattivi i controlli. **R** indica un nuovo episodio, **S** una spinta del simulatore. I grafici usano la ricompensa media per episodio, l'errore di velocità XY e la durata media degli episodi quando il trainer li pubblica.

L'opzione **Parti dalla camminata Pollen** carica pesi, normalizzatore e ottimizzatore di `velocity2/441tzs6d_3750` dalla revisione Hugging Face fissata nel launcher. Il curriculum VelStand riparte insieme alla sessione usando la modalità ufficiale `MICRODUCK_WARM_START`. [Procedura checkpoint Pollen](https://github.com/pollen-robotics/microduck_rl/blob/0daab160d3fb1c2cbaba16a4a19052f36709dd9e/docs/training_checkpoints.md)

**Confronta primo e ultimo checkpoint** esporta il primo e l'ultimo file `.pt` salvati della sessione VelStand. La valutazione fa partire ogni checkpoint con 1,5 s di assestamento e registra 5 s di marcia. Lo stesso controllo, scena Becco e profilo lavorano per entrambe le reti. Il report contiene misure, SHA-256 e pose registrate a 25 Hz. Una sessione di tre iterazioni collauda la pipeline. La capacità di marcia si giudica con velocità misurata, appoggi alternati e stabilità a entrambe le velocità.

## Comandi

Esegui questi comandi da una shell del progetto nella distro, come utente `ducklab`.

```bash
bash training/mjlab.sh smoke
bash training/mjlab.sh smoke --agent.resume True --agent.load-run '.*victus_smoke' --agent.load-checkpoint model_2.pt --agent.run-name victus_resume
bash training/mjlab.sh train --agent.max-iterations 100 --agent.run-name valutazione_piano
bash training/mjlab.sh warm --env.scene.num-envs 32 --agent.max-iterations 45
bash training/mjlab.sh export --checkpoint-file /percorso/assoluto/model_2.pt
```

`MICRODUCK_TASK` seleziona un task dell'[elenco Pollen](https://github.com/pollen-robotics/microduck_rl/tree/0daab160d3fb1c2cbaba16a4a19052f36709dd9e#tasks). Il launcher non invia risultati a W&B. L'esportatore ufficiale scrive `output.onnx` nel checkout RL.

Il confronto offline tra due revisioni ufficiali si esegue su Windows con `python -m training.compare_official`. Al primo uso scarica il solo grafo v8 con SHA-256 fissato. Le prove usano comandi e condizioni geometriche identiche.

Il confronto della rete locale si ripete con `python -m training.evaluate_onnx percorso/al/modello.onnx`. Il risultato registra i contatti dei due piedi, la velocità media e gli scostamenti dopo cinque secondi. Il superamento del contratto ONNX abilita l'ispezione del modello. La qualità della marcia si valuta con le metriche della prova.

Per il confronto fra due checkpoint VelStand esportati usa `python -m training.evaluate_onnx ultimo.onnx --baseline primo.onnx`. Il report riproducibile in Studio è in `runs/policy-evaluation`.

`python -m training.select_checkpoints primo.onnx candidato1.onnx candidato2.onnx --out runs/policy-evaluation/qualifica` ordina le reti per numero di prove riuscite alla velocità meno affidabile, numero totale di prove riuscite e scarto medio. Il confronto `result.json` ripete la prova sul candidato scelto con dodici semi aggiuntivi distinti da quelli di selezione. `selection.json` conserva le misure di tutte le reti considerate.

## Isaac Lab e Newton su WSL2

Il launcher usa Isaac Lab alla revisione `467b34575a08c73e5da40b9e61f3c3a202221916`, Python 3.12 e il suo `uv.lock`. L'installazione WSL usa il checkout Linux `/opt/microduck/isaaclab-467b345` e `uv sync --frozen --python /usr/bin/python3.12 --python-preference only-system`. L'installazione senza Isaac Sim esegue il task ufficiale con il solutore Newton MJWarp. [Documentazione di installazione](https://docs.nvidia.com/isaaclab/3.0/isaac-lab/installation)

```bash
bash training/isaaclab.sh list
bash training/isaaclab.sh train flat --num_envs 16 --max_iterations 3 --seed 42 agent.save_interval=1
bash training/isaaclab.sh warm flat --num_envs 32 --max_iterations 60 --seed 42
bash training/isaaclab.sh export flat /percorso/model_2.pt /percorso/rete.onnx
```

L'estensione legge le pose dopo il passo di Newton, inclusi i reset effettuati nello stesso passo. L'esportatore usa la riproduzione RSL-RL di Isaac Lab e incorpora i pesi nel file ONNX. La valutazione Windows esegue le reti su MuJoCo nella stessa scena e negli stessi profili. [Flusso e risultati](../documentation/flusso-nvidia.md)

**Parti dalla camminata Pollen** in modalità Isaac Lab carica lo stesso checkpoint pubblico della prova Pollen e ne verifica lo SHA-256. Usa un tasso di apprendimento fisso di 0,00005 e due epoche per aggiornamento. Il rapporto confronta una copia del checkpoint iniziale con l'ultimo salvato.

Il profilo sperimentale avanti da zero usa il task ufficiale piano, simmetria, 256 ambienti, 24 passi per ambiente per aggiornamento e seme 104. I valori qui sotto riproducono il profilo usato per la sessione da 4.423.680 passi. [Misure Newton e trasferimento](../documentation/flusso-nvidia.md#newton-da-zero-e-trasferimento-al-gemello-becco)

```bash
bash training/isaaclab.sh train flat --num_envs 256 --max_iterations 720 --seed 104 \
  --agent rsl_rl_with_symmetry_cfg_entry_point agent.save_interval=60 \
  agent.actor.distribution_cfg.init_std=0.30 agent.algorithm.entropy_coef=0.005 \
  'env.commands.base_velocity.ranges.lin_vel_x=[0.08,0.28]' \
  'env.commands.base_velocity.ranges.lin_vel_y=[0.0,0.0]' \
  'env.commands.base_velocity.ranges.ang_vel_z=[0.0,0.0]' \
  env.commands.base_velocity.rel_turn_in_place_envs=0.0
```
