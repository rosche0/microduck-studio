# Fonti e licenze

Consultazione e collaudo del 30 novembre e 1 dicembre 2026. Le revisioni e gli hash SHA-256 dei file effettivamente caricati sono nel [manifest delle fonti](../models/sources.lock.json).

| Origine | Revisione | Stato dell'evidenza | Impiego |
|---|---|---|---|
| Pollen Robotics Microduck | `1f24c194` | Software ufficiale Apache-2.0 | Demoni Rust, bus, limiti del becco e fixture cinematica |
| Microduck RL | `0daab160` | Codice Apache-2.0. STL di Pollen Robotics CC BY-NC-SA 4.0 | Modelli, colori MJCF, inerzie, scena e sensori del simulatore, task mjlab |
| Bundle Hugging Face | v10 · `236d1835` | Policy ufficiali Apache-2.0 secondo la scheda Hub | Dieci reti verificate con hash pubblicati, manifest schema 2 |
| Sandbox Hugging Face | `efedf47f` | App ufficiale Apache-2.0 dichiarata. Le mesh derivate conservano la provenienza delle STL | Build e suite upstream. GLB ottenuto dalle mesh mjlab, con saldatura di vertici |
| Rhoban BAM | `62bd8ce1` | Libreria Apache-2.0, commit fissato da uv.lock di Pollen | Modello XL330 M6, dinamica e caduta di tensione |
| RPI Robot HAT | `6de86283` | Schemi, PCB, distinta pubblici Pollen, licenza Apache-2.0 | Scheda D1 come riferimento elettronico documentato |
| virtualrobotix | `61e8703d` | Replica di terzi e parti derivate con licenze per percorso in NOTICE | Varianti di costruzione, motori Feetech e documentazione. Riferimento tecnico |
| SaberOnGo | `48ae82d7` | Analisi indipendente con licenze e provenienza per materiale | Confronto delle revisioni hardware, lacune, montaggio |
| KeplerC | `80fe5317` | Ricostruzione indipendente Apache-2.0 | Linea del perno becco e riferimento pubblico di 15 g per la mandibola |
| Press kit | Scheda prodotto e archivio fotografico Pollen | Dati ufficiali dichiarati, specifiche ottiche e radio preliminari | Dimensioni prodotto, sensori, batteria e palette |

## Documenti originali

- Firmware, ordine dei 15 motori, modello di controllo del becco e interfaccia Simulator ↔ robotd. [Microduck a revisione fissata](https://github.com/pollen-robotics/microduck/tree/1f24c194a72783e678b92df03f457db601e51544)
- Le STL di `robot/microduck/assets` sono di Pollen Robotics e sono distribuite secondo CC BY-NC-SA 4.0. La visualizzazione usa i file ufficiali. Il CAD di riferimento incorpora copie scalate in millimetri e posizionate secondo il modello, con la stessa licenza. [Licenza modelli e attribuzione](https://github.com/pollen-robotics/microduck_rl/blob/0daab160d3fb1c2cbaba16a4a19052f36709dd9e/LICENSE-MODELS.md) · [Testo della licenza](https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode)
- I pesi ONNX v10 sono quelli pubblicati per il runtime Alpha. La forma 61 → 14 e l'ordinamento dei giunti fanno parte del contratto. [Pesi e manifest](https://huggingface.co/pollen-robotics/microduck-policies/tree/v10)
- Fotografie dei quattro colori e quote di prodotto. La scheda Pollen indica che i disegni di produzione meccanici ed elettronici sono proprietari. [Press kit](https://pollen-robotics.com/microduck/press-kit/)
- La scheda HAT pubblica è un artefatto di progetto con propria revisione e licenza. L'associazione scheda ↔ robot commerciale rimane da verificare. [RPI Robot HAT D1](https://github.com/pollen-robotics/elec_RPI_Robot_HAT/tree/6de86283297e4c49a9da8312cd3395ab83c437e3)
- Costruzione indipendente e adattamento di motori. [Replica VirtualRobotiX](https://github.com/virtualrobotix/microduck-replica/tree/61e8703d04a5cc467099f71c5fcebd7daafb0416) · [OpenMicroDuck](https://github.com/SaberOnGo/open-microduck/tree/48ae82d7d6688880717848aeaea90319d0cad301)
- La geometria del simulatore pubblico identifica, fra gli altri, `pcb__raspberry_pi_zero_2_w` e `np_f970`. La scheda commerciale indica RK3566 e NP-F550. La geometria del pacco, il percorso dei cavi e il montaggio PCB vanno riconciliati con la revisione del robot prima di riutilizzare i riferimenti.

## Regole di provenienza

Una specifica del costruttore vale per l'oggetto e la revisione indicati. Un numero derivato da MJCF, FreeCAD o da una policy rimane una misura del modello. Una ricostruzione conserva il riferimento, le variabili stimate e il test che la sostiene. Il collaudo firmerà una corrispondenza fisica dopo calibrazione su un campione reale.
