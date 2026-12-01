# Manovre direzionali in Studio

Su **Piano** e **Becco**, Studio usa una correzione di velocità e traiettoria con la stessa rete VelStand v10. Il comando utente resta la velocità desiderata. Lo stato planare di MuJoCo e la misura dell'imbardata alimentano il controllo a 50 Hz. La telemetria esporta separatamente il comando richiesto e quello che entra nella rete.

| Manovra | Intervallo usato dalla correzione |
|---|---|
| Retromarcia rettilinea | Da −0,10 a −0,20 m/s |
| Traslazione laterale | Da 0,06 a 0,10 m/s in entrambi i versi |
| Rotazione sul posto | Da 0,45 a 1,00 rad/s in entrambi i versi |
| Curva in avanti | Da 0,12 a 0,20 m/s e da 0,25 a 0,45 rad/s in entrambi i versi |

In **Controllo** imposta Avanti, Laterale e Imbardata. Una rotazione a sinistra usa un valore di imbardata positivo. Per una prova in curva imposta 0,15 m/s in avanti, 0 m/s laterali e 0,35 rad/s di imbardata. Con **Fermo** Studio azzera il comando. I comandi fuori dagli intervalli della tabella vanno alla policy diretta. Il controllo longitudinale della marcia rettilinea in avanti segue il [collaudo dedicato](correzioni-home-marcia.md).

## Riproduzione

`python -m simulation.verify_maneuvers` esegue un confronto a coppie con la rete diretta, dalla stessa posa e sulle stesse scene. Ogni prova usa 1,5 s di equilibrio e 5 s di movimento. I 12 semi di validazione variano attrito radente di suole e pavimento, tensione e calo di tensione del BAM e ritardo di controllo. Il report registra velocità planare nel sistema del tronco, rotazione del tronco, distanza dalla traiettoria comandata e inclinazione. Il CSV registra la traiettoria a 50 Hz.

La correzione usa lo stato disponibile nel simulatore e, in alcune manovre, ingressi oltre gli intervalli di campionamento riportati dal task VelStand. La replica fisica richiede odometria, caratterizzazione degli attuatori e prove sulle superfici effettive prima di trasferire quei guadagni. [Configurazione del task Pollen](https://github.com/pollen-robotics/microduck_rl/blob/0daab160d3fb1c2cbaba16a4a19052f36709dd9e/src/mjlab_microduck/tasks/microduck_velocity_env_cfg.py#L643)
