# Addestramento locale su RTX 4050

La distro WSL2 `Microduck-Ubuntu` usa il checkout Pollen in `/opt/microduck/microduck_rl`, con il proprio `uv.lock`. PyTorch 2.9.1 + CUDA 12.8 e MuJoCo Warp hanno completato la prova locale. Il profilo di verifica usa 32 ambienti, 8 step per ambiente e 3 iterazioni. Lo script per sessioni più lunghe parte da 128 ambienti, con parametri sovrascrivibili. La capacità massima a 6 GB va misurata per ciascun task.

Il task predefinito è `Mjlab-VelStand-Flat-Backlash-MicroDuck`, con domain randomization, BAM e ritardi come da configurazione Pollen. La prova ha eseguito il bootstrap con i checkpoint esperti Pollen pubblici. I log TensorBoard, i file di configurazione e i checkpoint della prova sono in `runs/mjlab` e nella distro. L'ONNX di prova incorpora il normalizzatore e ha superato un'inferenza CPU su osservazione MuJoCo [1,61] → [1,14]. La qualità dei pesi di prova richiede addestramento e valutazione ulteriori.

## Esperienza, dimostrazioni e comandi

Una sessione PPO aggiorna i pesi con le traiettorie raccolte nei mondi simulati e il sistema di ricompense del task. In Robotics Studio la pagina **Addestramento** avvia PPO e permette di riprendere un checkpoint o esportarlo in ONNX. La marcia durante un normale utilizzo di Studio usa il feedback sul movimento con pesi fissi. I comandi vocali chiedono azioni al controller con una scadenza.

L'addestramento da dimostrazioni richiede una traccia sincronizzata di osservazioni e azioni dell'insegnante, un algoritmo di imitazione e prove di validazione distinte. La telemetria di Studio documenta il controllo eseguito. La pipeline di imitazione e l'aggiornamento dei pesi durante l'uso rimangono da sviluppare.

## Comandi

Esegui questi comandi da una shell del progetto nella distro, come utente `ducklab`.

```bash
bash training/mjlab.sh smoke
bash training/mjlab.sh smoke --agent.resume True --agent.load-run '.*victus_smoke' --agent.load-checkpoint model_2.pt --agent.run-name victus_resume
bash training/mjlab.sh train --agent.max-iterations 100 --agent.run-name valutazione_piano
bash training/mjlab.sh export --checkpoint-file /percorso/assoluto/model_2.pt
```

`MICRODUCK_TASK` seleziona un task dell'[elenco Pollen](https://github.com/pollen-robotics/microduck_rl/tree/0daab160d3fb1c2cbaba16a4a19052f36709dd9e#tasks). Il launcher non invia risultati a W&B. L'esportatore ufficiale scrive `output.onnx` nel checkout RL.

Il confronto offline tra due revisioni ufficiali si esegue su Windows con `python -m training.compare_official`. Al primo uso scarica il solo grafo v8 con SHA-256 fissato. Le prove usano comandi e condizioni geometriche identiche.
