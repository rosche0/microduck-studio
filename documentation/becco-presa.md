# Mandibola e presa a terra in Studio

Studio si apre nella scena **Becco ricostruito · 15 attuatori**. In **Controllo** trovi il cursore della mandibola. Selezionando **Presa a terra** ed eseguendo il comportamento, Studio apre il servo durante la discesa, lo richiude vicino al punto più basso e mantiene la chiusura durante il ritorno in equilibrio. Sotto il visualizzatore compare l'angolo effettivo della mandibola.

La rete Pollen `alpha_ground_pick.onnx` controlla il corpo tramite un ciclo di 4 s che termina alla fase 0,7. Le reti pubblicate producono 14 azioni. Studio coordina il quindicesimo motore BAM su un canale separato, come avviene per il comando manuale del becco tramite gamepad. Le mesh derivano dal modello pubblico. La temporizzazione automatica della mandibola è una scelta locale tarata sul profilo di discesa misurato in MuJoCo. [Manifest Pollen](https://github.com/pollen-robotics/microduck/blob/1f24c194a72783e678b92df03f457db601e51544/docs/policy-manifest.md) · [Controlli del simulatore Pollen](https://huggingface.co/spaces/pollen-robotics/microduck-simulator/blob/main/README.md)

| Misura con il becco chiuso all'avvio | Prima | Con il comando automatico |
|---|---:|---:|
| Angolo massimo durante il gesto | −2,76° | **+27,92°** a 1,30 s |
| Distanza minima della punta dal piano | 20,87 mm | **21,08 mm** a 1,38 s |
| Chiusura al ritorno della rete di equilibrio | Mandibola sempre chiusa | **−4,30°** a 2,82 s |

La prova verifica l'apertura reale del giunto, la sincronizzazione e il rientro in equilibrio. Nelle prove esplorative con sfere libere da 12,7 a 25,4 mm, la geometria corrente non ha ancora prodotto un sollevamento trattenuto. Il gesto verificato comprende apertura, discesa, chiusura e rialzata. La presa di un oggetto richiede una verifica separata di raggiungibilità e contatto sulle due superfici del becco. [Dimostrazione del prodotto Pollen](https://pollen-robotics.com/microduck/)

`python -m simulation.verify_pick` salva gli angoli, la coppia del servo, l'altezza della punta e lo stato del corpo a 50 Hz. `python -m tests.verify_desktop` esegue il comportamento con il pulsante nativo di Studio.
