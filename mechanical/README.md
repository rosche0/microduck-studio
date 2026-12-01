# Geometria e CAD

`mechanical/reference/Microduck-Alpha-riferimento.FCStd` è il modello FreeCAD di studio. Contiene le 70 istanze di mesh del gemello pubblico, con la gerarchia di parti e gli assi ricavati dal MJCF. Nel gruppo del giunto, la proprietà `Angle` muove la catena entro i limiti dichiarati. Le parti conservano i riferimenti alle STL. Cambiare gli angoli in FreeCAD permette di ispezionare la posa e le clearance visive.

Apri **Apri-CAD.cmd** dalla cartella del progetto. Sul Victus il launcher trova FreeCAD 1.1.4 portatile e carica `reference/home250/Microduck-Alpha-riferimento-HOME250.FCStd` se presente. Passa `pollen` per il riferimento Alpha nella posa Pollen e `becco` per l'assieme a mandibola mobile, disponibile anche in `reference/home250-becco`. [Misure e rigenerazione della posa a 250 mm](../documentation/correzioni-home-marcia.md)

Il generatore verifica il trasferimento delle coordinate in millimetri, riapre il file FreeCAD e misura un comando di 5° sul collo. I file STEP/stl nella stessa cartella sono esportazioni di riferimento di mesh chiuse che hanno superato la verifica di volume e solidità al reimport. Le superfici conservano la tassellazione delle mesh sorgenti. I parametri di posizionamento sono nativi FreeCAD. Gli spessori, gli accoppiamenti e le tolleranze di produzione richiedono riscontri sul robot.

Per ripetere l'esportazione usa `python -m mechanical.export_reference mechanical/reference/bindings.json`. Esegui `mechanical/freecad_reference.py mechanical/reference/bindings.json mechanical/reference` con il Python incluso in FreeCAD.

## Ricostruzione della mandibola

L'Alpha pubblico raggruppa testa e mandibola in un corpo rigido. La variante Studio **Becco ricostruito** sposta le STL Pollen `jaw` e `jaw_soft` sotto un giunto fisico distinto. Il perno si ricava dalla posizione del servo nel modello e coincide con la linea documentata nella ricostruzione indipendente. Il range di comando −5° / +30° viene dal runtime. La massa della coppia di parti è stimata in 15 g sulla base della ricostruzione pubblica. Il codice integra volumi, baricentro e inerzia delle STL chiuse con densità effettiva uniforme e sottrae esattamente il contributo dal gruppo testa. A 0° massa, baricentro e geometria coincidono con il riferimento.

La policy conserva i propri 14 giunti. BAM pilota anche il quindicesimo attuatore tramite un comando separato di apertura. Il meccanismo è rappresentato da un perno equivalente. La qualificazione di presa resta legata alla misura della biella, dei rivestimenti e delle superfici di contatto. [Ricostruzione KeplerC](https://github.com/KeplerC/microduck-with-rss/blob/80fe531747d0d6605491a1c1af3ddd06eb6fcb/assets.py) · [Range nel runtime Pollen](https://github.com/pollen-robotics/microduck/blob/1f24c194a72783e678b92df03f457db601e51544/duck-control/src/model.rs)

## Attribuzione

Geometria originale © **Pollen Robotics**, da [Microduck RL](https://github.com/pollen-robotics/microduck_rl/tree/0daab160d3fb1c2cbaba16a4a19052f36709dd9e), licenza [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Le conversioni CAD e STL sono adattamenti distribuiti con la stessa licenza. Modifiche apportate alle copie di riferimento: conversione da metri a millimetri, posizionamento cinematico, conversione di mesh chiuse in solidi tassellati.
