# Prestazioni del visualizzatore sul Victus

Misure del 1º dicembre 2026 con Studio visibile, marcia a 0,25 m/s in Piano, render MuJoCo a 960 × 640 con antialiasing a quattro campioni. Ogni sessione misura circa otto secondi. Il contatore registra i fotogrammi prodotti dal visualizzatore Qt e la durata dei passi fisici.

| Configurazione | FPS | Fotogramma mediano | Intervallo fra fotogrammi al 95º percentile | Tempo simulato / reale |
|---|---:|---:|---:|---:|
| Intel UHD, cadenza precedente | 7,1 | 136,21 ms | 171,42 ms | 0,910× |
| RTX 4050, cadenza precedente | 27,7 | 3,93 ms | 38,06 ms | 0,997× |
| RTX 4050, timer dedicato | **50,0** | **3,90 ms** | **20,65 ms** | **0,998×** |

Prima della modifica il limite del visualizzatore veniva controllato dal timer condiviso con la simulazione. La cadenza dedicata produce un fotogramma ogni 20 ms nominali. Il test nuovo ha usato `pythonw.exe` da checkout pulito e ha letto `NVIDIA GeForce RTX 4050 Laptop GPU/PCIe/SSE2` dal contesto OpenGL. Il passo di controllo dura 20 ms simulati e la fisica usa quattro sottopassi. La mediana di calcolo di un passo è stata 1,40 ms nell'ultima prova. [Misure JSON](evidence/prestazioni-studio.json)

Il Victus è configurato in **Impostazioni Windows → Sistema → Schermo → Grafica → Prestazioni elevate** per l'eseguibile Python dell'ambiente Microduck. Una nuova sessione rileva la preferenza. [Impostazioni grafiche Windows](https://support.microsoft.com/en-us/windows/optimizations-for-windowed-games-in-windows-11-3f006843-2c7e-4ed0-9a5e-f7189e5e41cb) · [Selezione GPU NVIDIA](https://www.nvidia.com/content/Control-Panel-Help/vLatest/en-us/mergedProjects/3D%20Settings/Setting_the_Preferred_Graphics_Processor.htm)

Riproduzione sul Victus con `python -m tests.verify_viewport_performance --expect-renderer "RTX 4050" --min-fps 40`. Il collaudo ha passato anche 22 test automatici e i flussi nativi di marcia, meccanica, sensori e arresto.

## Fluidità della posa su Becco

La reinstallazione dell'ambiente locale ha spostato il Python di Studio da `work/python` a `.runtime/python`. Il nuovo host era senza preferenza GPU e scendeva a 7,9 fps sul renderer Intel. Con il profilo RTX richiesto dall'utente, il launcher cerca ogni volta gli eseguibili dell'ambiente corrente e assegna le prestazioni elevate al Python incluso nella cartella del progetto. Il log `runs/startup/studio.log` riporta il renderer effettivo.

| Renderer RTX e monitor a 144 Hz | Prima dell'interpolazione | Dopo |
|---|---:|---:|
| Fotogrammi al secondo, scena Becco | 49,9 | **71,5** |
| Pose ripetute in circa 8 s | 10 | **1** |
| Salti della posa oltre 30 ms simulati | 9 | **0** |
| Intervallo fra fotogrammi al 95º percentile | 20,74 ms | **15,89 ms** |

Il visualizzatore interpola due pose fisiche consecutive in una copia dei dati MuJoCo. La rete continua a calcolare azioni a 50 Hz e la fisica a 200 Hz. Sul monitor da 144 Hz Studio punta a una cadenza vicina a 72 fps. Il collaudo usa gli stessi pixel e antialiasing della prova precedente. I risultati riguardano il gemello Becco mentre cammina ed escludono una sessione PPO concorrente. [Misure delle pose e del renderer](evidence/fluidita-studio.json)

Sul Victus la prova si ripete con `python -m tests.verify_viewport_performance --expect-renderer "RTX 4050" --min-fps 64 --max-pose-jumps 2`.
