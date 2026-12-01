# Elettronica di riferimento

Il progetto KiCad D1 del **RPI Robot HAT** è disponibile nelle fonti locali. Pollen pubblica schema gerarchico, PCB, distinta componenti e report di produzione della scheda. L'identificazione della revisione commerciale, della scheda in testa e di quella sul bus IMU richiede evidenza aggiuntiva. [Progetto KiCad pubblico e licenza Apache-2.0](https://github.com/pollen-robotics/elec_RPI_Robot_HAT/tree/6de86283297e4c49a9da8312cd3395ab83c437e3)

| Sottosistema | Fonte e dato |
|---|---|
| Centrale | RK3566, 1 GB RAM e 32 GB di memoria dichiarati. Le configurazioni runtime descrivono schede Zero3 e Beta. |
| Attuatori | 15 XL330 nel protocollo di controllo. ROBOTIS specifica 3,7–6 V per XL330-M288-T, 5 V raccomandati, 1,47 A di stallo a 5 V. Il suffisso e il rail fisico vanno confermati sul campione. |
| Bus | Dynamixel Protocol 2.0 TTL half-duplex. Il runtime usa l'ordine degli ID pubblicato e legge l'IMU di controllo insieme ai servo. |
| IMU | LSM6DSV16X per il bridge `imu_to_dxl` v2. La sorgente del secondo IMU distingue BMI088 e LSM6DSV16X tra le revisioni. |
| ToF | Matrice 8×8. Il driver gestisce VL53L5CX e VL53L8CX. Il modello digitale simula VL53L5CX con raggi e rumore dipendente dalla distanza. |
| Camera e audio | Frontale, indicatore di attività, microfoni e altoparlante dichiarati. Risposta ottica, microfoni esatti e assorbimenti da caratterizzare. |
| Radio | Wi-Fi, Bluetooth e due antenne NFC dichiarati. La variante effettiva dei moduli e i cablaggi restano da identificare. |
| Batteria | NP-F550 removibile, 2600 mAh. Pollen indica circa un'ora secondo l'uso. BMS, protezioni, regolatori e caricatore del robot commerciale vanno identificati sulla relativa revisione. |

[Press kit Pollen](https://pollen-robotics.com/microduck/press-kit/) · [Dynamixel XL330](https://emanual.robotis.com/docs/en/dxl/x/xl330-m288/) · [LSM6DSV16X](https://www.st.com/en/mems-and-sensors/lsm6dsv16x.html) · [VL53L5CX](https://www.st.com/resource/en/datasheet/vl53l5cx.pdf)

## Vincoli di alimentazione

A 5 V, 15 XL330-M288-T danno un riferimento teorico di **22,05 A e 110,25 W** con stallo simultaneo. A riposo il valore di targa è 17 mA per servo, quindi **0,255 A e 1,275 W** sul solo rail attuatori. La batteria da 2,6 Ah a 7,4 V nominali darebbe **19,24 Wh** prima di perdite e soglia di arresto. Usare il calcolo di autonomia solo con potenza media e capacità utile tracciabili.

Nella netlist HAT D1 esportata, `+BATT` raggiunge il pin 2 di J3, J11, J13 e J14 oltre all'ingresso del regolatore U9. Il riferimento `+5V` raggiunge i pin 2 e 4 di J4. La scheda è stata concepita per alimentazione dal connettore motori. Per la replica il rail attuatori richiede identificazione esplicita, perché il range di ingresso della HAT e quello degli XL330 sono differenti.

Il BAM in simulazione usa 6,5–8,2 V come parametro del fit del controllore e un massimo teorico vicino a 0,96 N·m per servo a 7,4 V. Per progettare il rail XL330 si applica il limite del datasheet di 6 V e si misura la topologia. La dissipazione richiede la resistenza termica e i profili di carico reali.

## Prove riproducibili

`electronics/verify-hat.sh` apre i sorgenti Pollen con KiCad CLI, esporta la netlist e salva ERC e DRC. Il circuito `actuator-stall.cir` è il carico equivalente a rotore bloccato derivato dal datasheet, con alimentatore ideale. La prova in ngspice controlla le grandezze del limite statico. Per il circuito di replica serviranno limiti veri della batteria, caduta sui cavi, impedenza del convertitore, transitori e protezione dai sovraccarichi.

La [distinta di riferimento](bom-reference.csv) distingue le caratteristiche di prodotto dai moduli supportati dal software. La distinta D1 originale resta nella cartella `.sources/elec_RPI_Robot_HAT/production`.
