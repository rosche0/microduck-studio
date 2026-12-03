# Collaudo del percorso a ostacoli

Microduck Studio 0.5.0, revisione `881d1d9`, con VelStand Pollen, becco chiuso, alimentazione virtuale di 7,4 V e ritardo di controllo pari a zero. Il pulsante **Percorso a ostacoli** si trova in **Simula**. La corsia misura 2,12 m e contiene tre soglie collidibili alte 6, 8 e 9 mm.

| Prova | Risultato misurato |
|---|---|
| Prime tarature sugli stessi 12 semi con comando mandibola neutro | 10/12 corse complete all’inizio e 12/12 dopo la taratura di soglie, impulsi e recupero |
| Validazione da checkout pulito | 32/32 semi indipendenti con caduta, rialzata e arrivo |
| Tempo di rialzata nei 32 casi | Da 0,82 a 5,82 s dal primo contatto a terra |
| Ripetizione con lo stesso seme | Campioni e risultato identici in due esecuzioni |
| Controllo con spinte disattivate | Tre soglie superate, zero cadute, arrivo in 10,22 s |

Con il seme **5**, i tre impulsi hanno avuto intensità di 1,52, 4,96 e 1,25 N. Il robot è caduto a 6,34 s, ha confermato l’appoggio in piedi dopo 1,22 s e ha percorso altri 1,20 m fino all’arrivo. La corsa simulata è durata 13,72 s e ha registrato contatto dei piedi con tutte e tre le soglie.

Il checkout pulito ha superato 19 procedure, compresa la verifica dei controlli Qt. La demo MP4 di 16,76 s contiene 419 fotogrammi decodificati a 25 fps e 1536 × 864 pixel. È stata registrata dalla versione installata, con la RTX 4050. L’aggiornamento ha conservato i quattro file del confronto di addestramento già salvato. [Misure e checksum](evidence/obstacle-course.json)

Esegui `python -m simulation.verify_course` per ricreare il collaudo di fisica. Il CSV della traiettoria salva il carico dei contatti, l’inclinazione, la posizione e gli impulsi a 50 Hz. Esegui `python -m tests.verify_course_desktop --video` per registrare lo stesso seme dalla finestra di Studio. Le misure riguardano il gemello digitale con i parametri indicati.
