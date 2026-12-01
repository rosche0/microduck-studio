# Verifica Microduck Robotics Studio 0.2.0

## Assistente e quattro versi

Il checkout della milestone audio ha usato una venv Python 3.12.16 nuova. Diciotto test automatici, nove verifiche dell'assistente e il flusso Qt hanno completato l'esecuzione. Il collaudo ha rilevato un errore su 47 parole dei tre campioni FLEURS italiani. Un campione umano Tatoeba di 1,176 s ha dato «Vai avanti!». Il controller ha azzerato il comando dopo 1,8 s simulati. Il percorso misurato dal flusso Qt è stato di 26,3 cm.

I quattro WAV originali hanno SHA-256 distinti e sono stati inviati allo speaker del PC per intero a 48 kHz. Dal microfono Windows il collaudo ha acquisito 0,25 s tramite PortAudio. La detezione ha riconosciuto due gatti nel campione COCO e un autobus con persone nel secondo campione. SFace ha misurato somiglianze 0,761 e 0,146 per le due coppie, con soglia 0,45. La palla di MuJoCo rilevata dagli RGB ha dato un'intersezione su unione della bounding box di 0,993 rispetto alla segmentazione usata come verità del collaudo. [Misure dei modelli e dell'audio](evidence/assistant-v020.json) · [Esiti Qt](evidence/assistant-desktop-v020.json)

## Robotics Studio

Sul checkout pulito della seconda milestone sono passati 18 test automatici e le prove Qt dell'app e dell'assistente. Le prove attraversano 14 voci di navigazione. Applicano 6,7 V, due cicli di ritardo e riducono da 1,0 a 0,8 il coefficiente radente delle suole. Diagnostica rilancia HOME e marcia. Produzione riapre due assiemi FreeCAD da 250,000 mm e cinque solidi STEP. Addestramento esegue PPO su 32 ambienti, riprende `model_2.pt` ed esporta una rete con uscita [1,14] verificata in ONNX Runtime. Elettronica esporta sei fogli SVG e il PCB, con 0 errori ERC/DRC e 252/9 avvisi di libreria. ngspice restituisce 22,05 A a 5 V nel caso statico ideale di stallo. Il runtime virtuale Pollen ha misurato un loop a 50,0 Hz. [Risultati dell'app](evidence/studio-v020.json) · [Manuale](robotics-studio.md)

## Distinta e collaudo riproducibile

In un checkout pulito installa i lock Windows e AI, acquisisci i file con `python -m models.sources`, `python -m models.assistant_assets` e `python -m ai.fixtures`. Con FreeCAD e la distro locali disponibili, usa `python -m tests.verify_release --require-clean --full-platform --audio-device`. I report e i tempi dei moduli si salvano in `runs`, con il riepilogo in `runs/release/verification.json`.

La metrologia, la dinamica e l'interfaccia usano il gemello Windows. Il test di marcia rettilinea tarata verifica Piano e Becco. La verifica del riferimento Pollen continua a misurare HOME, movimento e imbardata con comandi diretti. La corsa di prova PPO e l'inferenza ONNX verificano la pipeline di addestramento. L'accuratezza del candidato appena addestrato richiede un confronto esteso con la policy di riferimento. [Collaudo Alpha](collaudo.md) · [Misure di HOME e marcia](correzioni-home-marcia.md) · [Distinta costi](../manufacturing/distinta-costi.md)

Restano aperti il collaudo sul robot fisico, l'identificazione della revisione commerciale, autonomia e temperature in esercizio, verifica di carico e tolleranze di montaggio. La domotica e l'apprendimento da dimostrazioni restano fuori dal collaudo di questo rilascio.
