# OpenBIS Data Model Documentation

**Status:** This is the normative target schema for the AiiDAlab-openBIS app. A deployed instance may still contain obsolete types or may not yet contain newly approved fields; those differences are migration work and do not redefine this model.

This document provides a comprehensive overview of the openBIS Data Model schema configured for tracking experimental, operational, and computational workflows in advanced materials science, surface physics, and nanotechnology infrastructure. openBIS is an open-source Research Data Management (RDM) platform designed to support data provenance, reproducibility, and compliance with FAIR (Findable, Accessible, Interoperable, and Reusable) data principles.

The schema documented herein is structured into four primary architectural pillars to ensure seamless data tracking from initial sample fabrication to final computational analysis:

1. [Object Types](#1-object-types): Defines the core entities within the laboratory and simulation ecosystem. These encompass physical materials (e.g., `2D_LAYER_MATERIAL`, `CRYSTAL`, `SUBSTANCE`), instrument setups and hardware components (e.g., `INSTRUMENT.STM`, `TURBO_PUMP`, `SPUTTER_GUN`), discrete experimental procedures and operational logbook entries (e.g., `ANNEALING`, `DEGASING_LOGENTRY`, `SPUTTERING`), and computational nodes or structures (e.g., `ATOMISTIC_MODEL`, `AIIDA_NODE`, `SPM_SIMULATION`).

2. [Data Set Types](#2-data-set-types): Describes raw and processed data outputs, including `IMAGING_DATA` for Measurement Session microscopy and general observable quantities (`OBSERVABLE`).

3. [Vocabulary Types](#3-vocabulary-types): Establishes standardized, controlled vocabularies to enforce metadata integrity across fields. These regulate attributes such as component classification, object statuses, and special storage environments.

4. [Collection Types](#4-collection-types): Defines the collection containers (such as `EXPERIMENT`) used to group experimental runs, sample preparations, and measurement sessions within openBIS projects.

By mapping the detailed relationships between physical materials, hardware state variables, experimental parameters, and downstream computational datasets, this data model provides a robust framework that preserves complete scientific lineage across the entire research lifecycle.


### Reading and maintaining this convention

Categories group related concepts; the **object type code** identifies the type.
A generated code prefix is a naming aid, not a unique type identifier. Object
instances are identified by their permID/identifier. `MOLECULE` denotes a molecular
concept (including its ChemDraw sketch), `SUBSTANCE` a physical substance, and
`ATOMISTIC_MODEL` a particular coordinate representation.

Store precursor and product concepts as `MOLECULE` in `PRECURSOR_COLLECTION` and
`PRODUCT_COLLECTION` respectively. Product concepts can have `MOLECULE` parents
representing precursors. Preserve physical vial and batch records as `SUBSTANCE`
with their molecule links. `REACTION_PRODUCT` is outside the target schema.

The simulation property assignments and vocabulary terms below agree with
[`src/simulation_schema.py`](../src/simulation_schema.py); the generated
[`schema/simulation_objects_schema.yaml`](../schema/simulation_objects_schema.yaml)
is its machine-readable view. `OBJECT (type)` is the documentation spelling of
the openBIS API's `SAMPLE` property with that target type. Laboratory metadata
examples are human-readable mappings, not executable JSON. The historical
`schema/openbis_objects.py` catalog is not the simulation provisioner.

Updating this specification does not update a server. Review the provisioner's
dry run against the chosen instance before an explicitly authorized migration;
do not silently rename or reclassify published records. Keep object codes, property
tables, vocabulary tables and the quick reference consistent when extending it.

## 1. Object Types

### Quick Reference: Object Types by Category

To make navigating the object types easier, the tables below group them by functional role alongside their openBIS **Code**, **Generated Code Prefix**, and **Metadata**. The full alphabetical index is preserved inside the collapsible block immediately below.

#### 1.1 Experimental Workflow & Provenance

| Object Type | Code | Prefix | Metadata |
| :--- | :--- | :--- | :--- |
| [Sample](#sample) | `SAMPLE` | `SAMP` | *(None)* |
| [Preparation](#preparation) | `PREPARATION` | `PREP` | *(None)* |
| [Process](#process) | `PROCESS` | `PROC` | *(None)* |
| [Process Step](#process-step) | `PROCESS_STEP` | `PRST` | *(None)* |
| [Measurement Session](#measurement-session) | `MEASUREMENT_SESSION` | `MSSE` | *(None)* |
| [Analysis](#analysis) | `ANALYSIS` | `ANLY` | *(None)* |
| [Result](#result) | `RESULT` | `RESL` | *(None)* |

#### 1.2 Materials, Substrates & Chemical Concepts

| Object Type | Code | Prefix | Metadata |
| :--- | :--- | :--- | :--- |
| [2D Layer Material](#2d-layer-material) | `2D_LAYER_MATERIAL` | `TDLM` | `{'type': 'slab'}` |
| [Crystal](#crystal) | `CRYSTAL` | `CRRE` | `{'type': 'slab'}` |
| [Crystal Concept](#crystal-concept) | `CRYSTAL_CONCEPT` | `CRCO` | `{'type': 'slab_concept'}` |
| [Device Substrate](#device-substrate) | `DEVICE_SUBSTRATE` | `DVSB` | *(None)* |
| [Gas Bottle](#gas-bottle) | `GAS_BOTTLE` | `GASB` | *(None)* |
| [Molecule](#molecule) | `MOLECULE` | `MOLE` | `{'type': 'material_concept'}` |
| [Raw Crystal](#raw-crystal) | `RAW_CRYSTAL` | `RWCR` | *(None)* |
| [Solution](#solution) | `SOLUTION` | `SLTN` | *(None)* |
| [Stamp](#stamp) | `STAMP` | `STMP` | *(None)* |
| [Substance](#substance) | `SUBSTANCE` | `SUBS` | *(None)* |
| [Wafer](#wafer) | `WAFER` | `WAFR` | *(None)* |
| [Wafer Substrate](#wafer-substrate) | `WAFER_SUBSTRATE` | `WFSB` | `{'type': 'slab'}` |
| [Wire](#wire) | `WIRE` | `WIRE` | *(None)* |

#### 1.3 Sample Preparation Actions

| Object Type | Code | Prefix | Metadata |
| :--- | :--- | :--- | :--- |
| [Action](#action) | `ACTION` | `ACTN` | `{'icon': '⚙️', 'type': 'action'}` |
| [Annealing](#annealing) | `ANNEALING` | `HEAT` | `{'icon': '🔥', 'type': 'action'}` |
| [Coating](#coating) | `COATING` | `COAT` | `{'icon': '💧', 'type': 'action'}` |
| [Cooldown](#cooldown) | `COOLDOWN` | `COOL` | `{'icon': '❄️', 'type': 'action'}` |
| [Deposition](#deposition) | `DEPOSITION` | `DEPO` | `{'icon': '🧱', 'type': 'action'}` |
| [Dosing](#dosing) | `DOSING` | `GASD` | `{'icon': '💨', 'type': 'action'}` |
| [Field Emission](#field-emission) | `FIELD_EMISSION` | `FIEM` | `{'icon': '⚡', 'type': 'action'}` |
| [Fishing](#fishing) | `FISHING` | `FISH` | `{'icon': '🎣', 'type': 'action'}` |
| [Light Irradiation](#light-irradiation) | `LIGHT_IRRADIATION` | `LITE` | `{'icon': '💡', 'type': 'action'}` |
| [Mechanical Pressing](#mechanical-pressing) | `MECHANICAL_PRESSING` | `MEPR` | `{'icon': '🗜', 'type': 'action', 'requires_component': False, 'samples_generated': 2}` |
| [Rinse](#rinse) | `RINSE` | `RINS` | `{'icon': '🚿', 'type': 'action'}` |
| [Soaking](#soaking) | `SOAKING` | `SOAK` | `{'icon': '🛁', 'type': 'action'}` |
| [Sputtering](#sputtering) | `SPUTTERING` | `IONB` | `{'icon': '🔫', 'type': 'action'}` |

#### 1.4 Instruments & Hardware Components

| Object Type | Code | Prefix | Metadata |
| :--- | :--- | :--- | :--- |
| [Instrument](#instrument) | `INSTRUMENT` | `ISTR` | `{'collectionType': 'INSTRUMENT_COLLECTION', 'ilog': true, 'type': 'instrument'}` |
| [Instrument STM](#instrument-stm) | `INSTRUMENT.STM` | `ISTM` | `{'collectionType': 'INSTRUMENT_COLLECTION', 'ilog': true, 'type': 'instrument'}` |
| [6-Fold Evaporator](#6-fold-evaporator) | `6_FOLD_EVAPORATOR` | `6FEV` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [AFM Sensor](#afm-sensor) | `AFM_SENSOR` | `AFMS` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Analyser](#analyser) | `ANALYSER` | `ANLS` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Balance](#balance) | `BALANCE` | `BLNC` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [By Hand](#by-hand) | `BY_HAND` | `HAND` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Chamber](#chamber) | `CHAMBER` | `CHBR` | *(None)* |
| [Component](#component) | `COMPONENT` | `COMP` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Cryostat](#cryostat) | `CRYOSTAT` | `CRYO` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [DC Evaporator](#dc-evaporator) | `DC_EVAPORATOR` | `DCEV` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Dewar](#dewar) | `DEWAR` | `DWAR` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [E-beam Heater](#e-beam-heater) | `E_BEAM_HEATER` | `EBHT` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Electrochemical Cell](#electrochemical-cell) | `ELECTROCHEMICAL_CELL` | `ELCL` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Electronics](#electronics) | `ELECTRONICS` | `ELTR` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Filament](#filament) | `FILAMENT` | `FILA` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Glassware](#glassware) | `GLASSWARE` | `GLAS` | *(None)* |
| [Hot Plate](#hot-plate) | `HOT_PLATE` | `HOTP` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Ion Gauge](#ion-gauge) | `ION_GAUGE` | `IONG` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Ion Pump](#ion-pump) | `ION_PUMP` | `IONP` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Mechanical Transfer Press](#mechanical-transfer-press) | `MECHANICAL_TRANSFER_PRESS` | `METP` | `{'collectionType': 'COMPONENT_COLLECTION'}` |
| [PBN Stage](#pbn-stage) | `PBN_STAGE` | `PBNS` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Pipette](#pipette) | `PIPETTE` | `PIPT` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Plasma Cleaner](#plasma-cleaner) | `PLASMA_CLEANER` | `PLCL` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Scroll Pump](#scroll-pump) | `SCROLL_PUMP` | `SCLP` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Spin Coater](#spin-coater) | `SPIN_COATER` | `SPCO` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [SPM Controller](#spm-controller) | `SPM_CONTROLLER` | `SPMC` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Sputter Gun](#sputter-gun) | `SPUTTER_GUN` | `SPTG` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [STM Tip](#stm-tip) | `STM_TIP` | `STMT` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Thyracont](#thyracont) | `THYRACONT` | `THYR` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Turbo Pump](#turbo-pump) | `TURBO_PUMP` | `TRBP` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Vacuum Oven](#vacuum-oven) | `VACUUM_OVEN` | `VAOV` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Valve](#valve) | `VALVE` | `VALV` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |

#### 1.5 Component Settings

| Object Type | Code | Prefix | Metadata |
| :--- | :--- | :--- | :--- |
| [6-Fold Evaporator Settings](#6-fold-evaporator-settings) | `6_FOLD_EVAPORATOR_SETTINGS` | `6FST` | *(None)* |
| [Analyser Settings](#analyser-settings) | `ANALYSER_SETTINGS` | `ANST` | *(None)* |
| [Balance Settings](#balance-settings) | `BALANCE_SETTINGS` | `BLST` | *(None)* |
| [By Hand Settings](#by-hand-settings) | `BY_HAND_SETTINGS` | `BHST` | `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}` |
| [Cryostat Settings](#cryostat-settings) | `CRYOSTAT_SETTINGS` | `CRST` | *(None)* |
| [DC Evaporator Settings](#dc-evaporator-settings) | `DC_EVAPORATOR_SETTINGS` | `DCST` | *(None)* |
| [E-beam Heater Settings](#e-beam-heater-settings) | `E_BEAM_HEATER_SETTINGS` | `EBHS` | *(None)* |
| [Electrochemical Cell Settings](#electrochemical-cell-settings) | `ELECTROCHEMICAL_CELL_SETTINGS` | `ELCS` | *(None)* |
| [Glassware Settings](#glassware-settings) | `GLASSWARE_SETTINGS` | `GLST` | *(None)* |
| [Hot Plate Settings](#hot-plate-settings) | `HOT_PLATE_SETTINGS` | `HTPS` | *(None)* |
| [Ion Gauge Settings](#ion-gauge-settings) | `ION_GAUGE_SETTINGS` | `IONG` | *(None)* |
| [Mechanical Transfer Press Settings](#mechanical-transfer-press-settings) | `MECHANICAL_TRANSFER_PRESS_SETTINGS` | `MTPS` | *(None)* |
| [PBN Stage Settings](#pbn-stage-settings) | `PBN_STAGE_SETTINGS` | `PBST` | *(None)* |
| [Pipette Settings](#pipette-settings) | `PIPETTE_SETTINGS` | `PPTS` | *(None)* |
| [Plasma Cleaner Settings](#plasma-cleaner-settings) | `PLASMA_CLEANER_SETTINGS` | `PCST` | *(None)* |
| [Spin Coater Settings](#spin-coater-settings) | `SPIN_COATER_SETTINGS` | `SPCS` | *(None)* |
| [Sputter Gun Settings](#sputter-gun-settings) | `SPUTTER_GUN_SETTINGS` | `SGST` | *(None)* |
| [Vacuum Oven Settings](#vacuum-oven-settings) | `VACUUM_OVEN_SETTINGS` | `VAOS` | *(None)* |
| [Valve Settings](#valve-settings) | `VALVE_SETTINGS` | `VVST` | *(None)* |

#### 1.6 Instrument Logbook (iLog) Entries

| Object Type | Code | Prefix | Metadata |
| :--- | :--- | :--- | :--- |
| [🔥 Bakeout](#-bakeout) | `BAKEOUT_LOGENTRY` | `BAKEOUTLOG` | `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#e67800', 'icon': '🔥', 'type': 'BAKEOUT_LOGENTRY'}` |
| [⚙️ Calibration & Optimization](#%EF%B8%8F-calibration--optimization) | `CALIBRATION_OPTIMIZATION_LOGENTRY` | `CALIBRATIONOPTIMIZATIONLOG` | `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#40cd54', 'icon': '⚙️', 'type': 'CALIBRATION_OPTIMIZATION_LOGENTRY'}` |
| [🧼 Cleaning](#-cleaning) | `CLEANING_LOGENTRY` | `CLEANINGLOG` | `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#dcbe28', 'icon': '🧼', 'type': 'CLEANING_LOGENTRY'}` |
| [💬 Comment](#-comment) | `COMMENT_LOGENTRY` | `COMMENTLOG` | `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#aa78c8', 'icon': '💬', 'type': 'COMMENT_LOGENTRY'}` |
| [❄️ Cryogen Filling](#%EF%B8%8F-cryogen-filling) | `CRYOGEN_FILLING_LOGENTRY` | `CRYOGENFILLINGLOG` | `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#005aaa', 'icon': '❄️', 'type': 'CRYOGEN_FILLING_LOGENTRY'}` |
| [💨 Degasing](#-degasing) | `DEGASING_LOGENTRY` | `DEGASINGLOG` | `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#009678', 'icon': '💨', 'type': 'DEGASING_LOGENTRY'}` |
| [⚠️ Errors & Problems](#%EF%B8%8F-errors--problems) | `ERRORS_AND_PROBLEMS_LOGENTRY` | `ERRORSANDPROBLEMSLOG` | `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#b8131d', 'icon': '⚠️', 'type': 'ERRORS_AND_PROBLEMS_LOGENTRY'}` |
| [🔧 Maintenance](#-maintenance) | `MAINTENANCE_LOGENTRY` | `MAINTENANCELOG` | `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#966e3c', 'icon': '🔧', 'type': 'MAINTENANCE_LOGENTRY'}` |
| [📝 Other](#-other) | `OTHER_LOGENTRY` | `OTHERLOG` | `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#788c96', 'icon': '📝', 'type': 'OTHER_LOGENTRY'}` |

#### 1.7 Simulations & Computational Entities

The target defines thirteen result types, independently of the numerical method:

Numeric sequences use `ARRAY_REAL` with `Multivalued` set to `False`. A sequence
with one value is stored as an array, for example `[1e-7]`. OpenBIS does not
index the individual elements for numeric property searches.

| Object Type | Code | Prefix | Metadata | Scope |
| :--- | :--- | :--- | :--- | :--- |
| [Energy Calculation](#energy-calculation) | `ENERGY_CALCULATION` | `ENERGY` | *(None)* | Fixed-geometry total energy |
| [Geometry Optimisation](#geometry-optimisation) | `GEOMETRY_OPTIMISATION` | `GEOP` | *(None)* | Optimized atomistic geometry |
| [Band Structure](#band-structure) | `BAND_STRUCTURE` | `BAND` | *(None)* | Electronic bands; global gap may be unknown |
| [Band Unfolding](#band-unfolding) | `BAND_UNFOLDING` | `UNFD` | *(None)* | Unfolded band weights |
| [Charge Analysis](#charge-analysis) | `CHARGE_ANALYSIS` | `CHARGE` | *(None)* | Atomic or model-orbital populations |
| [DOS](#dos) | `DOS` | `DOS` | *(None)* | Electronic DOS, including projected DOS |
| [Minimum Energy Path](#minimum-energy-path) | `MINIMUM_ENERGY_PATH` | `MEP` | *(None)* | NEB and replica paths |
| [SPM Simulation](#spm-simulation) | `SPM_SIMULATION` | `SPMS` | *(None)* | Stored spatial grids and probe maps |
| [Vibrational Spectroscopy](#vibrational-spectroscopy) | `VIBRATIONAL_SPECTROSCOPY` | `VBSP` | *(None)* | Phonons, IR and Raman |
| [Molecular Dynamics](#molecular-dynamics) | `MOLECULAR_DYNAMICS` | `MD` | *(None)* | Dynamics results |
| [Model Hamiltonian](#model-hamiltonian) | `MODEL_HAMILTONIAN` | `MODH` | *(None)* | Spin, Hubbard, tight-binding, Wannier or general models |
| [Electronic Structure](#electronic-structure) | `ELECTRONIC_STRUCTURE` | `ELST` | *(None)* | Electronic states, analyses and preparation; explicit subtype required |
| [Unclassified Simulation](#unclassified-simulation) | `UNCLASSIFIED_SIMULATION` | `UNSM` | *(None)* | Explicit manual fallback for arbitrary archives; never a supported automatic export |

Shared provenance uses [AiiDA Node](#aiida-node), [Atomistic Model](#atomistic-model),
[Code](#code), [Computer](#computer) and [Executable](#executable), with
[Software](#software) describing software independently of a configured executable.
A spin/orbital connectivity graph is not an atomistic structure. `ED`, `DMRG`,
`TB`, `MFH_TB` and `CAS` are method-family terms, not additional object types.
Use the existing `MODEL` field for the Hamiltonian family and `METHOD_FAMILY`
for its solver/approximation; ED and DMRG remain distinct.

Obsolete `PDOS`, `STM_SIMULATION`, `POTENTIAL_ENERGY_CALCULATION`,
`MINIMUM_ENERGY_POTENTIAL` and `MEAN_FIELD_HUBBARD` definitions are not export
targets. Existing server records are not removed by this documentation update.


#### 1.8 Administrative, Locations & Publications

| Object Type | Code | Prefix | Metadata |
| :--- | :--- | :--- | :--- |
| [Author](#author) | `AUTHOR` | `AUTH` | *(None)* |
| [Draft](#draft) | `DRAFT` | `DRFT` | *(None)* |
| [Grant](#grant) | `GRANT` | `GRNT` | *(None)* |
| [Group](#group) | `GROUP` | `GROP` | *(None)* |
| [Organisation](#organisation) | `ORGANISATION` | `ORGA` | *(None)* |
| [Person](#person) | `PERSON` | `PERS` | *(None)* |
| [Publication](#publication) | `PUBLICATION` | `PUB` | *(None)* |
| [Room](#room) | `ROOM` | `ROOM` | *(None)* |

<details>
<summary><strong>📚 Full Alphabetical List of Object Types (Click to Expand/Collapse)</strong></summary>

* The target model contains the following object types:
    * [2D Layer Material](#2d-layer-material)
    * [6-Fold Evaporator](#6-fold-evaporator)
    * [6-Fold Evaporator Settings](#6-fold-evaporator-settings)
    * [Action](#action)
    * [AFM Sensor](#afm-sensor)
    * [Aiida Node](#aiida-node)
    * [Analyser](#analyser)
    * [Analyser Settings](#analyser-settings)
    * [Analysis](#analysis)
    * [Annealing](#annealing)
    * [Atomistic Model](#atomistic-model)
    * [Author](#author)
    * [Balance](#balance)
    * [Balance Settings](#balance-settings)
    * [Band Structure](#band-structure)
    * [Band Unfolding](#band-unfolding)
    * [By Hand](#by-hand)
    * [By Hand Settings](#by-hand-settings)
    * [Chamber](#chamber)
    * [Charge Analysis](#charge-analysis)
    * [Coating](#coating)
    * [Code](#code)
    * [Component](#component)
    * [Computer](#computer)
    * [Cooldown](#cooldown)
    * [Cryostat](#cryostat)
    * [Cryostat Settings](#cryostat-settings)
    * [Crystal](#crystal)
    * [Crystal Concept](#crystal-concept)
    * [DC Evaporator](#dc-evaporator)
    * [DC Evaporator Settings](#dc-evaporator-settings)
    * [Deposition](#deposition)
    * [Device Substrate](#device-substrate)
    * [Dewar](#dewar)
    * [DOS](#dos)
    * [Dosing](#dosing)
    * [Draft](#draft)
    * [E-beam Heater](#e-beam-heater)
    * [E-beam Heater Settings](#e-beam-heater-settings)
    * [Electrochemical Cell](#electrochemical-cell)
    * [Electrochemical Cell Settings](#electrochemical-cell-settings)
    * [Electronic Structure](#electronic-structure)
    * [Electronics](#electronics)
    * [Energy Calculation](#energy-calculation)
    * [Executable](#executable)
    * [Field Emission](#field-emission)
    * [Filament](#filament)
    * [Fishing](#fishing)
    * [Gas Bottle](#gas-bottle)
    * [Geometry Optimisation](#geometry-optimisation)
    * [Glassware](#glassware)
    * [Glassware Settings](#glassware-settings)
    * [Grant](#grant)
    * [Group](#group)
    * [Hot Plate](#hot-plate)
    * [Hot Plate Settings](#hot-plate-settings)
    * [Instrument](#instrument)
    * [Instrument STM](#instrument-stm)
    * [Ion Gauge](#ion-gauge)
    * [Ion Gauge Settings](#ion-gauge-settings)
    * [Ion Pump](#ion-pump)
    * [Light Irradiation](#light-irradiation)
    * [Measurement Session](#measurement-session)
    * [Mechanical Pressing](#mechanical-pressing)
    * [Mechanical Transfer Press](#mechanical-transfer-press)
    * [Mechanical Transfer Press Settings](#mechanical-transfer-press-settings)
    * [Minimum Energy Path](#minimum-energy-path)
    * [Model Hamiltonian](#model-hamiltonian)
    * [Molecular Dynamics](#molecular-dynamics)
    * [Molecule](#molecule)
    * [Organisation](#organisation)
    * [PBN Stage](#pbn-stage)
    * [PBN Stage Settings](#pbn-stage-settings)
    * [Person](#person)
    * [Pipette](#pipette)
    * [Pipette Settings](#pipette-settings)
    * [Plasma Cleaner](#plasma-cleaner)
    * [Plasma Cleaner Settings](#plasma-cleaner-settings)
    * [Preparation](#preparation)
    * [Process](#process)
    * [Process Step](#process-step)
    * [Publication](#publication)
    * [Raw Crystal](#raw-crystal)
    * [Result](#result)
    * [Rinse](#rinse)
    * [Room](#room)
    * [Sample](#sample)
    * [Scroll Pump](#scroll-pump)
    * [Soaking](#soaking)
    * [Software](#software)
    * [Solution](#solution)
    * [Spin Coater](#spin-coater)
    * [Spin Coater Settings](#spin-coater-settings)
    * [SPM Controller](#spm-controller)
    * [SPM Simulation](#spm-simulation)
    * [Sputter Gun](#sputter-gun)
    * [Sputter Gun Settings](#sputter-gun-settings)
    * [Sputtering](#sputtering)
    * [Stamp](#stamp)
    * [STM Tip](#stm-tip)
    * [Substance](#substance)
    * [Thyracont](#thyracont)
    * [Turbo Pump](#turbo-pump)
    * [Unclassified Simulation](#unclassified-simulation)
    * [Vacuum Oven](#vacuum-oven)
    * [Vacuum Oven Settings](#vacuum-oven-settings)
    * [Valve](#valve)
    * [Valve Settings](#valve-settings)
    * [Vibrational Spectroscopy](#vibrational-spectroscopy)
    * [Wafer](#wafer)
    * [Wafer Substrate](#wafer-substrate)
    * [Wire](#wire)
    * [⚙️ Calibration & Optimization](#-calibration--optimization)
    * [⚠️ Errors & Problems](#-errors--problems)
    * [❄️ Cryogen Filling](#-cryogen-filling)
    * [💨 Degasing](#-degasing)
    * [💬 Comment](#-comment)
    * [📝 Other](#-other)
    * [🔥 Bakeout](#-bakeout)
    * [🔧 Maintenance](#-maintenance)
    * [🧼 Cleaning](#-cleaning)

</details>

---

### 2D Layer Material
* **Code:** `2D_LAYER_MATERIAL`
* **Generated code prefix:** `TDLM`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'type': 'slab'}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `supplier_own_name` | Supplier own name | Supplier own name | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Material Composition & Structure

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `top_layer_material` | Top Layer Material | Top layer material | VARCHAR | False | False | False |  |  |
| `layer_count` | Number of layers | Number of layers | VARCHAR | False | False | False |  |  |
| `impurities` | Impurities | Impurities | VARCHAR | False | False | False |  |  |
| `heterostructure_stack` | Heterostructure Stack | Heterostructure Stack | XML | False | False | False |  | `{'custom_widget': 'Spreadsheet'}` |
| `substrate` | Substrate | Substrate | VARCHAR | False | False | False |  |  |
| `sample_plate` | Sample Plate | Sample Plate | VARCHAR | False | False | False |  |  |

#### Section: Synthesis & Origin

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `growth_method` | Growth/Fabrication Method | Growth/Fabrication method | VARCHAR | False | False | False |  |  |
| `synthesised_by` | Synthesised by | Synthesised by | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'PERSON, GROUP'}` |
| `supplier` | Supplier | Supplier | OBJECT (All) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |

#### Section: Dimensions

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `shape` | Shape | Shape | CONTROLLEDVOCABULARY (SHAPE_ENUM) | False | False | False |  |  |
| `diameter_mm` | Diameter [mm] | Diameter [mm] | REAL | False | False | False |  |  |
| `height_mm` | Height [mm] | Height [mm] | REAL | False | False | False |  |  |
| `width_mm` | Width [mm] | Width [mm] | REAL | False | False | False |  |  |
| `thickness_mm` | Thickness [mm] | Thickness [mm] | REAL | False | False | False |  |  |

#### Section: Storage & Location

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `special_storage_conditions` | Special Storage Conditions | Special storage conditions | CONTROLLEDVOCABULARY (SPECIALSTORAGECONDITIONSENUM) | False | True | False |  |  |
| `package_opening_date` | Package opening date | Package opening date | DATE | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### 6-Fold Evaporator
* **Code:** `6_FOLD_EVAPORATOR`
* **Generated code prefix:** `6FEV`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `slot_number` | Slot number | Slot number | INTEGER | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `target_temperature_k` | Target Temperature [K] | Target temperature [K] | REAL | False | False | False |  |  |
| `p_value` | P value | P value | REAL | False | False | False |  |  |
| `i_value` | I value | I value | REAL | False | False | False |  |  |
| `ep_percentage` | EP (%) | EP (%) | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### 6-Fold Evaporator Settings
* **Code:** `6_FOLD_EVAPORATOR_SETTINGS`
* **Generated code prefix:** `6FST`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| 6_FOLD_EVAPORATOR | 1 | 1 |

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `target_temperature_k` | Target Temperature [K] | Target temperature [K] | REAL | False | False | False |  |  |
| `p_value` | P value | P value | REAL | False | False | False |  |  |
| `i_value` | I value | I value | REAL | False | False | False |  |  |
| `ep_percentage` | EP (%) | EP (%) | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Action
* **Code:** `ACTION`
* **Generated code prefix:** `ACTN`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'icon': '⚙️', 'type': 'action'}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `duration` | Duration | Duration | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Component & Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `components_names` | Component(s) name(s) | Component(s) name(s) | VARCHAR | False | True | False |  |  |
| `components_settings_values` | Component(s) settings values | Component(s) settings values | VARCHAR | False | True | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### AFM Sensor
* **Code:** `AFM_SENSOR`
* **Generated code prefix:** `AFMS`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| WIRE | 0 | - |

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Technical specifications

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'PERSON, GROUP'}` |
| `fabrication_method` | Fabrication method | Fabrication method | VARCHAR | False | False | False |  |  |
| `fabrication_date` | Fabrication date | Fabrication date | DATE | False | False | False |  |  |
| `resonance_frequency_hz` | Resonance frequency [Hz] | Resonance frequency [Hz] | REAL | False | False | False |  |  |

#### Section: Storage & Location

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### Aiida Node
* **Code:** `AIIDA_NODE`
* **Generated code prefix:** `ADND`
* **Semantic Annotation:**
* **Metadata:**

#### Section:

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |
| `description` | Description | Description | VARCHAR | False | False | False |
| `comments` | Comments | Comments | VARCHAR | False | False | False |
| `wfms_uuid` | WFMS UUID | WFMS UUID | VARCHAR | False | False | False |

### Analyser
* **Code:** `ANALYSER`
* **Generated code prefix:** `ANLS`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'PERSON, GROUP'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `density_g_cm3` | Density [g/cm3] | Density [g/cm3] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Analyser Settings
* **Code:** `ANALYSER_SETTINGS`
* **Generated code prefix:** `ANST`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| ANALYSER | 1 | 1 |

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `density_g_cm3` | Density [g/cm3] | Density [g/cm3] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Analysis
* **Code:** `ANALYSIS`
* **Generated code prefix:** `ANLY`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| MEASUREMENT_SESSION | 0 | - |

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Annealing
* **Code:** `ANNEALING`
* **Generated code prefix:** `HEAT`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'icon': '🔥', 'type': 'action'}`

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `duration` | Duration | Duration | VARCHAR | False | False | False |  |  |
| `pbn_stage` | PBN Stage | PBN Stage | OBJECT (PBN_STAGE) | False | False | False |  |  |
| `pbn_stage_settings` | PBN Stage Settings | PBN Stage Settings | OBJECT (PBN_STAGE_SETTINGS) | False | False | False |  |  |
| `dc_evaporator` | DC Evaporator | DC Evaporator | OBJECT (DC_EVAPORATOR) | False | False | False |  |  |
| `dc_evaporator_settings` | DC Evaporator Settings | DC Evaporator Settings | OBJECT (DC_EVAPORATOR_SETTINGS) | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Atomistic Model
* **Code:** `ATOMISTIC_MODEL`
* **Generated code prefix:** `ATMO`
* **Semantic Annotation:**
* **Metadata:**

#### Parents:
| Object Type| Minimum | Maximum |
| :--- | :--- | :--- |
| MOLECULE | 0 | - |
| CRYSTAL_CONCEPT | 0 | - |
| GEOMETRY_OPTIMISATION | 0 | - |

#### Children:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| ENERGY_CALCULATION | 0 | - |
| GEOMETRY_OPTIMISATION | 0 | - |
| BAND_STRUCTURE | 0 | - |
| BAND_UNFOLDING | 0 | - |
| CHARGE_ANALYSIS | 0 | - |
| DOS | 0 | - |
| MINIMUM_ENERGY_PATH | 0 | - |
| SPM_SIMULATION | 0 | - |
| VIBRATIONAL_SPECTROSCOPY | 0 | - |
| MOLECULAR_DYNAMICS | 0 | - |
| UNCLASSIFIED_SIMULATION | 0 | - |
| MODEL_HAMILTONIAN | 0 | - |
| ELECTRONIC_STRUCTURE | 0 | - |

#### Section:

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |
| `description` | Description | Description | VARCHAR | False | False | False |
| `comments` | Comments | Comments | VARCHAR | False | False | False |
| `wfms_uuid` | WFMS UUID | WFMS UUID | VARCHAR | False | False | False |
| `cell` | Cell | Cell | JSON | False | False | False |
| `dimensionality` | Dimensionality | Dimensionality | INTEGER | False | False | False |
| `periodic_boundary_conditions` | PBC | PBC | BOOLEAN | False | True | False |
| `volume` | Volume | Volume | REAL | False | False | False |

### Author
* **Code:** `AUTHOR`
* **Generated code prefix:** `AUTH`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `person` | Person | Person | OBJECT (PERSON) | False | False | False |  |  |
| `affiliations` | Affiliation(s) | Affiliation(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### 🔥 Bakeout
* **Code:** `BAKEOUT_LOGENTRY`
* **Generated code prefix:** `BAKEOUTLOG`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#e67800', 'icon': '🔥', 'type': 'BAKEOUT_LOGENTRY'}`

#### Section: GeneralInfo

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `valid_from` | Valid From | Valid From | VARCHAR | False | False | False |  |  |
| `ilog_logbook` | ILOG_LOGBOOK | This is the iLog logbook entry identifier. | BOOLEAN | False | False | False |  |  |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `document` | Document | Document | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### Balance
* **Code:** `BALANCE`
* **Generated code prefix:** `BLNC`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `weight_g` | Weight [g] | Weight [g] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Balance Settings
* **Code:** `BALANCE_SETTINGS`
* **Generated code prefix:** `BLST`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:

| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| BALANCE | 1 | 1 |

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `weight_g` | Weight [g] | Weight [g] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Band Structure
* **Code:** `BAND_STRUCTURE`
* **Generated code prefix:** `BAND`
* **Semantic Annotation:**
* **Metadata:**
* **Description:** Electronic band-structure calculation.

#### Parents:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| ATOMISTIC_MODEL | 0 | - |
| CRYSTAL_CONCEPT | 0 | - |

At least one `ATOMISTIC_MODEL` or `CRYSTAL_CONCEPT` parent is required.

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | True | False | False |  |  |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

#### Section: Method

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `method_family` | Method family | Method family | CONTROLLEDVOCABULARY (SIMULATION_METHOD_FAMILY_ENUM) | True | False | False |  |  |
| `method_modifiers` | Method modifiers | Method modifiers | CONTROLLEDVOCABULARY (SIMULATION_METHOD_MODIFIER_ENUM) | False | True | False |  |  |
| `charge` | Charge | Charge | REAL | True | False | False |  |  |
| `method_label` | Method label | Method label | VARCHAR | False | False | False |  |  |

#### Section: Results

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `band_gap_ev` | Band gap (eV) | Global band gap when established; absent is not zero | REAL | False | False | False |  |  |
| `converged` | Converged | Converged | BOOLEAN | True | False | False |  |  |
| `k_path` | k-path | k-path | VARCHAR | False | False | False |  |  |
| `electronic_gap_type` | Electronic gap type | Electronic gap type | CONTROLLEDVOCABULARY (ELECTRONIC_GAP_TYPE_ENUM) | False | False | False |  |  |

#### Section: Electronic properties

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `fermi_energy_ev` | Fermi energy (eV) | Fermi energy (eV) | ARRAY_REAL | False | False | False |  |  |
| `spin_multiplicity` | Spin multiplicity | Spin multiplicity | INTEGER | False | False | False |  |  |
| `total_magnetization_bohr_magneton` | Total magnetization (Bohr magneton) | Total magnetization (Bohr magneton) | REAL | False | False | False |  |  |
| `absolute_magnetization_bohr_magneton` | Absolute magnetization (Bohr magneton) | Absolute magnetization (Bohr magneton) | REAL | False | False | False |  |  |

#### Section: Provenance

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `executables` | Executables | Executables | OBJECT (EXECUTABLE) | False | True | False |  |  |
| `aiida_node` | AiiDA node | AiiDA node | OBJECT (AIIDA_NODE) | False | False | False |  |  |
| `aiida_source_uuid` | AiiDA source UUID | AiiDA source UUID | VARCHAR | False | False | False |  |  |

### By Hand
* **Code:** `BY_HAND`
* **Generated code prefix:** `HAND`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### By Hand Settings
* **Code:** `BY_HAND_SETTINGS`
* **Generated code prefix:** `BHST`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### ⚙️ Calibration & Optimization
* **Code:** `CALIBRATION_OPTIMIZATION_LOGENTRY`
* **Generated code prefix:** `CALIBRATIONOPTIMIZATIONLOG`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#40cd54', 'icon': '⚙️', 'type': 'CALIBRATION_OPTIMIZATION_LOGENTRY'}`

#### Section: GeneralInfo

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `valid_from` | Valid From | Valid From | VARCHAR | False | False | False |  |  |
| `ilog_logbook` | ILOG_LOGBOOK | This is the iLog logbook entry identifier. | BOOLEAN | False | False | False |  |  |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `document` | Document | Document | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### Chamber
* **Code:** `CHAMBER`
* **Generated code prefix:** `CHBR`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### 🧼 Cleaning
* **Code:** `CLEANING_LOGENTRY`
* **Generated code prefix:** `CLEANINGLOG`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#dcbe28', 'icon': '🧼', 'type': 'CLEANING_LOGENTRY'}`

#### Section: GeneralInfo

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `valid_from` | Valid From | Valid From | VARCHAR | False | False | False |  |  |
| `ilog_logbook` | ILOG_LOGBOOK | This is the iLog logbook entry identifier. | BOOLEAN | False | False | False |  |  |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `document` | Document | Document | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### Coating
* **Code:** `COATING`
* **Generated code prefix:** `COAT`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'icon': '💧', 'type': 'action'}`

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `duration` | Duration | Duration | VARCHAR | False | False | False |  |  |
| `solution` | Solution | Solution | OBJECT (SOLUTION) | False | False | False |  |  |
| `pipette` | Pipette | Pipette | OBJECT (PIPETTE) | False | False | False |  |  |
| `pipette_settings` | Pipette settings | Pipette settings | OBJECT (PIPETTE_SETTINGS) | False | False | False |  |  |
| `spin_coater` | Spin Coater | Spin Coater | OBJECT (SPIN_COATER) | False | False | False |  |  |
| `spin_coater_settings` | Spin Coater Settings | Spin Coater Settings | OBJECT (SPIN_COATER_SETTINGS) | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Code
* **Code:** `CODE`
* **Generated code prefix:** `CODE`
* **Semantic Annotation:**
* **Metadata:**

#### Section:

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |
| `description` | Description | Description | VARCHAR | False | False | False |
| `comments` | Comments | Comments | VARCHAR | False | False | False |
| `version` | Version | Version | VARCHAR | False | False | False |
| `url` | URL | URL | HYPERLINK | False | False | False |

### 💬 Comment
* **Code:** `COMMENT_LOGENTRY`
* **Generated code prefix:** `COMMENTLOG`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#aa78c8', 'icon': '💬', 'type': 'COMMENT_LOGENTRY'}`

#### Section: GeneralInfo

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `valid_from` | Valid From | Valid From | VARCHAR | False | False | False |  |  |
| `ilog_logbook` | ILOG_LOGBOOK | This is the iLog logbook entry identifier. | BOOLEAN | False | False | False |  |  |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `document` | Document | Document | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### Component
* **Code:** `COMPONENT`
* **Generated code prefix:** `COMP`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Computer
* **Code:** `COMPUTER`
* **Generated code prefix:** `COMP`
* **Semantic Annotation:**
* **Metadata:**

#### Section:

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |
| `description` | Description | Description | VARCHAR | False | False | False |
| `comments` | Comments | Comments | VARCHAR | False | False | False |
| `url` | URL | URL | HYPERLINK | False | False | False |
| `location` | Location | Location | OBJECT (All) | False | False | False | | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}`|

### Cooldown
* **Code:** `COOLDOWN`
* **Generated code prefix:** `COOL`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'icon': '❄️', 'type': 'action'}`

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `duration` | Duration | Duration | VARCHAR | False | False | False |  |  |
| `cryostat` | Cryostat | Cryostat | OBJECT (CRYOSTAT) | False | False | False |  |  |
| `cryostat_settings` | Cryostat Settings | Cryostat Settings | OBJECT (CRYOSTAT_SETTINGS) | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### ❄️ Cryogen Filling
* **Code:** `CRYOGEN_FILLING_LOGENTRY`
* **Generated code prefix:** `CRYOGENFILLINGLOG`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#005aaa', 'icon': '❄️', 'type': 'CRYOGEN_FILLING_LOGENTRY'}`

#### Section: GeneralInfo

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `valid_from` | Valid From | Valid From | VARCHAR | False | False | False |  |  |
| `ilog_logbook` | ILOG_LOGBOOK | This is the iLog logbook entry identifier. | BOOLEAN | False | False | False |  |  |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `cryogen` | Cryogen | Cryogen | VARCHAR | False | False | False |  |  |
| `weight_before_kg` | Weight Before [kg] | Weight Before [kg] | REAL | False | False | False |  |  |
| `weight_after_kg` | Weight After [kg] | Weight After [kg] | REAL | False | False | False |  |  |
| `document` | Document | Document | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |
| `dewar` | Dewar | Dewar | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Cryostat
* **Code:** `CRYOSTAT`
* **Generated code prefix:** `CRYO`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `target_temperature_k` | Target Temperature [K] | Target Temperature [K] | REAL | False | False | False |  |  |
| `cryogen` | Cryogen | Cryogen | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Cryostat Settings
* **Code:** `CRYOSTAT_SETTINGS`
* **Generated code prefix:** `CRST`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| CRYOSTAT | 1 | 1 |

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `target_temperature_k` | Target Temperature [K] | Target Temperature [K] | REAL | False | False | False |  |  |
| `cryogen` | Cryogen | Cryogen | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Crystal
* **Code:** `CRYSTAL`
* **Generated code prefix:** `CRRE`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'type': 'slab'}`

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| CRYSTAL_CONCEPT | 1 | 1 |

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `barcode` | Custom Barcode | Custom Barcode | VARCHAR | False | False | False |  |  |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `face` | Face | Face | VARCHAR | False | False | False |  |  |
| `material` | Material | Material | VARCHAR | False | False | False |  |  |
| `sample_plate` | Sample plate | Sample plate | VARCHAR | False | False | False |  |  |
| `multing_temperature_k` | Multing temperature [K] | Multing temperature [K] | REAL | False | False | False |  |  |
| `diameter_mm` | Diameter [mm] | Diameter [mm] | REAL | False | False | False |  |  |
| `length_mm` | Length [mm] | Length [mm] | REAL | False | False | False |  |  |
| `width_mm` | Width [mm] | Width [mm] | REAL | False | False | False |  |  |
| `thickness_mm` | Thickness [mm] | Thickness [mm] | REAL | False | False | False |  |  |
| `screw_material` | Screw material | Screw material | VARCHAR | False | False | False |  |  |
| `shape` | Shape | Shape | CONTROLLEDVOCABULARY (SHAPE_ENUM) | False | False | False |  |  |
| `reference_number` | Reference number | Reference number | VARCHAR | False | False | False |  |  |
| `current_location` | Current location | Current location (Temporary. It should be replaced by Location in the meantime.) | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |
| `special_storage_conditions` | Special storage condition(s) | Special storage condition(s) | CONTROLLEDVOCABULARY (SPECIALSTORAGECONDITIONSENUM) | False | True | False |  |  |
| `package_opening_date` | Package opening date | Package opening date | DATE | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `supplier` | Supplier | Supplier | OBJECT (All) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `synthesised_by` | Synthesised by | Synthesised by | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'PERSON, GROUP'}` |
| `supplier_own_name` | Supplier own name | Supplier own name | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Crystal Concept
* **Code:** `CRYSTAL_CONCEPT`
* **Generated code prefix:** `CRCO`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'type': 'slab_concept'}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `face` | Face | Face | VARCHAR | False | False | False |  |  |
| `material` | Material | Material | VARCHAR | False | False | False |  |  |
| `lattice_parameters_angstrom` | Lattice parameters [Angstrom] | Lattice parameters [Angstrom] | VARCHAR | False | True | False |  |  |
| `crystal_space_group` | Crystal space group | Crystal space group | INTEGER | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### DC Evaporator
* **Code:** `DC_EVAPORATOR`
* **Generated code prefix:** `DCEV`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `current_a` | Current [A] | Current [A] | REAL | False | False | False |  |  |
| `voltage_v` | Voltage [V] | Voltage [V] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### DC Evaporator Settings
* **Code:** `DC_EVAPORATOR_SETTINGS`
* **Generated code prefix:** `DCST`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| DC_EVAPORATOR | 1 | 1 |

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `current_a` | Current [A] | Current [A] | REAL | False | False | False |  |  |
| `voltage_v` | Voltage [V] | Voltage [V] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### 💨 Degasing
* **Code:** `DEGASING_LOGENTRY`
* **Generated code prefix:** `DEGASINGLOG`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#009678', 'icon': '💨', 'type': 'DEGASING_LOGENTRY'}`

#### Section: GeneralInfo

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `valid_from` | Valid From | Valid From | VARCHAR | False | False | False |  |  |
| `ilog_logbook` | ILOG_LOGBOOK | This is the iLog logbook entry identifier. | BOOLEAN | False | False | False |  |  |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `molecule` | Molecule | Molecule | OBJECT (MOLECULE) | False | False | False |  |  |
| `temperature_celsius` | Temperature [Celsius] | Temperature [Celsius] | REAL | False | False | False |  |  |
| `duration` | Duration | Duration | REAL | False | False | False |  |  |
| `document` | Document | Document | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### Deposition
* **Code:** `DEPOSITION`
* **Generated code prefix:** `DEPO`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'icon': '🧱', 'type': 'action'}`

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `duration` | Duration | Duration | VARCHAR | False | False | False |  |  |
| `substance` | Substance | Substance | OBJECT (SUBSTANCE) | False | False | False |  |  |
| `by_hand` | By Hand | By Hand | OBJECT (BY_HAND) | False | False | False |  |  |
| `by_hand_settings` | By Hand Settings | By Hand | OBJECT (BY_HAND_SETTINGS) | False | False | False |  |  |
| `6_fold_evaporator` | 6-Fold Evaporator | 6-Fold Evaporator | OBJECT (6_FOLD_EVAPORATOR) | False | False | False |  |  |
| `6_fold_evaporator_settings` | 6-Fold Evaporator Settings | 6-Fold Evaporator Settings | OBJECT (6_FOLD_EVAPORATOR_SETTINGS) | False | False | False |  |  |
| `dc_evaporator` | DC Evaporator | DC Evaporator | OBJECT (DC_EVAPORATOR) | False | False | False |  |  |
| `dc_evaporator_settings` | DC Evaporator Settings | DC Evaporator Settings | OBJECT (DC_EVAPORATOR_SETTINGS) | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Device Substrate
* **Code:** `DEVICE_SUBSTRATE`
* **Generated code prefix:** `DVSB`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `special_storage_conditions` | Special storage condition(s) | Special storage condition(s) | CONTROLLEDVOCABULARY (SPECIALSTORAGECONDITIONSENUM) | False | True | False |  |  |
| `sample_plate` | Sample plate | Sample plate | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `supplier` | Supplier | Supplier | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `synthesised_by` | Synthesised by | Synthesised by | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'PERSON, GROUP'}` |
| `supplier_own_name` | Supplier own name | Supplier own name | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Dewar
* **Code:** `DEWAR`
* **Generated code prefix:** `DWAR`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `cryogen` | Cryogen | Cryogen | VARCHAR | False | False | False |  |  |
| `current_weight_kg` | Current weight [kg] | Current weight [kg] | REAL | False | False | False |  |  |
| `tara_weight_kg` | Tara weight [kg] | Tara weight [kg] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Dosing
* **Code:** `DOSING`
* **Generated code prefix:** `GASD`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'icon': '💨', 'type': 'action'}`

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `duration` | Duration | Duration | VARCHAR | False | False | False |  |  |
| `gas_bottle` | Dosing gas | Dosing gas | OBJECT (GAS_BOTTLE) | False | False | False |  |  |
| `valve` | Valve | Valve | OBJECT (VALVE) | False | False | False |  |  |
| `valve_settings` | Valve settings | Valve settings | OBJECT (VALVE_SETTINGS) | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Draft
* **Code:** `DRAFT`
* **Generated code prefix:** `DRFT`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| RESULT | 0 | - |
| GRANT | 0 | - |

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `draft_type` | Draft type | Draft type | CONTROLLEDVOCABULARY (DRAFTTYPEENUM) | False | False | False |  |  |
| `authors` | Authors | Ordered publication draft authors | OBJECT (AUTHOR) | False | True | False |  |  |

The AUTHOR references are stored in publication order in `AUTHORS`. Each
AUTHOR references a PERSON and the affiliations credited on this draft. The
parent RESULT carries the evidence for the draft. Where the deployed schema
allows GRANT parents, each selected grant is visible in the hierarchy graph.
A new DRAFT may leave `DRAFT_TYPE` empty.

[↑ Back to top](#openbis-data-model-documentation)

---

### E-beam Heater
* **Code:** `E_BEAM_HEATER`
* **Generated code prefix:** `EBHT`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General info

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |

#### Section: Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `current_a` | Current [A] | Current [A] | REAL | False | False | False |  |  |
| `voltage_v` | Voltage [V] | Voltage [V] | REAL | False | False | False |  |  |
| `emission_current_a` | Emission current [A] | Emission current [A] | REAL | False | False | False |  |  |
| `target_temperature_k` | Target temperature [K] | Target temperature [K] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### E-beam Heater Settings
* **Code:** `E_BEAM_HEATER_SETTINGS`
* **Generated code prefix:** `EBHS`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: General info

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `current_a` | Current [A] | Current [A] | REAL | False | False | False |  |  |
| `voltage_v` | Voltage [V] | Voltage [V] | REAL | False | False | False |  |  |
| `emission_current_a` | Emission current [A] | Emission current [A] | REAL | False | False | False |  |  |
| `target_temperature_k` | Target temperature [K] | Target temperature [K] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Electrochemical Cell
* **Code:** `ELECTROCHEMICAL_CELL`
* **Generated code prefix:** `ELCL`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General info

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |

#### Section: Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `current_a` | Current [A] | Current [A] | REAL | False | False | False |  |  |
| `voltage_v` | Voltage [V] | Voltage [V] | REAL | False | False | False |  |  |
| `anode` | Anode | Anode | VARCHAR | False | False | False |  |  |
| `cathode` | Cathode | Cathode | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Electrochemical Cell Settings
* **Code:** `ELECTROCHEMICAL_CELL_SETTINGS`
* **Generated code prefix:** `ELCS`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: General info

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `current_a` | Current [A] | Current [A] | REAL | False | False | False |  |  |
| `voltage_v` | Voltage [V] | Voltage [V] | REAL | False | False | False |  |  |
| `anode` | Anode | Anode | VARCHAR | False | False | False |  |  |
| `cathode` | Cathode | Cathode | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Electronics
* **Code:** `ELECTRONICS`
* **Generated code prefix:** `ELTR`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### ⚠️ Errors & Problems
* **Code:** `ERRORS_AND_PROBLEMS_LOGENTRY`
* **Generated code prefix:** `ERRORSANDPROBLEMSLOG`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#b8131d', 'icon': '⚠️', 'type': 'ERRORS_AND_PROBLEMS_LOGENTRY'}`

#### Section: GeneralInfo

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `valid_from` | Valid From | Valid From | VARCHAR | False | False | False |  |  |
| `ilog_logbook` | ILOG_LOGBOOK | This is the iLog logbook entry identifier. | BOOLEAN | False | False | False |  |  |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `document` | Document | Document | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### Executable
* **Code:** `EXECUTABLE`
* **Generated code prefix:** `EXEC`
* **Semantic Annotation:**
* **Metadata:**

#### Section:

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |
| `description` | Description | Description | VARCHAR | False | False | False |
| `comments` | Comments | Comments | VARCHAR | False | False | False |
| `code` | Code | Code | OBJECT (CODE) | False | False | False |
| `computer` | Computer | Computer | OBJECT (COMPUTER) | False | False | False |

### Field Emission
* **Code:** `FIELD_EMISSION`
* **Generated code prefix:** `FIEM`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'icon': '⚡', 'type': 'action'}`

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `duration` | Duration | Duration | VARCHAR | False | False | False |  |  |
| `components_names` | Component(s) name(s) | Component(s) name(s) | VARCHAR | False | True | False |  |  |
| `components_settings_values` | Component(s) settings values | Component(s) settings values | VARCHAR | False | True | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Filament
* **Code:** `FILAMENT`
* **Generated code prefix:** `FILA`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### Fishing
* **Code:** `FISHING`
* **Generated code prefix:** `FISH`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'icon': '🎣', 'type': 'action'}`

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `duration` | Duration | Duration | VARCHAR | False | False | False |  |  |
| `target_substrate` | Target Substrate | Target Substrate | OBJECT (SAMPLE) | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Gas Bottle
* **Code:** `GAS_BOTTLE`
* **Generated code prefix:** `GASB`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `chemical_formula` | Chemical Formula | Chemical Formula | VARCHAR | False | False | False |  |  |
| `amount_mg` | Amount [mg] | Amount [mg] | REAL | False | False | False |  |  |
| `amount_ml` | Amount [ml] | Amount [ml] | REAL | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `special_storage_conditions` | Special storage condition(s) | Special storage condition(s) | CONTROLLEDVOCABULARY (SPECIALSTORAGECONDITIONSENUM) | False | True | False |  |  |
| `package_opening_date` | Package opening date | Package opening date | DATE | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `supplier` | Supplier | Supplier | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Geometry Optimisation
* **Code:** `GEOMETRY_OPTIMISATION`
* **Generated code prefix:** `GEOP`
* **Semantic Annotation:**
* **Metadata:**
* **Description:** Geometry and optional cell optimization.

#### Parents:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| ATOMISTIC_MODEL | 1 | 1 |

#### Children:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| ATOMISTIC_MODEL | 1 | 1 |
| CHARGE_ANALYSIS | 0 | - |

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | True | False | False |  |  |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

#### Section: Method

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `method_family` | Method family | Method family | CONTROLLEDVOCABULARY (SIMULATION_METHOD_FAMILY_ENUM) | True | False | False |  |  |
| `method_modifiers` | Method modifiers | Method modifiers | CONTROLLEDVOCABULARY (SIMULATION_METHOD_MODIFIER_ENUM) | False | True | False |  |  |
| `charge` | Charge | Charge | REAL | True | False | False |  |  |
| `method_label` | Method label | Method label | VARCHAR | False | False | False |  |  |

#### Section: Optimization

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `constrained` | Constrained | Constrained | BOOLEAN | True | False | False |  |  |
| `cell_optimization` | Cell optimization | Cell optimization | BOOLEAN | True | False | False |  |  |
| `constraints_description` | Constraints description | Constraints description | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |
| `cell_constraints` | Cell constraints | Cell constraints | VARCHAR | False | False | False |  |  |

#### Section: Results

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `final_energy_hartree` | Final energy (Hartree) | Final energy (Hartree) | REAL | True | False | False |  |  |
| `converged` | Converged | Converged | BOOLEAN | True | False | False |  |  |
| `final_max_force_hartree_per_bohr` | Final maximum force (Hartree/bohr) | Final maximum force (Hartree/bohr) | REAL | False | False | False |  |  |
| `number_of_steps` | Number of steps | Number of steps | INTEGER | False | False | False |  |  |

#### Section: Electronic properties

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `fermi_energy_ev` | Fermi energy (eV) | Fermi energy (eV) | ARRAY_REAL | False | False | False |  |  |
| `electronic_gap_ev` | Electronic gap (eV) | Electronic gap (eV) | ARRAY_REAL | False | False | False |  |  |
| `spin_multiplicity` | Spin multiplicity | Spin multiplicity | INTEGER | False | False | False |  |  |
| `total_magnetization_bohr_magneton` | Total magnetization (Bohr magneton) | Total magnetization (Bohr magneton) | REAL | False | False | False |  |  |
| `absolute_magnetization_bohr_magneton` | Absolute magnetization (Bohr magneton) | Absolute magnetization (Bohr magneton) | REAL | False | False | False |  |  |

#### Section: Provenance

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `executables` | Executables | Executables | OBJECT (EXECUTABLE) | False | True | False |  |  |
| `aiida_node` | AiiDA node | AiiDA node | OBJECT (AIIDA_NODE) | False | False | False |  |  |
| `aiida_source_uuid` | AiiDA source UUID | AiiDA source UUID | VARCHAR | False | False | False |  |  |

### Glassware
* **Code:** `GLASSWARE`
* **Generated code prefix:** `GLAS`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `volume_ml` | Volume [ml] | Volume [ml] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Glassware Settings
* **Code:** `GLASSWARE_SETTINGS`
* **Generated code prefix:** `GLST`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `volume_ml` | Volume [ml] | Volume [ml] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Grant
* **Code:** `GRANT`
* **Generated code prefix:** `GRNT`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `acronym` | Acronym | Acronym | VARCHAR | False | False | False |  |  |
| `funding_scheme` | Funding scheme | Funding scheme | VARCHAR | False | False | False |  |  |
| `budget_value` | Budget (value) | Budget (value) | REAL | False | False | False |  |  |
| `budget_currency` | Budget (currency) | Budget (currency) | CONTROLLEDVOCABULARY (BUDGET_CURRENCY_ENUM) | False | False | False |  |  |
| `project_id` | Project ID | Project ID | VARCHAR | False | False | False |  |  |
| `acknowledgement_sentence` | Acknowledgement sentence | Acknowledgement sentence | MULTILINE_VARCHAR | False | False | False |  |  |
| `start_date` | Start date | Start date | DATE | False | False | False |  |  |
| `end_date` | End date | End date | DATE | False | False | False |  |  |
| `funder_name` | Funder name | Funder name | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Group
* **Code:** `GROUP`
* **Generated code prefix:** `GROP`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `organisation` | Organisation | Organisation | OBJECT (ORGANISATION) | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Hot Plate
* **Code:** `HOT_PLATE`
* **Generated code prefix:** `HOTP`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `target_temperature_k` | Target temperature [K] | Target temperature [K] | REAL | False | False | False |  |  |
| `speed_level` | Speed level | Speed level | INTEGER | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Hot Plate Settings
* **Code:** `HOT_PLATE_SETTINGS`
* **Generated code prefix:** `HTPS`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `target_temperature_k` | Target temperature [K] | Target temperature [K] | REAL | False | False | False |  |  |
| `speed_level` | Speed level | Speed level | INTEGER | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Instrument
* **Code:** `INSTRUMENT`
* **Generated code prefix:** `ISTR`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'INSTRUMENT_COLLECTION', 'ilog': true, 'type': 'instrument'}`

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `responsibles` | Responsible(s) | Responsible(s) | OBJECT (PERSON) | False | True | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Instrument STM
* **Code:** `INSTRUMENT.STM`
* **Generated code prefix:** `ISTM`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'INSTRUMENT_COLLECTION', 'ilog': true, 'type': 'instrument'}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `responsibles` | Responsible(s) | Responsible(s) | OBJECT (PERSON) | False | True | False |  |  |

#### Section: Components

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `pumps` | Pump(s) | Pump(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'TURBO_PUMP, ION_PUMP, SCROLL_PUMP'}` |
| `gauges` | Gauge(s) | Gauge(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'ION_GAUGE, THYRACONT'}` |
| `vacuum_chambers` | Vacuum chamber(s) | Vacuum chamber(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'CHAMBER'}` |
| `ports_valves` | Port(s)/Valve(s) | Port(s)/Valve(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'VALVE'}` |
| `preparation_tools` | Preparation tool(s) | Preparation tool(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': '6_FOLD_EVAPORATOR, DC_EVAPORATOR, CRYOSTAT, COMPONENT, PBN_STAGE, VALVE, SPUTTER_GUN'}` |
| `analysers` | Analyser(s) | Analyser(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'ANALYSER'}` |
| `mechanical_components` | Mechanical component(s) | Mechanical component(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'COMPONENT'}` |
| `stm_components` | STM component(s) | STM component(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'STM_TIP, COMPONENT, ELECTRONICS'}` |
| `control_data_acquisition` | Control and data acquisition component(s) | Control and data acquisition component(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'SPM_CONTROLLER'}` |
| `temperature_environment_control` | Temperature and environment control component(s) | Temperature and environment control component(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'CRYOSTAT, COMPONENT'}` |
| `auxiliary_components` | Auxiliary component(s) | Auxiliary component(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'COMPONENT, ANALYSER, ELECTRONICS'}` |

#### Section: Materials

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `substances` | Substance(s) | Substance(s) | OBJECT (SUBSTANCE) | False | True | False |  |  |
| `crystals` | Crystal(s) | Crystal(s) | OBJECT (CRYSTAL) | False | True | False |  |  |
| `wafer_samples` | Wafer sample(s) | Wafer sample(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': '2D_LAYER_MATERIAL, WAFER_SUBSTRATE'}` |

#### Section: Accessories

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `tip_sensors` | Tip sensor(s) | Tip sensor(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'STM_TIP, AFM_SENSOR'}` |
| `consumables` | Consumable(s) | Consumable(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'GAS_BOTTLE'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### Ion Gauge
* **Code:** `ION_GAUGE`
* **Generated code prefix:** `IONG`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `filament_current_a` | Filament current [A] | Filament current [A] | REAL | False | False | False |  |  |
| `filament` | Filament | Filament | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Ion Gauge Settings
* **Code:** `ION_GAUGE_SETTINGS`
* **Generated code prefix:** `IONG`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| ION_GAUGE | 1 | 1 |

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `filament_current_a` | Filament current [A] | Filament current [A] | REAL | False | False | False |  |  |
| `filament` | Filament | Filament | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Ion Pump
* **Code:** `ION_PUMP`
* **Generated code prefix:** `IONP`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Light Irradiation
* **Code:** `LIGHT_IRRADIATION`
* **Generated code prefix:** `LITE`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'icon': '💡', 'type': 'action'}`

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `duration` | Duration | Duration | VARCHAR | False | False | False |  |  |
| `components_names` | Component(s) name(s) | Component(s) name(s) | VARCHAR | False | True | False |  |  |
| `components_settings_values` | Component(s) settings values | Component(s) settings values | VARCHAR | False | True | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### 🔧 Maintenance
* **Code:** `MAINTENANCE_LOGENTRY`
* **Generated code prefix:** `MAINTENANCELOG`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#966e3c', 'icon': '🔧', 'type': 'MAINTENANCE_LOGENTRY'}`

#### Section: GeneralInfo

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `valid_from` | Valid From | Valid From | VARCHAR | False | False | False |  |  |
| `ilog_logbook` | ILOG_LOGBOOK | This is the iLog logbook entry identifier. | BOOLEAN | False | False | False |  |  |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `document` | Document | Document | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### Measurement Session
* **Code:** `MEASUREMENT_SESSION`
* **Generated code prefix:** `MSSE`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| SAMPLE | 1 | - |
| INSTRUMENT | 0 | - |
| INSTRUMENT.STM | 0 | - |

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `default_object_view` | Default Object View | Default Object View | CONTROLLEDVOCABULARY (DEFAULT_OBJECT_VIEWS) | False | False | False |  |  |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `measurement_folder_path` | Measurement Folder Path | Measurement Folder Path | VARCHAR | False | False | False |  |  |

The Sample measurement uploader links the selected sample and instrument to this
object in the experiment. It sets `DEFAULT_OBJECT_VIEW=IMAGING_GALLERY_VIEW` and
attaches its Nanonis SXM and DAT uploads as [`IMAGING_DATA`](#imaging-data).

[↑ Back to top](#openbis-data-model-documentation)

---

### Mechanical Pressing
* **Code:** `MECHANICAL_PRESSING`
* **Generated code prefix:** `MEPR`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'icon': '🗜', 'type': 'action', 'requires_component': False, 'samples_generated': 2}`

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `duration` | Duration | Duration | VARCHAR | False | False | False |  |  |
| `stamp` | Stamp | Stamp | OBJECT (SAMPLE) | False | False | False |  |  |
| `by_hand` | By hand | By hand | OBJECT (BY_HAND) | False | False | False |  |  |
| `by_hand_settings` | By hand settings | By hand settings | OBJECT (BY_HAND_SETTINGS) | False | False | False |  |  |
| `mechanical_transfer_press` | Mechanical transfer press | Mechanical transfer press | OBJECT (MECHANICAL_TRANSFER_PRESS) | False | False | False |  |  |
| `mechanical_transfer_press_settings` | Mechanical transfer press settings | Mechanical transfer press settings | OBJECT (MECHANICAL_TRANSFER_PRESS_SETTINGS) | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Mechanical Transfer Press
* **Code:** `MECHANICAL_TRANSFER_PRESS`
* **Generated code prefix:** `METP`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION'}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `target_temperature_k` | Target Temperature [K] | Target Temperature [K] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Mechanical Transfer Press Settings
* **Code:** `MECHANICAL_TRANSFER_PRESS_SETTINGS`
* **Generated code prefix:** `MTPS`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Molecule
* **Code:** `MOLECULE`
* **Generated code prefix:** `MOLE`
* **Semantic Annotation:**
* **Metadata:** `{'type': 'material_concept'}`

#### Parents:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| MOLECULE | 0 | - |

#### Children:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| MOLECULE | 0 | - |
| ATOMISTIC_MODEL | 0 | - |
| ENERGY_CALCULATION | 0 | - |
| DOS | 0 | - |
| UNCLASSIFIED_SIMULATION | 0 | - |
| MODEL_HAMILTONIAN | 0 | - |
| ELECTRONIC_STRUCTURE | 0 | - |

#### Section:

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |
| `description` | Description | Description | VARCHAR | False | False | False |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False | | `{'custom_widget': 'Word Processor'}` |
| `chemdraw_name` | ChemDraw Name | ChemDraw Name | VARCHAR | False | False | False |
| `empa_number` | Empa Number | Empa Number | INTEGER | False | False | False |
| `smiles` | SMILES | SMILES | VARCHAR | False | False | False |
| `cxsmiles` | CXSMILES | Round-trip validated CXSMILES representation of a periodic repeat unit | VARCHAR | False | False | False |
| `sum_formula` | Sum Formula | Sum Formula | VARCHAR | False | False | False |
| `cas_number` | CAS Number | CAS Number | VARCHAR | False | False | False |
| `iupac_name` | IUPAC Name | IUPAC Name | VARCHAR | False | False | False |

### Organisation
* **Code:** `ORGANISATION`
* **Generated code prefix:** `ORGA`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `address` | Address | Address | VARCHAR | False | False | False |  |  |
| `email` | Email | Email | VARCHAR | False | False | False |  |  |
| `work_phone` | Work Phone | Work Phone | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### 📝 Other
* **Code:** `OTHER_LOGENTRY`
* **Generated code prefix:** `OTHERLOG`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'LOGBOOK_COLLECTION', 'color': '#788c96', 'icon': '📝', 'type': 'OTHER_LOGENTRY'}`

#### Section: GeneralInfo

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `valid_from` | Valid From | Valid From | VARCHAR | False | False | False |  |  |
| `ilog_logbook` | ILOG_LOGBOOK | This is the iLog logbook entry identifier. | BOOLEAN | False | False | False |  |  |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `document` | Document | Document | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### PBN Stage
* **Code:** `PBN_STAGE`
* **Generated code prefix:** `PBNS`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `target_temperature_k` | Target Temperature [K] | Target Temperature [K] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### PBN Stage Settings
* **Code:** `PBN_STAGE_SETTINGS`
* **Generated code prefix:** `PBST`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| PBN_STAGE | 1 | 1 |

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `target_temperature_k` | Target Temperature [K] | Target Temperature [K] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Person
* **Code:** `PERSON`
* **Generated code prefix:** `PERS`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `username` | Username | Username | VARCHAR | False | False | False |  |  |
| `email` | Email | Email | VARCHAR | False | False | False |  |  |
| `work_phone` | Work Phone | Work Phone | VARCHAR | False | False | False |  |  |
| `work_status` | Work Status | Work Status | CONTROLLEDVOCABULARY (WORKSTATUSENUM) | False | False | False |  |  |
| `office` | Office | Office | OBJECT (ROOM) | False | False | False |  |  |
| `job_title` | Job Title | Job Title | VARCHAR | False | False | False |  |  |
| `affiliations` | Affiliation(s) | Affiliation(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |
| `nanotech_surfaces_subgroup` | nanotech@surfaces subgroup | nanotech@surfaces subgroup | CONTROLLEDVOCABULARY (NANOTECHSURFACESSUBGROUPENUM) | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Pipette
* **Code:** `PIPETTE`
* **Generated code prefix:** `PIPT`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `volume_ml` | Volume [ml] | Volume [ml] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Pipette Settings
* **Code:** `PIPETTE_SETTINGS`
* **Generated code prefix:** `PPTS`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `volume_ml` | Volume [ml] | Volume [ml] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Plasma Cleaner
* **Code:** `PLASMA_CLEANER`
* **Generated code prefix:** `PLCL`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ORGANISATION, GROUP'}` |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `gas` | Gas | Gas | VARCHAR | False | False | False |  |  |
| `power_w` | Power [W] | Power [W] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Plasma Cleaner Settings
* **Code:** `PLASMA_CLEANER_SETTINGS`
* **Generated code prefix:** `PCST`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `gas` | Gas | Gas | VARCHAR | False | False | False |  |  |
| `power_w` | Power [W] | Power [W] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Preparation
* **Code:** `PREPARATION`
* **Generated code prefix:** `PREP`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Process
* **Code:** `PROCESS`
* **Generated code prefix:** `PROC`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `short_name` | Short name | Short name | VARCHAR | False | False | False |  |  |
| `process_steps` | Process steps | Process steps | OBJECT (PROCESS_STEP) | False | True | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Process Step
* **Code:** `PROCESS_STEP`
* **Generated code prefix:** `PRST`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| PREPARATION | 1 | 1 |
| SAMPLE | 1 | - |
| INSTRUMENT | 0 | - |
| INSTRUMENT.STM | 0 | - |
| ROOM | 0 | 1 |

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `actions` | Actions | Actions | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'ACTION, ANNEALING, COOLDOWN, DELAMINATION, DEPOSITION, DILUTION, DOSING, DROPCAST_COATING, ETCHING, FISHING, MECHANICAL_PRESSING, PLASMA, RINSE, SOAKING, SPIN_COATING, SPUTTERING'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### Publication
* **Code:** `PUBLICATION`
* **Generated code prefix:** `PUB`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| AUTHOR | 1 | - |
| DRAFT | 0 | - |
| GRANT | 0 | - |

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `abstract` | Abstract | Abstract | MULTILINE_VARCHAR | False | False | False |  |  |
| `year` | Year | Year | INTEGER | False | False | False |  |  |
| `dataset_url` | Dataset URL | Dataset URL | HYPERLINK | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Raw Crystal
* **Code:** `RAW_CRYSTAL`
* **Generated code prefix:** `RWCR`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `material` | Material | Material | VARCHAR | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `supplier` | Supplier | Supplier | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Result
* **Code:** `RESULT`
* **Generated code prefix:** `RESL`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| ANALYSIS | 0 | - |
| MEASUREMENT_SESSION | 0 | - |
| SPM_SIMULATION | 0 | - |

For an STM comparison, the measurement session and the selected STM simulations
are parents of the same RESULT. The RESULT belongs to the measurement's
experiment. See the historical Result simulation slot in
[`schema/openBIS_objects_schema.yaml`](../schema/openBIS_objects_schema.yaml).

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Rinse
* **Code:** `RINSE`
* **Generated code prefix:** `RINS`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'icon': '🚿', 'type': 'action'}`

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `duration` | Duration | Duration | VARCHAR | False | False | False |  |  |
| `solution` | Solution | Solution | OBJECT (SOLUTION) | False | False | False |  |  |
| `by_hand` | By Hand | By Hand | OBJECT (BY_HAND) | False | False | False |  |  |
| `by_hand_settings` | By Hand Settings | By Hand Settings | OBJECT (BY_HAND_SETTINGS) | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Room
* **Code:** `ROOM`
* **Generated code prefix:** `ROOM`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `organisation` | Organisation | Organisation | OBJECT (ORGANISATION) | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Sample
* **Code:** `SAMPLE`
* **Generated code prefix:** `SAMP`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| 2D_LAYER_MATERIAL | 0 | - |
| WAFER_SUBSTRATE | 0 | - |
| CRYSTAL | 0 | - |
| PROCESS_STEP | 0 | - |

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `object_status` | Object Status | Object Status | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Scroll Pump
* **Code:** `SCROLL_PUMP`
* **Generated code prefix:** `SCLP`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Soaking
* **Code:** `SOAKING`
* **Generated code prefix:** `SOAK`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'icon': '🛁', 'type': 'action'}`

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `duration` | Duration | Duration | VARCHAR | False | False | False |  |  |
| `solution` | Solution | Solution | OBJECT (SOLUTION) | False | False | False |  |  |
| `pipette` | Pipette | Pipette | OBJECT (PIPETTE) | False | False | False |  |  |
| `pipette_settings` | Pipette settings | Pipette settings | OBJECT (PIPETTE_SETTINGS) | False | False | False |  |  |
| `glassware` | Glassware | Glassware | OBJECT (GLASSWARE) | False | False | False |  |  |
| `glassware_settings` | Glassware settings | Glassware settings | OBJECT (GLASSWARE_SETTINGS) | False | False | False |  |  |
| `vacuum_oven` | Vacuum Oven | Vacuum Oven | OBJECT (VACUUM_OVEN) | False | False | False |  |  |
| `vacuum_oven_settings` | Vacuum Oven Settings | Vacuum Oven Settings | OBJECT (VACUUM_OVEN_SETTINGS) | False | False | False |  |  |
| `hot_plate` | Hot Plate | Hot Plate | OBJECT (HOT_PLATE) | False | False | False |  |  |
| `hot_plate_settings` | Hot Plate Settings | Hot Plate Settings | OBJECT (HOT_PLATE_SETTINGS) | False | False | False |  |  |
| `electrochemical_cell` | Electrochemical Cell | Electrochemical Cell | OBJECT (ELECTROCHEMICAL_CELL) | False | False | False |  |  |
| `electrochemical_cell_settings` | Electrochemical Cell Settings | Electrochemical Cell Settings | OBJECT (ELECTROCHEMICAL_CELL_SETTINGS) | False | False | False |  |  |
| `by_hand` | By Hand | By Hand | OBJECT (BY_HAND) | False | False | False |  |  |
| `by_hand_settings` | By Hand Settings | By Hand Settings | OBJECT (BY_HAND_SETTINGS) | False | False | False |  |  |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### Software
* **Code:** `SOFTWARE`
* **Generated code prefix:** `SOFT`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `version` | Version | Version | VARCHAR | False | False | False |  |  |
| `url` | URL | URL | HYPERLINK | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Solution
* **Code:** `SOLUTION`
* **Generated code prefix:** `SLTN`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `substances` | Substances | Substances | OBJECT (SUBSTANCE) | False | True | False |  |  |
| `solution_elements` | Solution Elements | Solution Elements | XML | False | False | False |  | `{'custom_widget': 'Spreadsheet'}` |
| `final_concentration_mol_l` | Final Concentration [mol/L] | Final Concentration [mol/L] | REAL | False | False | False |  |  |
| `final_concentration_percentage` | Final Concentration [%] | Final Concentration [%] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Spin Coater
* **Code:** `SPIN_COATER`
* **Generated code prefix:** `SPCO`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `speed_rpm` | Speed [RPM] | Speed [RPM] | REAL | False | False | False |  |  |
| `acceleration_rpm_sec` | Acceleration [RPM/sec] | Acceleration [RPM/sec] | REAL | False | False | False |  |  |
| `deceleration_rpm_sec` | Deceleration [RPM/sec] | Deceleration [RPM/sec] | REAL | False | False | False |  |  |
| `custom_acceleration` | Custom acceleration | Custom acceleration | VARCHAR | False | False | False |  |  |
| `custom_deceleration` | Custom deceleration | Custom deceleration | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Spin Coater Settings
* **Code:** `SPIN_COATER_SETTINGS`
* **Generated code prefix:** `SPCS`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `speed_rpm` | Speed [RPM] | Speed [RPM] | REAL | False | False | False |  |  |
| `acceleration_rpm_sec` | Acceleration [RPM/sec] | Acceleration [RPM/sec] | REAL | False | False | False |  |  |
| `deceleration_rpm_sec` | Deceleration [RPM/sec] | Deceleration [RPM/sec] | REAL | False | False | False |  |  |
| `custom_acceleration` | Custom acceleration | Custom acceleration | VARCHAR | False | False | False |  |  |
| `custom_deceleration` | Custom deceleration | Custom deceleration | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### SPM Controller
* **Code:** `SPM_CONTROLLER`
* **Generated code prefix:** `SPMC`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Sputter Gun
* **Code:** `SPUTTER_GUN`
* **Generated code prefix:** `SPTG`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `sputter_ion` | Ion | Ion | VARCHAR | False | False | False |  |  |
| `angle_deg` | Angle [deg] | Angle [deg] | REAL | False | False | False |  |  |
| `bias_voltage_v` | Bias voltage [V] | Bias voltage [V] | REAL | False | False | False |  |  |
| `discharge_voltage_v` | Discharge voltage [V] | Discharge voltage [V] | REAL | False | False | False |  |  |
| `discharge_current_a` | Discharge current [A] | Discharge current [A] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Sputter Gun Settings
* **Code:** `SPUTTER_GUN_SETTINGS`
* **Generated code prefix:** `SGST`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| SPUTTER_GUN | 1 | 1 |

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `sputter_ion` | Ion | Ion | VARCHAR | False | False | False |  |  |
| `angle_deg` | Angle [deg] | Angle [deg] | REAL | False | False | False |  |  |
| `bias_voltage_v` | Bias voltage [V] | Bias voltage [V] | REAL | False | False | False |  |  |
| `discharge_voltage_v` | Discharge voltage [V] | Discharge voltage [V] | REAL | False | False | False |  |  |
| `discharge_current_a` | Discharge current [A] | Discharge current [A] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Sputtering
* **Code:** `SPUTTERING`
* **Generated code prefix:** `IONB`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'icon': '🔫', 'type': 'action'}`

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `duration` | Duration | Duration | VARCHAR | False | False | False |  |  |
| `plasma_cleaner` | Plasma Cleaner | Plasma Cleaner | OBJECT (PLASMA_CLEANER) | False | False | False |  |  |
| `plasma_cleaner_settings` | Plasma Cleaner Settings | Plasma Cleaner Settings | OBJECT (PLASMA_CLEANER_SETTINGS) | False | False | False |  |  |
| `sputter_gun` | Sputter Gun | Sputter Gun | OBJECT (SPUTTER_GUN) | False | False | False |  |  |
| `sputter_gun_settings` | Sputter Gun Settings | Sputter Gun Settings | OBJECT (SPUTTER_GUN_SETTINGS) | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Stamp
* **Code:** `STAMP`
* **Generated code prefix:** `STMP`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `material` | Material | Material | VARCHAR | False | False | False |  |  |
| `sample_plate` | Sample plate | Sample plate | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `assembled_by` | Assembled by | Synthesised by | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'PERSON, GROUP'}` |
| `assembled_date` | Assembled date | Assembled date | DATE | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### STM Tip
* **Code:** `STM_TIP`
* **Generated code prefix:** `STMT`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| WIRE | 0 | - |

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |
| `fabrication_method` | Fabrication method | Fabrication method | VARCHAR | False | False | False |  |  |
| `fabrication_date` | Fabrication date | Fabrication date | DATE | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Substance
* **Code:** `SUBSTANCE`
* **Generated code prefix:** `SUBS`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| MOLECULE | 1 | - |

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `barcode` | Custom Barcode | Custom Barcode | VARCHAR | False | False | False |  |  |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `empa_number` | EMPA Number | EMPA Number | INTEGER | False | False | False |  |  |
| `batch` | Batch | Batch | VARCHAR | False | False | False |  |  |
| `vial` | Vial | Vial | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `package_opening_date` | Package opening date | Package opening date | DATE | False | False | False |  |  |
| `studied_by` | Studied by | Studied by | OBJECT (PERSON) | False | True | False |  |  |
| `supplier` | Supplier | Supplier | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |
| `synthesised_by` | Synthesised by | Synthesised by | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'PERSON, GROUP'}` |
| `supplier_own_name` | Supplier own name | Supplier own name | VARCHAR | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Chemical properties

| `evaporation_temperatures` | Evaporation temperatures | Evaporation temperatures | XML | False | False | False |  | `{'custom_widget': 'Spreadsheet'}` |
| `purity` | Purity (%) | Purity (%), e.g. 99, >99, 80-90, ~90 | VARCHAR | False | False | False |  |  |
| `concentration_percentage` | Concentration (%) | Concentration (%) | VARCHAR | False | False | False |  |  |
| `substance_type` | Substance type | Substance type | VARCHAR | False | False | False |  |  |

#### Section: Storage

| `amount_mg` | Amount [mg] | Amount [mg] | REAL | False | False | False |
| `amount_ml` | Amount [ml] | Amount [ml] | REAL | False | False | False |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `special_storage_conditions` | Special storage condition(s) | Special storage condition(s) | CONTROLLEDVOCABULARY (SPECIALSTORAGECONDITIONSENUM) | False | True | False |
| `storage_field` | Storage Field | Storage Field | VARCHAR | False | False | False |

[↑ Back to top](#openbis-data-model-documentation)

---

### Thyracont
* **Code:** `THYRACONT`
* **Generated code prefix:** `THYR`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Turbo Pump
* **Code:** `TURBO_PUMP`
* **Generated code prefix:** `TRBP`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Electronic Structure
* **Code:** `ELECTRONIC_STRUCTURE`
* **Generated code prefix:** `ELST`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*
* **Description:** Electronic structure results, analysis and preparation stages.

This category preserves complete state families and analysis tables that do not
fit a single scalar energy, band, DOS, vibrational or SPM result. The required
`ELECTRONIC_RESULT_TYPE` names the explicit subtype; it does not infer convergence
or turn orbital preparation/hardware preparation into a completed calculation.
Existing specialized categories remain authoritative where applicable.

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | True | False | False | | |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False | | |

#### Section: Results

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `electronic_result_type` | Electronic result type | Electronic result type | CONTROLLEDVOCABULARY (ELECTRONIC_RESULT_TYPE_ENUM) | True | False | False | | |
| `simulation_description` | Simulation description | Simulation description | MULTILINE_VARCHAR | True | False | False | | |
| `converged` | Converged | Converged | BOOLEAN | True | False | False | | |
| `main_result_description` | Main result description | Main result description | MULTILINE_VARCHAR | False | False | False | | |
| `main_result_value_numeric` | Main result value | Main result value | REAL | False | False | False | | |
| `main_result_unit` | Main result unit | Main result unit | VARCHAR | False | False | False | | |

#### Section: Method

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `method_family` | Method family | Method family | CONTROLLEDVOCABULARY (SIMULATION_METHOD_FAMILY_ENUM) | True | False | False | | |
| `method_modifiers` | Method modifiers | Method modifiers | CONTROLLEDVOCABULARY (SIMULATION_METHOD_MODIFIER_ENUM) | False | True | False | | |
| `method_label` | Method label | Method label | VARCHAR | False | False | False | | |
| `charge` | Charge | Charge | REAL | False | False | False | | |

#### Section: Provenance

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `executables` | Executables | Executables | OBJECT (EXECUTABLE) | False | True | False | | |
| `aiida_node` | AiiDA node | AiiDA node | OBJECT (AIIDA_NODE) | False | False | False | | |
| `aiida_source_uuid` | AiiDA source UUID | AiiDA source UUID | VARCHAR | False | False | False | | |


#### Explicit ORCA subtypes

| Stored operation | Electronic result type |
| :--- | :--- |
| `common_orbitals` | `ORBITAL_REFERENCE` |
| `casscf` | `MANY_ELECTRON_STATES` |
| `casci` | `MANY_ELECTRON_STATES` |
| `correlation` | `CORRELATION_ENERGIES` |
| `optical` | `OPTICAL_EXCITATIONS` |
| `dyson` | `DYSON_TRANSITIONS` |
| `kondo` | `KONDO_EXCHANGE` |
| `orbital_reordering` | `ORBITAL_ORDERING` |
| `orbital_catalog` | `ORBITAL_CATALOG` |
| `energy_export` | `HAMILTONIAN_EXPORT` |
| `energy_stage` | `QUANTUM_COMPUTING_STAGE` |
| `dmrg` | `MOLECULAR_DMRG` |
| `dmrg_sweeps` | `MOLECULAR_DMRG` |
| `dmrg_convergence` | `MOLECULAR_DMRG` |
| `dmrg_timeout_recovery` | `MOLECULAR_DMRG` |

Scalar energy, geometry, spatial cubes/maps and vibrational exports retain their existing categories. The internal legacy result-role key is preserved for archive/recovery identity; it is not the openBIS object classification.

### Model Hamiltonian
* **Code:** `MODEL_HAMILTONIAN`
* **Generated code prefix:** `MODH`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*
* **Description:** Model Hamiltonian calculation or saved numerical model.

The existing `MODEL` property identifies Spin Hamiltonian, Hubbard Hamiltonian,
Tight-binding Hamiltonian, Wannier Hamiltonian, or an explicitly described general
Hamiltonian. `METHOD_FAMILY` identifies the solver/approximation (ED, DMRG, TB or
MFH_TB). ED is exact diagonalization, not an unspecified method. Abstract models
need no invented atomic structure, ionic charge or total-spin quantum number.

#### Parents and provenance

Optional input atomistic/material concepts and source simulations retain their
existing relationships. `AIIDA_NODE` links the original single-root archive;
`AIIDA_SOURCE_UUID` identifies the saved result. Units and complete sector tables
remain in that archive. Displayed one-electron levels are not total energies.

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | True | False | False | | |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False | | |

#### Section: Model

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `model` | Model | Model | VARCHAR | True | False | False | | |
| `simulation_description` | Simulation description | Simulation description | MULTILINE_VARCHAR | True | False | False | | |
| `charge` | Charge | Charge | REAL | False | False | False | | |

#### Section: Method

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `method_family` | Method family | Method family | CONTROLLEDVOCABULARY (SIMULATION_METHOD_FAMILY_ENUM) | True | False | False | | |
| `method_modifiers` | Method modifiers | Method modifiers | CONTROLLEDVOCABULARY (SIMULATION_METHOD_MODIFIER_ENUM) | False | True | False | | |
| `method_label` | Method label | Method label | VARCHAR | False | False | False | | |

#### Section: Results

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `converged` | Converged | Converged | BOOLEAN | True | False | False | | |
| `main_result_description` | Main result description | Main result description | MULTILINE_VARCHAR | False | False | False | | |
| `main_result_value_numeric` | Main result value | Main result value | REAL | False | False | False | | |
| `main_result_unit` | Main result unit | Main result unit | VARCHAR | False | False | False | | |

#### Section: Provenance

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `executables` | Executables | Executables | OBJECT (EXECUTABLE) | False | True | False | | |
| `aiida_node` | AiiDA node | AiiDA node | OBJECT (AIIDA_NODE) | False | False | False | | |
| `aiida_source_uuid` | AiiDA source UUID | AiiDA source UUID | VARCHAR | False | False | False | | |



### Unclassified Simulation
* **Code:** `UNCLASSIFIED_SIMULATION`
* **Generated code prefix:** `UNSM`
* **Semantic Annotation:**
* **Metadata:**
* **Description:** Fallback for computational results without a dedicated type.

#### Parents:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| ATOMISTIC_MODEL | 0 | - |
| MOLECULE | 0 | - |
| CRYSTAL_CONCEPT | 0 | - |
| ENERGY_CALCULATION | 0 | - |
| GEOMETRY_OPTIMISATION | 0 | - |
| BAND_STRUCTURE | 0 | - |
| BAND_UNFOLDING | 0 | - |
| CHARGE_ANALYSIS | 0 | - |
| DOS | 0 | - |
| MINIMUM_ENERGY_PATH | 0 | - |
| SPM_SIMULATION | 0 | - |
| VIBRATIONAL_SPECTROSCOPY | 0 | - |
| MOLECULAR_DYNAMICS | 0 | - |
| UNCLASSIFIED_SIMULATION | 0 | - |
| MODEL_HAMILTONIAN | 0 | - |
| ELECTRONIC_STRUCTURE | 0 | - |

#### Children:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| ATOMISTIC_MODEL | 0 | - |

A structural or concept parent is required when applicable; simulation parents are optional provenance links.

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | True | False | False |  |  |
| `simulation_description` | Simulation description | Simulation description | MULTILINE_VARCHAR | True | False | False |  | `{'custom_widget': 'Word Processor'}` |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

#### Section: Results

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `converged` | Converged | Converged | BOOLEAN | True | False | False |  |  |
| `main_result_description` | Main result description | Main result description | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |
| `main_result_value_numeric` | Main result value | Main result value | REAL | False | False | False |  |  |
| `main_result_unit` | Main result unit | Main result unit | VARCHAR | False | False | False |  |  |

#### Section: Method

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `method_family` | Method family | Method family | CONTROLLEDVOCABULARY (SIMULATION_METHOD_FAMILY_ENUM) | False | False | False |  |  |
| `method_modifiers` | Method modifiers | Method modifiers | CONTROLLEDVOCABULARY (SIMULATION_METHOD_MODIFIER_ENUM) | False | True | False |  |  |
| `method_label` | Method label | Method label | VARCHAR | False | False | False |  |  |
| `charge` | Charge | Charge | REAL | False | False | False |  |  |

#### Section: Provenance

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `executables` | Executables | Executables | OBJECT (EXECUTABLE) | False | True | False |  |  |
| `aiida_node` | AiiDA node | AiiDA node | OBJECT (AIIDA_NODE) | False | False | False |  |  |
| `aiida_source_uuid` | AiiDA source UUID | AiiDA source UUID | VARCHAR | False | False | False |  |  |

### Vacuum Oven
* **Code:** `VACUUM_OVEN`
* **Generated code prefix:** `VAOV`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `target_temperature_k` | Target temperature [K] | Target temperature [K] | REAL | False | False | False |  |  |
| `pressure_mbar` | Pressure [mbar] | Pressure [mbar] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Vacuum Oven Settings
* **Code:** `VACUUM_OVEN_SETTINGS`
* **Generated code prefix:** `VAOS`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `target_temperature_k` | Target temperature [K] | Target temperature [K] | REAL | False | False | False |  |  |
| `pressure_mbar` | Pressure [mbar] | Pressure [mbar] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Valve
* **Code:** `VALVE`
* **Generated code prefix:** `VALV`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'collectionType': 'COMPONENT_COLLECTION', 'ilog': true}`

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `main_category` | Main category | Main category | CONTROLLEDVOCABULARY (COMPONENTMAINCATEGORYENUM) | False | False | False |  |  |
| `sub_category` | Sub category | Sub category | CONTROLLEDVOCABULARY (COMPONENTSUBCATEGORYENUM) | False | False | False |  |  |
| `model` | Model | Model | VARCHAR | False | False | False |  |  |
| `serial_number` | Serial number | Serial number | VARCHAR | False | False | False |  |  |
| `empa_id` | Empa ID | Empa ID | VARCHAR | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `manufacturer` | Manufacturer | Manufacturer | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

#### Section: Settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `pressure_mbar` | Pressure [mbar] | Pressure [mbar] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Valve Settings
* **Code:** `VALVE_SETTINGS`
* **Generated code prefix:** `VVST`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Parents:
| Object Type | Minimum | Maximum |
| :--- | :--- | :--- |
| VALVE | 1 | 1 |

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `pressure_mbar` | Pressure [mbar] | Pressure [mbar] | REAL | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Vibrational Spectroscopy
* **Code:** `VIBRATIONAL_SPECTROSCOPY`
* **Generated code prefix:** `VBSP`
* **Semantic Annotation:**
* **Metadata:**
* **Description:** Vibrational, phonon, IR, or Raman calculation.

#### Parents:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| ATOMISTIC_MODEL | 1 | 1 |

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | True | False | False |  |  |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

#### Section: Method

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `method_family` | Method family | Method family | CONTROLLEDVOCABULARY (SIMULATION_METHOD_FAMILY_ENUM) | True | False | False |  |  |
| `method_modifiers` | Method modifiers | Method modifiers | CONTROLLEDVOCABULARY (SIMULATION_METHOD_MODIFIER_ENUM) | False | True | False |  |  |
| `charge` | Charge | Charge | REAL | True | False | False |  |  |
| `method_label` | Method label | Method label | VARCHAR | False | False | False |  |  |
| `vibrational_mode` | Vibrational mode | Vibrational mode | CONTROLLEDVOCABULARY (VIBRATIONAL_MODE_ENUM) | True | False | False |  |  |

#### Section: Results

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `converged` | Converged | Converged | BOOLEAN | True | False | False |  |  |

#### Section: Electronic properties

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `spin_multiplicity` | Spin multiplicity | Spin multiplicity | INTEGER | False | False | False |  |  |
| `total_magnetization_bohr_magneton` | Total magnetization (Bohr magneton) | Total magnetization (Bohr magneton) | REAL | False | False | False |  |  |
| `absolute_magnetization_bohr_magneton` | Absolute magnetization (Bohr magneton) | Absolute magnetization (Bohr magneton) | REAL | False | False | False |  |  |

#### Section: Provenance

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `executables` | Executables | Executables | OBJECT (EXECUTABLE) | False | True | False |  |  |
| `aiida_node` | AiiDA node | AiiDA node | OBJECT (AIIDA_NODE) | False | False | False |  |  |
| `aiida_source_uuid` | AiiDA source UUID | AiiDA source UUID | VARCHAR | False | False | False |  |  |

### Wafer
* **Code:** `WAFER`
* **Generated code prefix:** `WAFR`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `face` | Face | Face | VARCHAR | False | False | False |  |  |
| `material` | Material | Material | VARCHAR | False | False | False |  |  |
| `sample_plate` | Sample plate | Sample plate | VARCHAR | False | False | False |  |  |
| `diameter_mm` | Diameter [mm] | Diameter [mm] | REAL | False | False | False |  |  |
| `diameter_inch` | Diameter [inch] | Diameter [inch] | REAL | False | False | False |  |  |
| `height_mm` | Height [mm] | Height [mm] | REAL | False | False | False |  |  |
| `width_mm` | Width [mm] | Width [mm] | REAL | False | False | False |  |  |
| `thickness_mm` | Thickness [mm] | Thickness [mm] | REAL | False | False | False |  |  |
| `shape` | Shape | Shape | CONTROLLEDVOCABULARY (SHAPE_ENUM) | False | False | False |  |  |
| `special_storage_conditions` | Special storage condition(s) | Special storage condition(s) | CONTROLLEDVOCABULARY (SPECIALSTORAGECONDITIONSENUM) | False | True | False |  |  |
| `package_opening_date` | Package opening date | Package opening date | DATE | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `supplier` | Supplier | Supplier | OBJECT (All) | False | False | False |  |  |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `synthesised_by` | Synthesised by | Synthesised by | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'PERSON, GROUP'}` |
| `supplier_own_name` | Supplier own name | Supplier own name | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Wafer Substrate
* **Code:** `WAFER_SUBSTRATE`
* **Generated code prefix:** `WFSB`
* **Semantic Annotation:** *(None)*
* **Metadata:** `{'type': 'slab'}`

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `face` | Face | Face | VARCHAR | False | False | False |  |  |
| `material` | Material | Material | VARCHAR | False | False | False |  |  |
| `material_coating` | Material coating | Material coating | XML | False | False | False |  | `{'custom_widget': 'Spreadsheet'}` |
| `sample_plate` | Sample plate | Sample plate | VARCHAR | False | False | False |  |  |
| `diameter_mm` | Diameter [mm] | Diameter [mm] | REAL | False | False | False |  |  |
| `height_mm` | Height [mm] | Height [mm] | REAL | False | False | False |  |  |
| `width_mm` | Width [mm] | Width [mm] | REAL | False | False | False |  |  |
| `thickness_mm` | Thickness [mm] | Thickness [mm] | REAL | False | False | False |  |  |
| `shape` | Shape | Shape | CONTROLLEDVOCABULARY (SHAPE_ENUM) | False | False | False |  |  |
| `special_storage_conditions` | Special storage condition(s) | Special storage condition(s) | CONTROLLEDVOCABULARY (SPECIALSTORAGECONDITIONSENUM) | False | True | False |  |  |
| `package_opening_date` | Package opening date | Package opening date | DATE | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `supplier` | Supplier | Supplier | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `synthesised_by` | Synthesised by | Synthesised by | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'PERSON, GROUP'}` |
| `supplier_own_name` | Supplier own name | Supplier own name | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Wire
* **Code:** `WIRE`
* **Generated code prefix:** `WIRE`
* **Semantic Annotation:** *(None)*
* **Metadata:** *(None)*

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |
| `material` | Material | Material | VARCHAR | False | False | False |  |  |
| `purity` | Purity (%) | Purity (%), e.g. 99, >99, 80-90, ~90 | VARCHAR | False | False | False |  |  |
| `diameter_mm` | Diameter [mm] | Diameter [mm] | REAL | False | False | False |  |  |
| `shape` | Shape | Shape | CONTROLLEDVOCABULARY (SHAPE_ENUM) | False | False | False |  |  |
| `special_storage_conditions` | Special storage condition(s) | Special storage condition(s) | CONTROLLEDVOCABULARY (SPECIALSTORAGECONDITIONSENUM) | False | True | False |  |  |
| `package_opening_date` | Package opening date | Package opening date | DATE | False | False | False |  |  |
| `object_status` | Object type | Object type | CONTROLLEDVOCABULARY (OBJECTSTATUSENUM) | False | False | False |  |  |
| `supplier` | Supplier | Supplier | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'GROUP, ORGANISATION'}` |
| `receive_date` | Receive date | Receive date | DATE | False | False | False |  |  |
| `location` | Location | Location | OBJECT (All) | False | False | False |  | `{'object_subtypes': 'ROOM, INSTRUMENT, INSTRUMENT.STM, ORGANISATION'}` |
| `synthesised_by` | Synthesised by | Synthesised by | OBJECT (All) | False | True | False |  | `{'object_subtypes': 'PERSON, GROUP'}` |
| `supplier_own_name` | Supplier own name | Supplier own name | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | VARCHAR | False | False | False |  |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Charge Analysis
* **Code:** `CHARGE_ANALYSIS`
* **Generated code prefix:** `CHARGE`
* **Semantic Annotation:**
* **Metadata:**
* **Description:** Atomic, orbital, fragment, or spatial charge analysis.

#### Parents:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| ATOMISTIC_MODEL | 1 | 1 |
| ENERGY_CALCULATION | 0 | 1 |
| GEOMETRY_OPTIMISATION | 0 | 1 |

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | True | False | False |  |  |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

#### Section: Method

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `method_family` | Method family | Method family | CONTROLLEDVOCABULARY (SIMULATION_METHOD_FAMILY_ENUM) | True | False | False |  |  |
| `method_modifiers` | Method modifiers | Method modifiers | CONTROLLEDVOCABULARY (SIMULATION_METHOD_MODIFIER_ENUM) | False | True | False |  |  |
| `charge` | Charge | Charge | REAL | True | False | False |  |  |
| `method_label` | Method label | Method label | VARCHAR | False | False | False |  |  |
| `charge_analysis_method` | Charge analysis method | Charge analysis method | VARCHAR | True | False | False |  |  |

#### Section: Results

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `converged` | Converged | Converged | BOOLEAN | True | False | False |  |  |

#### Section: Electronic properties

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `fermi_energy_ev` | Fermi energy (eV) | Fermi energy (eV) | ARRAY_REAL | False | False | False |  |  |
| `electronic_gap_ev` | Electronic gap (eV) | Electronic gap (eV) | ARRAY_REAL | False | False | False |  |  |
| `spin_multiplicity` | Spin multiplicity | Spin multiplicity | INTEGER | False | False | False |  |  |
| `total_magnetization_bohr_magneton` | Total magnetization (Bohr magneton) | Total magnetization (Bohr magneton) | REAL | False | False | False |  |  |
| `absolute_magnetization_bohr_magneton` | Absolute magnetization (Bohr magneton) | Absolute magnetization (Bohr magneton) | REAL | False | False | False |  |  |

#### Section: Provenance

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `executables` | Executables | Executables | OBJECT (EXECUTABLE) | False | True | False |  |  |
| `aiida_node` | AiiDA node | AiiDA node | OBJECT (AIIDA_NODE) | False | False | False |  |  |
| `aiida_source_uuid` | AiiDA source UUID | AiiDA source UUID | VARCHAR | False | False | False |  |  |

### Band Unfolding
* **Code:** `BAND_UNFOLDING`
* **Generated code prefix:** `UNFD`
* **Semantic Annotation:**
* **Metadata:**
* **Description:** Electronic band unfolding from a supercell to a primitive-cell path.

#### Parents:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| ATOMISTIC_MODEL | 1 | 1 |

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | True | False | False |  |  |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

#### Section: Method

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `method_family` | Method family | Method family | CONTROLLEDVOCABULARY (SIMULATION_METHOD_FAMILY_ENUM) | True | False | False |  |  |
| `method_modifiers` | Method modifiers | Method modifiers | CONTROLLEDVOCABULARY (SIMULATION_METHOD_MODIFIER_ENUM) | False | True | False |  |  |
| `charge` | Charge | Charge | REAL | True | False | False |  |  |
| `method_label` | Method label | Method label | VARCHAR | False | False | False |  |  |
| `unfolding_implementation` | Unfolding implementation | Unfolding implementation | CONTROLLEDVOCABULARY (UNFOLDING_IMPLEMENTATION_ENUM) | True | False | False |  |  |

#### Section: Unfolding settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `supercell_matrix` | Supercell matrix | Supercell matrix | MULTILINE_VARCHAR | True | False | False |  | `{'custom_widget': 'Word Processor'}` |
| `k_path` | k-path | k-path | VARCHAR | True | False | False |  |  |

#### Section: Results

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `converged` | Converged | Converged | BOOLEAN | True | False | False |  |  |
| `energy_min_ev` | Minimum energy (eV) | Minimum energy (eV) | REAL | False | False | False |  |  |
| `energy_max_ev` | Maximum energy (eV) | Maximum energy (eV) | REAL | False | False | False |  |  |
| `projection_description` | Projection description | Projection description | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

#### Section: Electronic properties

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `fermi_energy_ev` | Fermi energy (eV) | Fermi energy (eV) | ARRAY_REAL | False | False | False |  |  |
| `spin_multiplicity` | Spin multiplicity | Spin multiplicity | INTEGER | False | False | False |  |  |
| `total_magnetization_bohr_magneton` | Total magnetization (Bohr magneton) | Total magnetization (Bohr magneton) | REAL | False | False | False |  |  |
| `absolute_magnetization_bohr_magneton` | Absolute magnetization (Bohr magneton) | Absolute magnetization (Bohr magneton) | REAL | False | False | False |  |  |

#### Section: Provenance

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `executables` | Executables | Executables | OBJECT (EXECUTABLE) | False | True | False |  |  |
| `aiida_node` | AiiDA node | AiiDA node | OBJECT (AIIDA_NODE) | False | False | False |  |  |
| `aiida_source_uuid` | AiiDA source UUID | AiiDA source UUID | VARCHAR | False | False | False |  |  |

### ORCA molecular results and stored-file boundary

An app hands its geometry/SCF workflow UUID to the common export interface.
The interface reviews and exports the whole entry: connected completed analyses
at the exact final geometry, including independently submitted ORCA workflows.
Preview, publication and retry inspection share the same scope. A new optimized
geometry starts another entry. A changed result set requires refreshing the
review before publication. Experiment/molecule selections apply to the whole
entry. Each main workflow retains its own single-root archive and scalar
`WFMS_UUID`; this aggregation creates no synthetic AiiDA parent or new schema.

ORCA uses the existing scientific types, independently of its executable:

| Result | Object type | Notes |
| --- | --- | --- |
| Optimized geometry | `GEOMETRY_OPTIMISATION` | Input and final `ATOMISTIC_MODEL`; constraints and total energy |
| Fixed-geometry SCF | `ENERGY_CALCULATION` | Stored total energy in Hartree; charge and multiplicity |
| RI-MP2 | `ENERGY_CALCULATION` | `METHOD_FAMILY=OTHER`, explicit RI-MP2 label; HF reference, correction and total remain in the archive |
| SC/FIC/DLPNO-NEVPT2 and CASPT2 | `ELECTRONIC_STRUCTURE` | `METHOD_FAMILY=CAS`; complete reference/correction/total state table, frozen-core model and checks remain together |
| SCF projected orbital DOS | `DOS` | `PDOS=true`; symmetric Löwdin weights; alpha/beta channels remain distinct |
| TDA/full-TDDFT optical states and native NTO analysis | `ELECTRONIC_STRUCTURE` | `METHOD_FAMILY=DFT`; all excitation energies, length-gauge strengths, approximate UKS spin labels and unmodified NTO weights remain together |
| NTO hole/particle cubes | `SPM_SIMULATION` | `SPM_MODE=ORBITALS`; NTO kind, state/pair identity and stored reduced cubes; remote full files stay external |
| Harmonic IR/Raman | `VIBRATIONAL_SPECTROSCOPY` | Modes, Hessian and intensities remain in the archive |
| SCF/QRO/UNO/CASSCF, Dyson or Kondo cubes and spatial maps | `SPM_SIMULATION` | `SPM_MODE=ORBITALS`; orbital kind in method label/comments and immutable source manifests |
| QRO/UNO reference, verified CASSCF reference/state table, complete CASCI state table, Dyson transitions or Kondo exchange matrix | `ELECTRONIC_STRUCTURE` | Explicit result-kind label; structured data remain intact in the archive |

One optical calculation remains one reviewed result, including dark states and
all requested spin families. NTO weights are response-pseudodensity eigenvalues,
not occupations or necessarily probabilities; full-TDDFT weights can exceed one.
NTO cubes form a separate SPM result with immutable state/pair provenance.
Neither optical states nor NTOs are substituted for CASCI/Dyson/Kondo vectors.

One multiroot CASCI or CASSCF calculation is one reviewed result, retaining every
root. It is not reduced to a scalar ground-state energy. CASSCF exports retain
the optimization mode, normalized state weights, optimized-reference UUID and
saved-orbital readback result. State averaging keeps distinct spin-labelled
states; its weights are not spectral intensities. CASSCF cubes use the CAS
method family. UNO/CASSCF natural occupations do not define an energy DOS; QRO
energy labels are not recast as Kohn–Sham eigenvalues. Dyson
and Kondo orbital/map results belong to SPM, while their state/transition/exchange
sources retain separate provenance. `ELECTRONIC_STRUCTURE` has no assigned
spin-multiplicity property: its spin context stays in its comments and archive.

The export boundary is the AiiDA database and repository for the selected process
and established provenance blocks. Archives include stored retrieved files,
compact arrays, reduced cubes and any wavefunctions already preserved there.
Remote/stashed files are represented by their provenance records only. Export
never opens a remote transport, retrieves an additional file, computes a cube,
submits a job or changes a file-retention policy. External content remains an
external dependency after import; an archive is not a guarantee that a remote
wavefunction can be recovered on another machine.

No new object/property/vocabulary definition or server migration is introduced
by this adapter. Future searchable active-space, state-manifold or transition
metadata require a separate reviewed schema change, synchronized across this
normative document, `simulation_object_types.md`, Python/LinkML models and the
provisioner. XPS/research workflows without an adapter remain unsupported.

The whole-entry export creates or reuses the related records together. For a
complete ORCA analysis workspace, import its source geometry, orbital reference
and state records together with the orbital/map records.
Each main workflow keeps a separate single-root archive; selecting only the
last map does not implicitly import every earlier calculation. Shared AiiDA
UUIDs reconnect the records when their archives are imported together.

Local regression checks cover ORCA mappings, the common review, archive scope,
duplicate handling and interrupted-export recovery. They do not establish
a live-server upload/import round trip. That remains a separate acceptance
gate with an approved destination and the matching shared-exporter revision.
The CASSCF/correlation implementation and native-pilot limits are recorded in
[the ORCA stage validation guide](https://github.com/nanotech-empa/aiidalab-orca/blob/main/docs/release-readiness.md).

### Molecular Dynamics
* **Code:** `MOLECULAR_DYNAMICS`
* **Generated code prefix:** `MD`
* **Semantic Annotation:**
* **Metadata:**
* **Description:** Molecular-dynamics simulation.

#### Parents:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| ATOMISTIC_MODEL | 1 | 1 |
| GEOMETRY_OPTIMISATION | 0 | 1 |

#### Children:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| ATOMISTIC_MODEL | 0 | 1 |

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | True | False | False |  |  |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

#### Section: Method

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `method_family` | Method family | Method family | CONTROLLEDVOCABULARY (SIMULATION_METHOD_FAMILY_ENUM) | True | False | False |  |  |
| `method_modifiers` | Method modifiers | Method modifiers | CONTROLLEDVOCABULARY (SIMULATION_METHOD_MODIFIER_ENUM) | False | True | False |  |  |
| `charge` | Charge | Charge | REAL | True | False | False |  |  |
| `method_label` | Method label | Method label | VARCHAR | False | False | False |  |  |

#### Section: Simulation settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `time_step_fs` | Time step (fs) | Time step (fs) | REAL | True | False | False |  |  |
| `total_time_fs` | Total time (fs) | Total time (fs) | REAL | True | False | False |  |  |
| `ensemble` | Ensemble | Ensemble | CONTROLLEDVOCABULARY (MD_ENSEMBLE_ENUM) | False | False | False |  |  |
| `temperature_k` | Temperature (K) | Temperature (K) | REAL | False | False | False |  |  |
| `pressure_bar` | Pressure (bar) | Pressure (bar) | REAL | False | False | False |  |  |
| `thermostat` | Thermostat | Thermostat | VARCHAR | False | False | False |  |  |
| `barostat` | Barostat | Barostat | VARCHAR | False | False | False |  |  |

#### Section: Results

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `completed` | Completed | Completed | BOOLEAN | True | False | False |  |  |

#### Section: Electronic properties

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `spin_multiplicity` | Spin multiplicity | Spin multiplicity | INTEGER | False | False | False |  |  |
| `total_magnetization_bohr_magneton` | Total magnetization (Bohr magneton) | Total magnetization (Bohr magneton) | REAL | False | False | False |  |  |
| `absolute_magnetization_bohr_magneton` | Absolute magnetization (Bohr magneton) | Absolute magnetization (Bohr magneton) | REAL | False | False | False |  |  |

#### Section: Provenance

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `executables` | Executables | Executables | OBJECT (EXECUTABLE) | False | True | False |  |  |
| `aiida_node` | AiiDA node | AiiDA node | OBJECT (AIIDA_NODE) | False | False | False |  |  |
| `aiida_source_uuid` | AiiDA source UUID | AiiDA source UUID | VARCHAR | False | False | False |  |  |

### SPM Simulation
* **Code:** `SPM_SIMULATION`
* **Generated code prefix:** `SPMS`
* **Semantic Annotation:**
* **Metadata:**
* **Description:** Scanning-probe-microscopy simulation.

For a new SPM export, AiiDAlab sets `default_object_view` to
`IMAGING_GALLERY_VIEW`. An experiment created from the same export form uses
`default_collection_view = IMAGING_GALLERY_VIEW`.

#### Parents:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| ATOMISTIC_MODEL | 1 | 1 |
| ENERGY_CALCULATION | 0 | 1 |

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | True | False | False |  |  |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |
| `default_object_view` | Default Object View | Default Object View | CONTROLLEDVOCABULARY (DEFAULT_OBJECT_VIEWS) | False | False | False |  |  |

#### Section: Method

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `method_family` | Method family | Method family | CONTROLLEDVOCABULARY (SIMULATION_METHOD_FAMILY_ENUM) | True | False | False |  |  |
| `method_modifiers` | Method modifiers | Method modifiers | CONTROLLEDVOCABULARY (SIMULATION_METHOD_MODIFIER_ENUM) | False | True | False |  |  |
| `charge` | Charge | Charge | REAL | True | False | False |  |  |
| `method_label` | Method label | Method label | VARCHAR | False | False | False |  |  |
| `spm_mode` | SPM modes | SPM modes | CONTROLLEDVOCABULARY (SPM_MODE_ENUM) | True | True | False |  |  |

#### Section: Results

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `converged` | Converged | Converged | BOOLEAN | True | False | False |  |  |

#### Section: Simulation settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `bias_voltages_v` | Bias voltages (V) | Bias voltages (V) | ARRAY_REAL | False | False | False |  |  |
| `heights_angstrom` | Heights (angstrom) | Heights (angstrom) | ARRAY_REAL | False | False | False |  |  |
| `isovalues_au` | Isovalues (a.u.) | Isovalues (a.u.) | ARRAY_REAL | False | False | False |  |  |
| `p_tip_ratios` | p-tip ratios | p-tip ratios | ARRAY_REAL | False | False | False |  |  |
| `tip_model` | Tip model | Tip model | VARCHAR | False | False | False |  |  |
| `scan_area_angstrom2` | Scan area (angstrom^2) | Scan area (angstrom^2) | REAL | False | False | False |  |  |
| `image_modes` | Image modes | Image modes | CONTROLLEDVOCABULARY (SPM_IMAGE_MODE_ENUM) | False | True | False |  |  |

#### Section: Orbital settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `orbital_energies_ev` | Orbital energies (eV) | Orbital energies (eV) | ARRAY_REAL | False | False | False |  |  |

#### Section: AFM settings

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `afm_amplitude_angstrom` | AFM amplitude (angstrom) | AFM amplitude (angstrom) | REAL | False | False | False |  |  |
| `afm_probe_type` | AFM probe type | AFM probe type | VARCHAR | False | False | False |  |  |
| `afm_tip_charge_e` | AFM tip charge (e) | AFM tip charge (e) | REAL | False | False | False |  |  |
| `afm_scan_z_min_angstrom` | AFM scan z minimum (angstrom) | AFM scan z minimum (angstrom) | REAL | False | False | False |  |  |
| `afm_scan_z_max_angstrom` | AFM scan z maximum (angstrom) | AFM scan z maximum (angstrom) | REAL | False | False | False |  |  |
| `afm_scan_z_step_angstrom` | AFM scan z step (angstrom) | AFM scan z step (angstrom) | REAL | False | False | False |  |  |

#### Section: Electronic properties

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `spin_multiplicity` | Spin multiplicity | Spin multiplicity | INTEGER | False | False | False |  |  |
| `total_magnetization_bohr_magneton` | Total magnetization (Bohr magneton) | Total magnetization (Bohr magneton) | REAL | False | False | False |  |  |
| `absolute_magnetization_bohr_magneton` | Absolute magnetization (Bohr magneton) | Absolute magnetization (Bohr magneton) | REAL | False | False | False |  |  |

#### Section: Provenance

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `executables` | Executables | Executables | OBJECT (EXECUTABLE) | False | True | False |  |  |
| `aiida_node` | AiiDA node | AiiDA node | OBJECT (AIIDA_NODE) | False | False | False |  |  |
| `aiida_source_uuid` | AiiDA source UUID | AiiDA source UUID | VARCHAR | False | False | False |  |  |

### Energy Calculation
* **Code:** `ENERGY_CALCULATION`
* **Generated code prefix:** `ENERGY`
* **Semantic Annotation:**
* **Metadata:**
* **Description:** Fixed-geometry energy calculation.

#### Parents:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| ATOMISTIC_MODEL | 0 | - |
| MOLECULE | 0 | - |
| CRYSTAL_CONCEPT | 0 | - |

At least one `ATOMISTIC_MODEL`, `MOLECULE`, or `CRYSTAL_CONCEPT` parent is required.

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | True | False | False |  |  |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

#### Section: Method

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `method_family` | Method family | Method family | CONTROLLEDVOCABULARY (SIMULATION_METHOD_FAMILY_ENUM) | True | False | False |  |  |
| `method_modifiers` | Method modifiers | Method modifiers | CONTROLLEDVOCABULARY (SIMULATION_METHOD_MODIFIER_ENUM) | False | True | False |  |  |
| `charge` | Charge | Charge | REAL | True | False | False |  |  |
| `method_label` | Method label | Method label | VARCHAR | False | False | False |  |  |

#### Section: Results

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `total_energy_hartree` | Total energy (Hartree) | Total energy (Hartree) | REAL | True | False | False |  |  |
| `converged` | Converged | Converged | BOOLEAN | True | False | False |  |  |

#### Section: Electronic properties

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `fermi_energy_ev` | Fermi energy (eV) | Fermi energy (eV) | ARRAY_REAL | False | False | False |  |  |
| `electronic_gap_ev` | Electronic gap (eV) | Electronic gap (eV) | ARRAY_REAL | False | False | False |  |  |
| `spin_multiplicity` | Spin multiplicity | Spin multiplicity | INTEGER | False | False | False |  |  |
| `total_magnetization_bohr_magneton` | Total magnetization (Bohr magneton) | Total magnetization (Bohr magneton) | REAL | False | False | False |  |  |
| `absolute_magnetization_bohr_magneton` | Absolute magnetization (Bohr magneton) | Absolute magnetization (Bohr magneton) | REAL | False | False | False |  |  |

#### Section: Provenance

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `executables` | Executables | Executables | OBJECT (EXECUTABLE) | False | True | False |  |  |
| `aiida_node` | AiiDA node | AiiDA node | OBJECT (AIIDA_NODE) | False | False | False |  |  |
| `aiida_source_uuid` | AiiDA source UUID | AiiDA source UUID | VARCHAR | False | False | False |  |  |

### DOS
* **Code:** `DOS`
* **Generated code prefix:** `DOS`
* **Semantic Annotation:**
* **Metadata:**
* **Description:** Electronic density-of-states calculation.

#### Parents:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| ATOMISTIC_MODEL | 0 | - |
| MOLECULE | 0 | - |
| CRYSTAL_CONCEPT | 0 | - |
| ENERGY_CALCULATION | 0 | 1 |

At least one `ATOMISTIC_MODEL`, `MOLECULE`, or `CRYSTAL_CONCEPT` parent is required.

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | True | False | False |  |  |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

#### Section: Method

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `method_family` | Method family | Method family | CONTROLLEDVOCABULARY (SIMULATION_METHOD_FAMILY_ENUM) | True | False | False |  |  |
| `method_modifiers` | Method modifiers | Method modifiers | CONTROLLEDVOCABULARY (SIMULATION_METHOD_MODIFIER_ENUM) | False | True | False |  |  |
| `charge` | Charge | Charge | REAL | True | False | False |  |  |
| `method_label` | Method label | Method label | VARCHAR | False | False | False |  |  |

#### Section: Results

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `pdos` | Projected density of states | Projected density of states | BOOLEAN | True | False | False |  |  |
| `projection_description` | Projection description | Projection description | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |
| `converged` | Converged | Converged | BOOLEAN | True | False | False |  |  |
| `energy_min_ev` | Minimum energy (eV) | Minimum energy (eV) | REAL | False | False | False |  |  |
| `energy_max_ev` | Maximum energy (eV) | Maximum energy (eV) | REAL | False | False | False |  |  |

#### Section: Electronic properties

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `fermi_energy_ev` | Fermi energy (eV) | Fermi energy (eV) | ARRAY_REAL | False | False | False |  |  |
| `electronic_gap_ev` | Electronic gap (eV) | Electronic gap (eV) | ARRAY_REAL | False | False | False |  |  |
| `spin_multiplicity` | Spin multiplicity | Spin multiplicity | INTEGER | False | False | False |  |  |
| `total_magnetization_bohr_magneton` | Total magnetization (Bohr magneton) | Total magnetization (Bohr magneton) | REAL | False | False | False |  |  |
| `absolute_magnetization_bohr_magneton` | Absolute magnetization (Bohr magneton) | Absolute magnetization (Bohr magneton) | REAL | False | False | False |  |  |

#### Section: Provenance

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `executables` | Executables | Executables | OBJECT (EXECUTABLE) | False | True | False |  |  |
| `aiida_node` | AiiDA node | AiiDA node | OBJECT (AIIDA_NODE) | False | False | False |  |  |
| `aiida_source_uuid` | AiiDA source UUID | AiiDA source UUID | VARCHAR | False | False | False |  |  |

### Minimum Energy Path
* **Code:** `MINIMUM_ENERGY_PATH`
* **Generated code prefix:** `MEP`
* **Semantic Annotation:**
* **Metadata:**
* **Description:** Minimum-energy path from NEB, a replica chain, or another specified method.

#### Parents:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| ATOMISTIC_MODEL | 2 | 2 |
| MINIMUM_ENERGY_PATH | 0 | 1 |

#### Children:

| Object Type | Minimum | Maximum |
| :--- | :---: | :---: |
| MINIMUM_ENERGY_PATH | 0 | - |

The two required `ATOMISTIC_MODEL` parents are the initial and final structures.

#### Section: General information

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | True | False | False |  |  |
| `reaction_coordinate_description` | Reaction coordinate description | Reaction coordinate description | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

#### Section: Method

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `method_family` | Method family | Method family | CONTROLLEDVOCABULARY (SIMULATION_METHOD_FAMILY_ENUM) | True | False | False |  |  |
| `method_modifiers` | Method modifiers | Method modifiers | CONTROLLEDVOCABULARY (SIMULATION_METHOD_MODIFIER_ENUM) | False | True | False |  |  |
| `charge` | Charge | Charge | REAL | True | False | False |  |  |
| `method_label` | Method label | Method label | VARCHAR | False | False | False |  |  |
| `mep_method` | MEP method | MEP method | CONTROLLEDVOCABULARY (MEP_METHOD_ENUM) | True | False | False |  |  |
| `neb_variant` | NEB variant | NEB variant | CONTROLLEDVOCABULARY (NEB_VARIANT_ENUM) | False | False | False |  |  |
| `other_method_description` | Other MEP method description | Other MEP method description | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

#### Section: Results

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `relative_energies_ev` | Relative energies (eV) | Relative energies (eV) | ARRAY_REAL | True | False | False |  |  |
| `forward_barrier_ev` | Forward barrier (eV) | Forward barrier (eV) | REAL | True | False | False |  |  |
| `backward_barrier_ev` | Backward barrier (eV) | Backward barrier (eV) | REAL | True | False | False |  |  |
| `converged` | Converged | Converged | BOOLEAN | True | False | False |  |  |
| `number_of_images` | Number of images | Number of images | INTEGER | True | False | False |  |  |

#### Section: Path definition

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `collective_variables` | Collective variables | Collective variables | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |
| `constraints_description` | Constraints description | Constraints description | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

#### Section: Electronic properties

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `spin_multiplicity` | Spin multiplicity | Spin multiplicity | INTEGER | False | False | False |  |  |
| `total_magnetization_bohr_magneton` | Total magnetization (Bohr magneton) | Total magnetization (Bohr magneton) | REAL | False | False | False |  |  |
| `absolute_magnetization_bohr_magneton` | Absolute magnetization (Bohr magneton) | Absolute magnetization (Bohr magneton) | REAL | False | False | False |  |  |

#### Section: Provenance

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `executables` | Executables | Executables | OBJECT (EXECUTABLE) | False | True | False |  |  |
| `aiida_node` | AiiDA node | AiiDA node | OBJECT (AIIDA_NODE) | False | False | False |  |  |
| `aiida_source_uuid` | AiiDA source UUID | AiiDA source UUID | VARCHAR | False | False | False |  |  |

### Stored model and additional ORCA results

The following exports reuse existing types and vocabulary terms. No new object
type is introduced for a solver or an application.

| Stored result | Object type | Method family | Preserved content |
| --- | --- | --- | --- |
| PythTB periodic bands | `BAND_STRUCTURE` | `TB` / `MFH_TB` | Raw spin-resolved energies, k points/path, model parameters and structure |
| PythTB finite levels and selected orbitals | `MODEL_HAMILTONIAN` | `TB` / `MFH_TB` | Eigenvalues and computed complex orbital coefficients |
| PythTB mean-field site occupations | `CHARGE_ANALYSIS` | `MFH_TB` | Both spin channels, occupations, iterations and convergence diagnostics |
| PythTB Wannier model | `MODEL_HAMILTONIAN` | `TB` / `MFH_TB` | Stored full/reduced Hamiltonians, centers, spreads, coefficients and validation ZIP |
| Model Hamiltonians graph/Hubbard results | `MODEL_HAMILTONIAN` | `ED` / `DMRG` | Model, all solved sectors, energies, correlations and solver diagnostics |
| ITensor AiiDA workflows | `MODEL_HAMILTONIAN` | `DMRG` | Stored sector energies, dynamical spectra, inputs and diagnostics |
| ORCA native DMRG, sweeps and recovery | `ELECTRONIC_STRUCTURE` | `DMRG` | Complete root/attempt tables, energies and convergence diagnostics |
| ORCA orbital reordering and energy export | `ELECTRONIC_STRUCTURE` | `CAS` | Stored orbital order and labelled energy/Hamiltonian data |
| ORCA orbital catalog and energy stages | `ELECTRONIC_STRUCTURE` | `OTHER` | Saved catalogs, stage identity, sampled/full energies and hardware preparation records |

Earlier notebook-local PythTB, graph and Hubbard solvers run outside AiiDA. Preparing an export
records their existing results as immutable data under one AiiDA recording
process, explicitly labelled as such; it does not claim that AiiDA ran the solver.
Preparing the same numerical bundle again reuses its UUID. For finite PythTB,
levels and Wannier content share one Model Hamiltonian result: each source UUID has
at most one result of a given object type. Each main process retains one
`AIIDA_NODE`, one scalar `WFMS_UUID`, and one single-root archive.

Native PythTB (`aiida.calculations:empa_tb.calculate`) exports the original
CalcJob UUID, Code/computer and immutable worker/request identities, without a
replacement recording process. The common review includes only orbital/Wannier CalcJobs
whose reference-result and request inputs point to that exact model; sharing a
structure/formula is insufficient. Bands/levels and MFH occupations retain the
mapping above. Each orbital job uses MODEL_HAMILTONIAN for its selected site
coefficients (not a cube grid), with its own single-root archive and reference
to the source model. A native Wannier job exports its original UUID, frozen model
reference, localization settings/convergence, separate postprocessing fingerprint,
Hamiltonian arrays and ZIP as MODEL_HAMILTONIAN. The stored NPZ preserves original
numerical precision independently of AiiDA's attribute-float normalization.
Stored unconverged exit302 remains CONVERGED=false. Effective
model geometry/PBC is recorded separately from the original StructureData input;
no new geometry node or retroactive link is invented during export. No scientific
solver, remote/stash fetch, schema migration or server publication runs on prepare.

Native bands and MFH charge analyses share the atomistic model of the effective
worker input. When an original StructureData matches, its UUID identifies the
model. For an uploaded geometry or changed periodicity, the model stores the
exact geometry as ASE JSON and identifies the input Dict UUID in its comments.
The original single-root archive contains that Dict and its link to the CalcJob.
The model's StructureData UUID field stays empty for this file-backed case.
Re-export reuses the archive and model and repairs missing result-to-model links.

`BAND_GAP_EV` is optional: sampled bands do not necessarily establish a global
gap, and absence is not zero. Neutral PythTB charge refers to its half-filled
pi-electron model. One-electron levels and the mean-field energy proxy are not
ab-initio total energies. Spin-model energies/frequencies are in meV; Hubbard
and PythTB energies are in eV; native ORCA DMRG energies are in Hartree. Stored
metadata retains these units without inappropriate conversion to a total energy.

Abstract spin/Hubbard graphs do not create fabricated `ATOMISTIC_MODEL` objects,
ionic charge or total-spin assignments. ED ground-manifold averages, fixed Sz
sectors and individual DMRG candidates keep their distinct meanings. Workflow
completion is not a convergence certificate: unestablished or failed convergence
uses `CONVERGED=false` with diagnostics in the archive. Finished ORCA DMRG exit
311 can be exported as an explicitly unconverged partial result; other failed or
running processes are not made exportable.

Only already stored arrays, files and selected computed orbitals are exported.
Remote/stash files and local checkpoint directories remain references. Export
never launches a solver or retrieves missing artifacts. The common review,
executable mapping, duplicate check, preview and recovery controls apply.

The Python simulation definitions are `src/simulation_schema.py`; their generated
LinkML view is `schema/simulation_objects_schema.yaml`. The older laboratory
catalogs `schema/openbis_objects.py` and `schema/openBIS_objects_schema.yaml`
retain historical simulation classes and must not provision modern simulation
objects. Laboratory definitions in those catalogs remain separate.

### Model preview and classification (November 2026)

Spin/Hubbard previews show the saved graph and available energy levels, with
original site labels, spin sizes, drawing coordinates and energy units. They do
not solve the model again. ITensor chain previews use stored graph/chain inputs;
missing data are explicitly reported. Preview selection/upload remains available
in the common export review. Existing published archives are never replaced.

Automatic PythTB and Model Hamiltonians exports do not use Unclassified.
Periodic electronic bands and mean-field charge results retain BAND_STRUCTURE
and CHARGE_ANALYSIS respectively. ORCA state families, optical/Dyson spectra, Kondo exchange and preparation/quantum stages use ELECTRONIC_STRUCTURE with explicit subtypes. Supported automatic exporters never choose Unclassified; manual arbitrary archives retain the explicit Unclassified option. Do not silently relabel old published objects or
create a second result merely because its classification changed.

## 2. Data Set Types

* This specification documents the following dataset types:
    * [Imaging data](#imaging-data)
    * [DAT dataset](#dat-dataset)
    * [Observable](#observable)
    * [SXM dataset](#sxm-dataset)

---

### Imaging data

* **Code:** `IMAGING_DATA`
* **Description:** Dataset type for the Imaging Gallery, supplied by openBIS imaging core.

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Dataset name | VARCHAR | False | False | False |  |  |
| `imaging_data_config` | Imaging data config | Adapter, channel and preview configuration | JSON | False | False | False |  |  |
| `default_dataset_view` | Default dataset View | Imaging viewer selection | CONTROLLEDVOCABULARY (DEFAULT_DATASET_VIEWS) | True | False | False |  |  |
| `imaging_notes` | Dataset notes | Editable notes | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

The installed Nanonis uploader retains the original file and sets
`DEFAULT_DATASET_VIEW=IMAGING_DATASET_VIEWER`. It provides `IMAGING_DATA_CONFIG`
for Gallery previews using `NanonisSxmAdaptor` for SXM and `NanonisDatAdaptor`
for DAT. The imaging core and Nanonis adapter must be enabled on the server.
[Default view vocabularies](#default-dataset-views) and [imaging tags](#vocabulary-for-tagging-imaging-previews)
describe the corresponding terms. The Measurement Session route uses
`IMAGING_DATA` for both file formats.

[↑ Back to top](#openbis-data-model-documentation)

---

### DAT dataset

* **Code:** `DAT_DATASET`
* **Description:** DAT dataset

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### Observable

* **Code:** `OBSERVABLE`
* **Description:** Observable

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `components` | Component(s) | Component(s) | OBJECT (All) | False | True | False |  | `{'object_subtypes': '6_FOLD_EVAPORATOR, AFM_SENSOR, ANALYSER, BALANCE, BY_HAND, CHAMBER, CRYOSTAT, DC_EVAPORATOR, E_BEAM_HEATER, ELECTROCHEMICAL_CELL, ELECTRONICS, GLASSWARE, HOT_PLATE, ION_GAUGE, ION_PUMP, MECHANICAL_TRANSFER_PRESS, PBN_STAGE, PIPETTE, PLASMA_CLEANER, SCROLL_PUMP, SPIN_COATER, SPM_CONTROLLER, SPUTTER_GUN, STM_TIP, THYRACONT, TURBO_PUMP, VACUUM_OVEN, VALVE'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### SXM dataset

* **Code:** `SXM_DATASET`
* **Description:** SXM dataset

#### Section: *(Default / Unnamed)*

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False |  |  |
| `description` | Description | Description | VARCHAR | False | False | False |  |  |
| `comments` | Comments | Comments | MULTILINE_VARCHAR | False | False | False |  | `{'custom_widget': 'Word Processor'}` |

[↑ Back to top](#openbis-data-model-documentation)

---

### ELN preview
* **Code:** `ELN_PREVIEW`
* **Description:** Preview images rendered in the electronic lab notebook.
* **Metadata:**

*No assigned property types.*

### Raw data
* **Code:** `RAW_DATA`
* **Description:** Raw or compact scientific result files.
* **Metadata:**

*No assigned property types.*

## 3. Vocabulary Types

* This specification documents the following vocabulary types:
    * [Budget currency](#budget-currency)
    * [Component - Main Category](#component---main-category)
    * [Component - Sub Category](#component---sub-category)
    * [Default collection views](#default-collection-views)
    * [Default dataset views](#default-dataset-views)
    * [Default object views](#default-object-views)
    * [Draft type](#draft-type)
    * [ILog base types](#ilog-base-types)
    * [Vocabulary for tagging imaging previews](#vocabulary-for-tagging-imaging-previews)
    * [nanotech@surfaces subgroups](#nanotechsurfaces-subgroups)
    * [Object Status](#object-status)
    * [Path Finding Method](#path-finding-method)
    * [Shape](#shape)
    * [Special Storage Conditions](#special-storage-conditions)
    * [Work Status](#work-status)
    * [Simulation method family](#simulation-method-family)
    * [Minimum-energy-path method](#minimum-energy-path-method)
    * [SPM image mode](#spm-image-mode)
    * [Unfolding implementation](#unfolding-implementation)
    * [NEB variant](#neb-variant)
    * [Electronic gap type](#electronic-gap-type)
    * [Molecular dynamics ensemble](#molecular-dynamics-ensemble)
    * [Vibrational mode](#vibrational-mode)
    * [SPM mode](#spm-mode)
    * [Simulation method modifier](#simulation-method-modifier)
    * [Electronic Result Type Vocabulary](#electronic-result-type-vocabulary)

---

### Budget currency

* **Code:** `BUDGET_CURRENCY_ENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| CHF | CHF | Swiss Franc |
| EUR | EUR | Euro |
| USD | USD | US Dollar |

[↑ Back to top](#openbis-data-model-documentation)

---

### Component - Main Category
* **Code:** `COMPONENTMAINCATEGORYENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| AUXILIARY | Auxiliary |  |
| MICROSCOPE_CORE_COMPONENTS | Microscope Core Components |  |
| SAMPLE_PREPARATION_HANDLING | Sample Preparation & Handling |  |
| VACUUM_SYSTEM | Vacuum System |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Component - Sub Category
* **Code:** `COMPONENTSUBCATEGORYENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| ANALYSER | Analyser |  |
| AUXILIARY | Auxiliary |  |
| CONTROL_DATA_ACQUISITION | Control & Data Acquisition |  |
| GAUGE | Gauge |  |
| MECHANICAL_COMPONENT | Mechanical Component |  |
| PREPARATION_TOOLS | Preparation Tools |  |
| PUMP | Pump |  |
| STM | Scanning Tunneling Microscope |  |
| TEMPERATURE_ENVIRONMENT_CONTROL | Temperature & Environment Control |  |
| VACUUM_CHAMBER | Vacuum System |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Default collection views
* **Code:** `DEFAULT_COLLECTION_VIEWS`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| FORM_VIEW | Form view |  |
| IMAGING_GALLERY_VIEW | Imaging Gallery view | Imaging gallery view for collections |
| LIST_VIEW | List view |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Default dataset views
* **Code:** `DEFAULT_DATASET_VIEWS`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| IMAGING_DATASET_VIEWER | Imaging dataset viewer | Imaging viewer type for dataset |

[↑ Back to top](#openbis-data-model-documentation)

---

### Default object views
* **Code:** `DEFAULT_OBJECT_VIEWS`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| IMAGING_DATASET_VIEWER | Imaging dataset viewer | Imaging viewer type for data |
| IMAGING_GALLERY_VIEW | Imaging Gallery view | Imaging gallery viewer for objects |

[↑ Back to top](#openbis-data-model-documentation)

---

### Draft type
* **Code:** `DRAFTTYPEENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| POSTPRINT | Postprint |  |
| PREPRINT | Preprint |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### ILog base types
* **Code:** `ILOG_BASE_TYPES`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| COMPONENT | Component |  |
| INSTRUMENT | Instrument |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Vocabulary for tagging imaging previews
* **Code:** `IMAGING_TAGS`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| DAT | dat | dat chart |
| GOOD_MEAS | + | + |
| PAPER_MEAS | ++ | ++ |
| SPECTRA | spectra | spectra locator image |
| SPECTRUM | spectrum | spectrum |
| STML | STML | STML image |
| SXM | sxm | sxm image |
| THZSTML | THz-STML | THz-STML image |

[↑ Back to top](#openbis-data-model-documentation)

---

### nanotech@surfaces subgroups
* **Code:** `NANOTECHSURFACESSUBGROUPENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| ATOMISTIC_SIMULATIONS | Atomistic Simulations |  |
| CARBON_NANOMATERIALS | Carbon Nanomaterials |  |
| CHIRAL_SURFACES | Chiral Surfaces |  |
| MATERIALS_TO_DEVICES | Materials to Devices |  |
| QUANTUM_MAGNETISM | Quantum Magnetism |  |
| RESEARCH_INFRASTRUCTURE | Research Infrastructure |  |
| RESEARCH_MANAGEMENT | Research Management |  |
| TWO_D_QUANTUM_MATERIALS | Two-Dimensional Quantum Materials |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Object Status
* **Code:** `OBJECTSTATUSENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| ACTIVE | Active |  |
| BROKEN | Broken |  |
| DISPOSED | Disposed |  |
| INACTIVE | Inactive |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Path Finding Method
* **Code:** `PATHFINDINGMETHODENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| NEB | Nudged Elastic Band |  |
| STRING | String Method |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Shape
* **Code:** `SHAPE_ENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| CYLINDRICAL | Cylindrical | Cyclindrical |
| RECTANGULAR | Rectangular | Rectangular |
| ROUND | Round | Round |

[↑ Back to top](#openbis-data-model-documentation)

---

### Special Storage Conditions
* **Code:** `SPECIALSTORAGECONDITIONSENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| DARK | Dark |  |
| DRY | Dry |  |
| FLAMMABLE | Flammable |  |
| FREEZER | Freezer |  |
| FRIDGE | Fridge |  |
| NO_OXYGEN | No Oxygen |  |
| POISONOUS | Poisonous | Poisonous |
| TIGHTLY_CLOSED | Tightly Closed | Tightly Closed |

[↑ Back to top](#openbis-data-model-documentation)

---

### Work Status
* **Code:** `WORKSTATUSENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| ACTIVE | Active |  |
| INACTIVE | Inactive |  |

[↑ Back to top](#openbis-data-model-documentation)

---

### Simulation method family
* **Code:** `SIMULATION_METHOD_FAMILY_ENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| DFT | DFT | DFT |
| DFTB | DFTB | DFTB |
| TB | TB | TB |
| MFH_TB | MFH-TB | MFH-TB |
| DMRG | DMRG | DMRG |
| ED | Exact diagonalization (ED) | Exact diagonalization (ED) |
| CAS | CAS | CAS |
| CASSCF | CASSCF | CASSCF |
| FORCEFIELD | ForceField | ForceField |
| MLPOTENTIAL | MLPotential | MLPotential |
| OTHER | other | other |

### Minimum-energy-path method
* **Code:** `MEP_METHOD_ENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| NEB | NEB | NEB |
| REPLICA_CHAIN | Replica chain | Replica chain |
| OTHER | Other | Other |

### SPM image mode
* **Code:** `SPM_IMAGE_MODE_ENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| CONSTANT_HEIGHT | Constant height | Constant height |
| CONSTANT_ISOVALUE | Constant isovalue | Constant isovalue |
| THREE_DIMENSIONAL_GRID | Three-dimensional grid | Three-dimensional grid |
| OTHER | other | other |

### Unfolding implementation
* **Code:** `UNFOLDING_IMPLEMENTATION_ENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| BANDUPPY | BandUPpy | BandUPpy |
| CP2K_SPARSE_AO | CP2K sparse-AO | CP2K sparse-AO |
| OTHER | Other | Other |

### NEB variant
* **Code:** `NEB_VARIANT_ENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| NEB | NEB | NEB |
| CI_NEB | CI-NEB | CI-NEB |

### Electronic gap type
* **Code:** `ELECTRONIC_GAP_TYPE_ENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| DIRECT | direct | direct |
| INDIRECT | indirect | indirect |
| UNKNOWN | unknown | unknown |

### Molecular dynamics ensemble
* **Code:** `MD_ENSEMBLE_ENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| NVE | NVE | NVE |
| NVT | NVT | NVT |
| NPT | NPT | NPT |
| OTHER | other | other |

### Vibrational mode
* **Code:** `VIBRATIONAL_MODE_ENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| PHONONS | Phonons | Phonons |
| PHONONS_IR | Phonons + IR | Phonons + IR |
| PHONONS_RAMAN | Phonons + Raman | Phonons + Raman |
| PHONONS_IR_RAMAN | Phonons + IR + Raman | Phonons + IR + Raman |

### SPM mode
* **Code:** `SPM_MODE_ENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| STM | STM | STM |
| STS | STS | STS |
| AFM | AFM | AFM |
| ORBITALS | Orbitals | Orbitals |
| OTHER | other | other |

### Simulation method modifier
* **Code:** `SIMULATION_METHOD_MODIFIER_ENUM`

| Term Code | Label | Description |
| :--- | :--- | :--- |
| HYBRID | hybrid | hybrid |
| VDW | vdW | vdW |
| DFT_U | DFT+U | DFT+U |
| SPIN_COLLINEAR | spin_collinear | spin_collinear |
| SPIN_ORBIT | spin_orbit | spin_orbit |
| SPIN_NON_COLLINEAR | spin_non_collinear | spin_non_collinear |

### Electronic Result Type Vocabulary
* **Code:** `ELECTRONIC_RESULT_TYPE_ENUM`

| Code | Label | Description |
| :--- | :--- | :--- |
| ORBITAL_REFERENCE | Orbital reference | Orbital reference |
| MANY_ELECTRON_STATES | Many-electron states | Many-electron states |
| CORRELATION_ENERGIES | Correlation energies | Correlation energies |
| OPTICAL_EXCITATIONS | Optical excitations and NTO analysis | Optical excitations and NTO analysis |
| DYSON_TRANSITIONS | Dyson transitions | Dyson transitions |
| KONDO_EXCHANGE | Kondo exchange channels | Kondo exchange channels |
| MOLECULAR_DMRG | Molecular DMRG | Molecular DMRG |
| ORBITAL_ORDERING | Orbital ordering | Orbital ordering |
| HAMILTONIAN_EXPORT | Electronic Hamiltonian export | Electronic Hamiltonian export |
| ORBITAL_CATALOG | Orbital catalog | Orbital catalog |
| QUANTUM_COMPUTING_STAGE | Quantum/classical computing stage | Quantum/classical computing stage |

## 4. Collection Types

* This specification documents the following collection types:
    * [Experiment](#experiment)

---

### Experiment
* **Code:** `EXPERIMENT`
* **Description:** Experiment

#### Section: General info

| Property Code | Label | Description | Datatype | Mandatory | Multivalued | Unique | Semantic Annotation | Metadata |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- | :--- | :--- |
| `name` | Name | Name | VARCHAR | False | False | False | | |
| `description` | Description | Description | VARCHAR | False | False | False | | |
| `default_collection_view` | Default collection view | Default view for experiments of the type collection | CONTROLLEDVOCABULARY (DEFAULT_COLLECTION_VIEWS) | False | False | False | | |

[↑ Back to top](#openbis-data-model-documentation)

---
