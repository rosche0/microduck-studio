# Manovre direzionali in Studio

Su **Piano** e **Becco**, Studio usa una correzione di velocità e traiettoria con la stessa rete VelStand v10. Il comando utente resta la velocità desiderata. Lo stato planare di MuJoCo e la misura dell'imbardata alimentano il controllo a 50 Hz. La telemetria esporta separatamente il comando richiesto e quello che entra nella rete.

| Manovra | Intervallo usato dalla correzione |
|---|---|
| Retromarcia rettilinea | Da −0,10 a −0,20 m/s |
| Traslazione laterale | Da 0,06 a 0,10 m/s in entrambi i versi |
| Rotazione sul posto | Da 0,45 a 1,00 rad/s in entrambi i versi |
| Curva in avanti | Da 0,12 a 0,20 m/s e da 0,25 a 0,45 rad/s in entrambi i versi |

In **Controllo** imposta Avanti, Laterale e Imbardata. Una rotazione a sinistra usa un valore di imbardata positivo. Per una prova in curva imposta 0,15 m/s in avanti, 0 m/s laterali e 0,35 rad/s di imbardata. Con **Fermo** Studio azzera il comando. I comandi fuori dagli intervalli della tabella vanno alla policy diretta. Il controllo longitudinale della marcia rettilinea in avanti segue il [collaudo dedicato](correzioni-home-marcia.md).

## Misure da checkout pulito

| Comando su Piano | VelStand diretto | Studio |
|---|---:|---:|
| Retromarcia a −0,15 m/s | −0,0007 m/s | −0,1534 m/s |
| Laterale sinistro a 0,08 m/s | +0,0005 m/s | +0,0756 m/s |
| Laterale destro a −0,08 m/s | +0,0001 m/s | −0,0804 m/s |
| Rotazione sinistra a 1,00 rad/s | +0,0262 rad/s | +1,0134 rad/s |
| Rotazione destra a −1,00 rad/s | −0,0404 rad/s | −1,0322 rad/s |
| Curva a 0,15 m/s e 0,35 rad/s | 0,0015 m/s e 0,0142 rad/s | 0,1547 m/s e 0,3543 rad/s |

Passano **20/20 prove nominali** e **240/240 prove variate** su Piano e Becco. Nelle prove variate gli errori massimi sono 0,0277 m/s longitudinali, 0,0210 m/s laterali e 0,0929 rad/s. Lo scarto planare massimo è 0,126 m e la minima proiezione verticale dell'asse del tronco è 0,9831. Passano anche 22 test automatici, metrologia HOME, marcia rettilinea e controlli Qt. [Riepilogo numerico](evidence/manovre-studio.json)

## Riproduzione

`python -m simulation.verify_maneuvers` esegue un confronto a coppie con la rete diretta, dalla stessa posa e sulle stesse scene. Ogni prova usa 1,5 s di equilibrio e 5 s di movimento. I 12 semi di validazione variano attrito radente di suole e pavimento, tensione e calo di tensione del BAM e ritardo di controllo. Il report registra velocità planare nel sistema del tronco, rotazione del tronco, distanza dalla traiettoria comandata e inclinazione. Il CSV registra la traiettoria a 50 Hz.

La correzione usa lo stato disponibile nel simulatore e, in alcune manovre, ingressi oltre gli intervalli di campionamento riportati dal task VelStand. La replica fisica richiede odometria, caratterizzazione degli attuatori e prove sulle superfici effettive prima di trasferire quei guadagni. [Configurazione del task Pollen](https://github.com/pollen-robotics/microduck_rl/blob/0daab160d3fb1c2cbaba16a4a19052f36709dd9e/src/mjlab_microduck/tasks/microduck_velocity_env_cfg.py#L643)
