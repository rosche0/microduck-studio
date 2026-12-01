# Prestazioni del visualizzatore sul Victus

Misure del 1º dicembre 2026 con Studio visibile, marcia a 0,25 m/s in Piano, render MuJoCo a 960 × 640 con antialiasing a quattro campioni. Ogni sessione misura circa otto secondi. Il contatore registra i fotogrammi prodotti dal visualizzatore Qt e la durata dei passi fisici.

| Configurazione | FPS | Fotogramma mediano | Intervallo fra fotogrammi al 95º percentile | Tempo simulato / reale |
|---|---:|---:|---:|---:|
| Intel UHD, cadenza precedente | 7,1 | 136,21 ms | 171,42 ms | 0,910× |
| RTX 4050, cadenza precedente | 27,7 | 3,93 ms | 38,06 ms | 0,997× |
| RTX 4050, timer dedicato | **50,0** | **3,90 ms** | **20,65 ms** | **0,998×** |

Prima della modifica il limite del visualizzatore veniva controllato dal timer condiviso con la simulazione. La cadenza dedicata produce un fotogramma ogni 20 ms nominali. Il test nuovo ha usato `pythonw.exe` da checkout pulito e ha letto `NVIDIA GeForce RTX 4050 Laptop GPU/PCIe/SSE2` dal contesto OpenGL. Il passo di controllo dura 20 ms simulati e la fisica usa quattro sottopassi. La mediana di calcolo di un passo è stata 1,40 ms nell'ultima prova. [Misure JSON](evidence/prestazioni-studio.json)

Il Victus è configurato in **Impostazioni Windows → Sistema → Schermo → Grafica → Prestazioni elevate** per l'eseguibile Python dell'ambiente Microduck. Una nuova sessione rileva la preferenza. Se cambia il percorso dell'interprete, l'impostazione va associata al nuovo eseguibile. [Impostazioni grafiche Windows](https://support.microsoft.com/en-us/windows/optimizations-for-windowed-games-in-windows-11-3f006843-2c7e-4ed0-9a5e-f7189e5e41cb) · [Selezione GPU NVIDIA](https://www.nvidia.com/content/Control-Panel-Help/vLatest/en-us/mergedProjects/3D%20Settings/Setting_the_Preferred_Graphics_Processor.htm)

Riproduzione sul Victus con `python -m tests.verify_viewport_performance --expect-renderer "RTX 4050" --min-fps 40`. Il collaudo ha passato anche 22 test automatici e i flussi nativi di marcia, meccanica, sensori e arresto.
