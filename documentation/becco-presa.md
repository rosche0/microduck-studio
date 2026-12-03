# Mandibola e presa a terra in Studio

Studio si apre nella scena **Becco ricostruito · 15 attuatori**. In **Controllo** trovi il cursore della mandibola. Selezionando **Presa a terra** ed eseguendo il comportamento, Studio apre il servo durante la discesa, lo richiude vicino al punto più basso e mantiene la chiusura durante il ritorno in equilibrio. Sotto il visualizzatore compare l'angolo effettivo della mandibola.

La rete Pollen `alpha_ground_pick.onnx` controlla il corpo tramite un ciclo di 4 s che termina alla fase 0,7. Le reti pubblicate producono 14 azioni. Studio coordina il quindicesimo motore BAM su un canale separato, come avviene per il comando manuale del becco tramite gamepad. Le mesh derivano dal modello pubblico. La temporizzazione automatica della mandibola è una scelta locale tarata sul profilo di discesa misurato in MuJoCo. [Manifest Pollen](https://github.com/pollen-robotics/microduck/blob/1f24c194a72783e678b92df03f457db601e51544/docs/policy-manifest.md) · [Controlli del simulatore Pollen](https://huggingface.co/spaces/pollen-robotics/microduck-simulator/blob/main/README.md)

| Misura con il becco chiuso all'avvio | Prima | Con il comando automatico |
|---|---:|---:|
| Angolo massimo durante il gesto | −2,76° | **+27,92°** a 1,30 s |
| Distanza minima della punta dal piano | 20,87 mm | **21,08 mm** a 1,38 s |
| Chiusura al ritorno della rete di equilibrio | Mandibola sempre chiusa | **−4,30°** a 2,82 s |

La prova verifica l'apertura reale del giunto, la sincronizzazione e il rientro in equilibrio. Le prove esplorative con sfere libere da 12,7 a 25,4 mm avevano dato zero sollevamenti trattenuti. Il banco di presa aggiunge una condizione ripetibile per misurare la tenuta. [Dimostrazione del prodotto Pollen](https://pollen-robotics.com/microduck/)

`python -m simulation.verify_pick` salva gli angoli, la coppia del servo, l'altezza della punta e lo stato del corpo a 50 Hz. `python -m tests.verify_desktop` esegue il comportamento con il pulsante nativo di Studio.

## Presa e sollevamento in Studio 0.6.0

In **Simula → Presa e sollevamento** il robot avvicina la testa al banco, chiude il becco e alza la bacchetta. La prova impiega la policy VelStand, i normali comandi di collo e testa e il servo BAM della mandibola. Le superfici di presa usano i collider convessi ricavati dalle mesh originali `soft_mouth_top` e `jaw_soft`.

La bacchetta ha massa 8 g, diametro 8 mm e lunghezza totale 126 mm. Parte libera su due appoggi alti 161 mm. La scena calcola i suoi contatti con gli appoggi, il pavimento e le due superfici del becco. I coefficienti simulati di attrito radente sono 1,3 sulle superfici morbide e 1,0 sugli appoggi. Sono assunzioni della prova. La gravità vale 9,81 m/s². Il modello registra zero vincoli di uguaglianza e zero forze esterne applicate.

| Misura | Becco aperto, stesso movimento | Presa attiva |
|---|---:|---:|
| Picco di altezza del punto più basso rispetto al banco | 0 mm di sollevamento | 35,27 mm |
| Altezza a fine prova | Bacchetta al suolo | 34,92 mm |
| Tenuta finale con carico su entrambe le superfici | 0,00 s | 1,98 s |
| Minimo carico normale su ciascuna superficie durante la tenuta | — | 0,150 N |

Il passaggio richiede almeno 10 mm di luce per 1,50 s consecutivi, due forze normali opposte, nessun altro appoggio e tronco in equilibrio. Due esecuzioni da HOME riproducono gli stessi risultati. Dopo il comando di riapertura la bacchetta torna sotto il livello del banco in 0,16 s. La verifica riguarda la bacchetta e i parametri nominali di questo banco. [Dati della prova](evidence/presa-sollevamento.json)

`python -m simulation.verify_lift` ripete controllo, presa e rilascio, con traiettorie a 50 Hz. `python -m tests.verify_lift_desktop --video` aziona il pulsante nativo, verifica pausa e ripresa e registra la stessa prova a 25 fps.
