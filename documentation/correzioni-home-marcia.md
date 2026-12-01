# Verifica della HOME e della marcia

## Quota HOME

La scheda Pollen indica **250 mm** di altezza del prodotto. Le prove misurano il gemello pubblico Alpha, nell'asset fissato dalla v0.1.1. La scheda non specifica gli angoli dei giunti usati per quotare l'esemplare commerciale. [Specifiche Pollen Robotics](https://pollen-robotics.com/microduck/press-kit/)

| Misura sul modello | HOME Pollen | HOME Studio |
|---|---:|---:|
| Estensione verticale fra suola e scocca | 271,616 mm | **250,000 mm** |
| Altezza della sommità dal piano | 279,433 mm | **250,000 mm** |
| Quota della suola più bassa | +7,818 mm | 0,000 mm |
| Larghezza esterna | 142,057 mm | 142,057 mm |
| Baricentro longitudinale rispetto al centro dei siti dei piedi | +0,545 mm | +0,545 mm |
| Contatti interni in posa iniziale | 0 | 0 |

Il keyframe `STAND` di Pollen produce un ingombro di 271,616 mm, con il punto più basso della suola a 2,818 mm da terra. Dopo tre secondi di equilibrio con la HOME Pollen, l'ingombro è 268,874 mm e la sommità è a 268,265 mm dal pavimento. La sola quota di piazzamento spiega 7,818 mm dell'altezza iniziale da piano. La flessione delle gambe determina la restante differenza fra gli ingombri delle due pose.

La HOME Studio si ricava con cinematica inversa simmetrica su anche, ginocchia e caviglie. Le orientazioni dei piedi e il bilanciamento longitudinale coincidono con la posa iniziale Pollen. Massa e vertici rimangono identici. Le due scene **Piano** e **Becco** partono in questa posa. In Studio **Ripristina** torna alla posa e mette in pausa. FreeCAD riapre gli assiemi Alpha e Becco neutro con un ingombro di 250,000 mm ciascuno. I riferimenti di calibrazione e i dati sorgente del controller restano quelli della policy ufficiale.

Con **Avvia**, VelStand porta il corpo nella propria postura di equilibrio. Partendo dalla posa quotata, dopo tre secondi la sommità è a 268,151 mm dal pavimento. I 250 mm riguardano il reset e l'assieme HOME. L'altezza di esercizio varia durante il movimento. L'identificazione della posa commerciale richiede di misurare un esemplare.

La verifica è riproducibile con `python -m mechanical.verify_home`. Il CAD si rigenera con `python -m mechanical.export_reference mechanical/reference/home250/bindings.json --home-250`, seguito da `mechanical/freecad_reference.py --assembly-only` con il Python incluso in FreeCAD. Per la mandibola articolata aggiungi `--jaw` all'esportazione e usa una cartella distinta per i due passaggi. [Misure MuJoCo](evidence/home-position.json) · [FreeCAD Alpha](evidence/home-position-freecad.json) · [FreeCAD Becco](evidence/home-position-freecad-becco.json)

## Marcia in rettilineo

Misura dello spostamento del tronco proiettato lungo la direzione iniziale in 5 s di simulazione, dopo 1,5 s di equilibrio su Piano. La posa HOME e il feedback sono stati verificati separatamente. Un appoggio è un contatto piede-pavimento con almeno 0,04 N di forza normale, preceduto da almeno 60 ms senza quel carico.

| Comando | v0.1.1, VelStand diretto | Sola correzione HOME | v0.1.2, Studio | Appoggi sinistro/destro, prima → dopo |
|---|---:|---:|---:|---:|
| 0,15 m/s | 0,0011 m/s | 0,0012 m/s | **0,1464 m/s** (0,732 m) | 0/0 → 14/15 |
| 0,25 m/s | 0,0928 m/s | 0,0939 m/s | **0,2517 m/s** (1,258 m) | 15/15 → 14/14 |

Partendo direttamente dal reset, Piano raggiunge 0,1463 e 0,2509 m/s. La scena Becco, con bocca neutra e dopo 1,5 s di equilibrio, raggiunge 0,1452 e 0,2504 m/s. Le 12 configurazioni di validazione, distinte da quelle usate per tarare il feedback, danno 0,1404–0,1602 m/s per il primo comando e 0,2473–0,2571 m/s per il secondo. Le 24 prove variano tensione BAM, calo di tensione virtuale, attrito di suole e pavimento e ritardo di 0–2 cicli. Tutte rientrano nella tolleranza di ±0,020 m/s. Lo scarto laterale massimo misurato è 78,5 mm e l'inclinazione massima del tronco rispetto alla verticale è 8,0°.

Studio usa il feedback per i comandi in avanti da 0,10 a 0,30 m/s senza rotazione o traslazione laterale richieste, con verifica quantitativa a 0,15 e 0,25 m/s. Un PI corregge l'errore di velocità e il controllo della direzione compensa lo scarto dalla traiettoria. VelStand v10 calcola i bersagli articolari con gli stessi pesi ONNX. Il massimo ingresso longitudinale è 0,60 m/s, oltre il dominio di ±0,40 m/s del campionamento di addestramento. L'uscita è verificata nel gemello MuJoCo con lo stato del tronco fornito dal simulatore. Per trasferirla su un esemplare servono una stima della velocità longitudinale e della deriva, e misure con i sensori e gli attuatori fisici. [Campionamento della velocità upstream](https://github.com/pollen-robotics/microduck_rl/blob/0daab160d3fb1c2cbaba16a4a19052f36709dd9e/src/mjlab_microduck/tasks/microduck_velocity_env_cfg.py#L648)

Il test si ripete con `python -m simulation.verify_gait`. Le traiettorie aggregate, i picchi di coppia, gli appoggi temporizzati e i parametri delle prove sono in [gait-tracking.json](evidence/gait-tracking.json).
