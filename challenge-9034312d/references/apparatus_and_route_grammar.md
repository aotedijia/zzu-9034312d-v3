# Experimental Apparatus, Multi-Stream Flow & Technical Roadmap Visual Grammar

An experimental apparatus schematic or technical roadmap is an engineering specification: every unit, port, step number, operating parameter, and stream direction must match the primary source verbatim.

## 1. Multi-Stream Flow Grammar (Never Mix Flow Channels!)

| Flow Type (`flow_type` / `relation_type`) | Channel | Color & Stroke | Endpoint Glyph | Meaning |
|---|---|---|---|---|
| `material`, `feed`, `sample`, `liquid`, `gas` | Material | Solid `#0072B2` / `#0284C7` (2.2 px) | Filled arrow | Physical reactant, sample, carrier gas, or reagent feed |
| `product` | Material | Solid `#009E73` (2.3 px) | Filled arrow | Target product or purified stream |
| `energy`, `heat`, `optical` | Energy | Solid `#E69F00` / `#D97706` / `#D55E00` | Filled arrow | Electrical power, thermal transfer, laser/light beam |
| `signal`, `control`, `data` | Information | Dashed `#7E22CE` (`5,3`) | Open/filled arrow | Sensor telemetry, feedback PID control, DAQ data stream |
| `recycle`, `reflux`, `loop` | Recycle | Dashed `#009E73` (`6,3`) | Filled arrow (curved return) | Recycle stream, condenser reflux, iterative refinement loop |
| `waste`, `exhaust` | Waste | Dashed `#D55E00` (`4,3`) | Filled arrow | Exhaust vent, purge gas, waste outlet |
| `sequence`, `precedes`, `depends_on` | Workflow | Solid/dashed `#334155` | Filled arrow | Ordered protocol step or roadmap stage dependency |
| `inhibits`, `interlock` | Interlock | Solid/dashed `#D55E00` | Flat T-bar | Safety shutoff, valve interlock, or biological inhibition |
| `unconfirmed` | Uncertain | Dotted `#64748B` (`3,4`) | Open arrow + `[?]` | Connection or direction unspecified in source material |

**Hard Rules**:
1. **Zero dangling arrows**: Every flow must connect two declared nodes/units (or an explicit `source` / `output` / `waste_sink` terminal node).
2. **Never invent operating parameters**: Only label temperature (`°C`/`K`), pressure (`MPa`/`bar`), flow rate (`mL/min`/`sccm`), voltage, or duration if explicitly stated in the source material. If a required parameter is missing, record it in `uncertainties`.
3. **Preserve exact component counts**: Use `qty: N` (renders `×N` badge) when a source specifies multiple identical units (e.g., `2× Mass Flow Controllers`).

## 2. Apparatus Component & Roadmap Glyphs

- **Apparatus P&ID units**: `reactor` (jacketed vessel), `tank`/`cylinder` (vertical cylinder), `pump` (impeller circle badge), `valve` (bowtie symbol), `heater`/`condenser` (thermal coil glyph), `filter`/`separator`/`column` (packed column), `sensor`/`detector`/`analyzer` (instrument hexagon/tag), `controller`/`daq` (technical box), `source`/`output`/`waste_sink` (stadium pill).
- **Workflow & Roadmap units**: `step` (rounded box with circular step-number badge `1`, `2a`, `2b`, `3`), `decision` (diamond checkpoint with branch conditions & termination criteria), `milestone` (amber milestone card with diamond emblem), `method`, `deliverable`.
- **Port anchoring**: Optional `source_port` and `target_port` (`left`, `right`, `top`, `bottom`, `inlet`, `outlet`, `waste`) snap pipes/connectors cleanly to the correct physical side of an apparatus unit.

## 3. Step Numbering & Phased Roadmap Rules

- **Strict sequential numbering**: Every numbered step (`step_number`) must match the protocol order in the source document (`1` → `2a` / `2b` parallel branches → `3` → termination). `validate_apparatus.py` reports duplicate step numbers and backward sequence advisories automatically (non-blocking by default; enforced with `--strict`).
- **Progressive stages (not flat lists)**: Organize technical roadmaps into sequential `stages` (`Phase 1` → `Phase 2` → `Phase 3`) flowing left-to-right or top-to-bottom, with explicit inter-stage deliverable dependencies and milestones.

## 4. Biological Spatial Compartment Mode (For Primary Biological Sources e.g. `figure03`)

- **Trigger**: Set `"layout": {"mode": "compartment"}` and declare ordered spatial compartments (`role`: `extracellular`, `membrane`, `cytoplasm`, `nucleus`, `mitochondria`).
- **Layout behavior**: Compartments stack vertically (`TB`); the `membrane` band renders with a dashed lipid-bilayer border (`stroke-dasharray="6,3"`), and parallel entities within the same compartment (e.g., multiple transmembrane receptors) automatically arrange side-by-side horizontally.
- **Biological entities & relations**: Use `receptor` (transmembrane bars), `protein`, `kinase`, `ligand`, `molecule`, `gene` (promoter arrow), `cell`, `tissue`, `complex`, `phenotype`, `metric`, `finding` paired with `binds`, `activates`, `phosphorylates`, `translocates`, `transcribes`, `converts`, `inhibits` (T-bar), `indirect` (dashed open arrow), `feedback_positive`, and `feedback_negative` (curved return T-bar). Never inject fabricated engineering equipment into biological cases.
