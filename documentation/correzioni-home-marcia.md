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

La HOME Studio si ricava con cinematica inversa simmetrica su anche, ginocchia e caviglie. Le orientazioni dei piedi e il bilanciamento longitudinale coincidono con la posa iniziale Pollen. Massa e vertici rimangono identici. Le due scene **Piano** e **Becco** partono in questa posa. In Studio **Ripristina** torna alla posa e mette in pausa. FreeCAD riapre l'assieme posizionato a 250,000 mm. I riferimenti di calibrazione e i dati sorgente del controller restano quelli della policy ufficiale.

Con **Avvia**, VelStand porta il corpo nella propria postura di equilibrio. Partendo dalla posa quotata, dopo tre secondi la sommità è a 268,151 mm dal pavimento. I 250 mm riguardano il reset e l'assieme HOME. L'altezza di esercizio varia durante il movimento. L'identificazione della posa commerciale richiede di misurare un esemplare.

La verifica è riproducibile con `python -m mechanical.verify_home`. L'evidenza è in [home-position.json](evidence/home-position.json). Il CAD si rigenera con `python -m mechanical.export_reference mechanical/reference/home250/bindings.json --home-250`, seguito da `mechanical/freecad_reference.py --assembly-only` con il Python incluso in FreeCAD.
