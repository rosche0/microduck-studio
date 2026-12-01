# Milestone e criteri di passaggio

| Milestone | Obiettivo | Verifica di uscita | Stato |
|---|---|---|---|
| M0 · Fonti | Preservare sorgenti e licenze. Registrare macchina e revisioni | Cloni ufficiali e terzi separati. Hash dei pesi e delle STL. Licenza per famiglia di file | Acquisita |
| M1 · Riferimento | Avviare il corpo e i demoni originali. Misurare modello e policy | 50 Hz in runtime. Firma 61 → 14. Statica, marcia, errore di tracking, caduta, ToF e cinematica con risultati archiviati | Baseline archiviata. HOME 250 mm e marcia a 0,15 e 0,25 m/s collaudate in Studio |
| M2 · Studio | Usare il gemello e lo stack RL dal Victus | Render originale. Comandi, sensori, telemetria, test del becco ricostruito. PPO locale, resume ed export ONNX | Diretta CUDA e confronto checkpoint. Due protocolli misurati sul gemello |
| M3 · Meccanica | Arrivare a un CAD di replica fabbricabile | Discrepanze chiuse con riferimento di revisione. Assi, vincoli e cavi in corsa. Tolleranze, resistenza e manutenzione validate | CAD di riferimento. Dati di produzione da acquisire |
| M4 · Elettronica | Progettare la catena elettrica e verificare schemi e firmware | Alimentazione entro datasheet, termica, tempi del bus, misura della protezione e del distacco coppia. ERC e DRC della scheda di replica | HAT di riferimento e vincoli di progetto |
| M5 · Capacità | Estendere policy e assistente domestico | Benchmark sulle superfici, success rate per comando e perturbazione. Sensori calibrati. Eventi AI limitati a intenti di alto livello | Task PPO originali disponibili. Nuove capacità da caratterizzare |
| M6 · Produzione e Sim-to-Real | Montare, calibrare e accettare un campione fisico | Pacchetto di produzione versionato. Identificazione su banco, risultati confrontati e modello aggiornato | Richiede misure hardware e un campione |

## Criteri del gemello

- Confronto dimensionale in una posa ripetibile, con soglia iniziale del 5% sulle quote esterne. Un accordo sulla massa totale va accompagnato da masse dei gruppi e baricentro.
- Per la marcia si registrano sia il semplice avanzamento a 0,25 m/s richiesti sia il tracking, con errore soglia del 25%. Il contratto ONNX e la capacità di fare inferenza sono verifiche distinte dalla capacità di eseguire il compito.
- Confronto tra più pose, traiettorie e perturbazioni con salvataggio dei dati grezzi, almeno 10 semi prima di qualificare un comportamento. Il report corrente contiene una baseline deterministica e uno sweep di marcia su 12 semi.
- Per ogni nuovo modulo AI, controlli con limiti, scadenza comandi, stato della postura e coppia. L'accesso a bus e motori appartiene al controller.
- Per le parti ricostruite, verifica fisica degli interassi e degli accoppiamenti prima di congelare i disegni. Per il becco vanno rilevati cinematismo, giochi, coppia di presa e risposta del rivestimento.

Vedere i criteri di rilascio in [Manufacturing](../manufacturing/README.md) e i risultati correnti in [Collaudo](collaudo.md).
