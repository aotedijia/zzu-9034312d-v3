# Synthetic Experimental Setup Note (Illustrative Example Only)

1. **Step 1 (Feed Metering)**: Reactant gases (`CO2 / H2`, 1:3 molar ratio) from the **Gas Cylinder Bank** pass through **2× Mass Flow Controllers (MFC, 40 sccm total)** into a **Preheater (180 °C)**.
2. **Step 2 (Reaction)**: Preheated feed enters the **Fixed-Bed Quartz Reactor** heated by a **Tube Furnace (350 °C, 2.0 MPa)**; thermocouple feedback connects to the **PID Controller** regulating furnace power.
3. **Step 3 (Condensation & Separation)**: Reactor effluent flows into a **Cold Trap / Condenser (5 °C)** separating liquid product from unreacted gas.
4. **Step 4 (Recycle & Exhaust)**: Unreacted gas splits into a **Recycle Stream** returning to the Preheater inlet and a **Purge Exhaust** vented to the **Exhaust Scrubber**.
5. **Step 5 (Online Analysis)**: Product stream is sampled by an **Online GC-MS Analyzer** for conversion quantification (data in `sample_sensor_data.csv`).
- *Note*: Catalyst bed packing density was not specified in the draft note (logged as missing parameter).
