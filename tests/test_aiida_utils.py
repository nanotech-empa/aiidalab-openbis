import importlib
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest


class FakeDict:
    def __init__(self, values):
        self._values = values

    def get_dict(self):
        return self._values


class FakeOpenbisObject:
    _counter = 0

    def __init__(self, object_type, props=None):
        FakeOpenbisObject._counter += 1
        self.type = object_type
        self.permId = f"fake-{FakeOpenbisObject._counter}"
        self.props = dict(props or {})
        self.parents = []
        self.children = []
        self.datasets = []

    def get_datasets(self):
        return list(self.datasets)

    def get_parents(self):
        return list(self.parents)

    def get_children(self):
        return list(self.children)

    def add_parents(self, parent):
        self.parents.append(parent)

    def add_children(self, child):
        self.children.append(child)


def publish_dataset(_session=None, *, type, sample, files, **_kwargs):
    dataset = SimpleNamespace(
        type=type,
        permId=f"dataset-{len(sample.datasets)}",
        file_list=[Path(path).name for path in files],
    )
    sample.datasets.append(dataset)
    return dataset


class FakeSession:
    def __init__(self, objects=None):
        self.objects = objects or {}
        self.url = "https://openbis.example"

    def get_objects(
        self,
        type=None,
        collection=None,
        space=None,
        where=None,
        **_kwargs,
    ):
        objects = list(self.objects.get(type, []))
        if collection is not None:
            objects = [
                obj for obj in objects if getattr(obj, "collection", None) == collection
            ]
        if space is not None:
            objects = [
                obj
                for obj in objects
                if str(getattr(obj, "collection", "")).strip("/").split("/", 1)[0]
                == str(space).strip("/")
            ]
        for code, expected in (where or {}).items():
            key = code.lower()
            wildcard = str(expected).startswith("*") and str(expected).endswith("*")
            wanted = str(expected).strip("*")
            objects = [
                obj
                for obj in objects
                if (
                    wanted in str(obj.props.get(key, ""))
                    if wildcard
                    else str(obj.props.get(key, "")) == wanted
                )
            ]
        return objects

    def get_object(self, permid):
        for objects in self.objects.values():
            for obj in objects:
                if str(obj.permId) == str(permid):
                    return obj
        raise ValueError(permid)


@pytest.fixture
def aiida_utils(monkeypatch):
    from src import utils

    monkeypatch.setattr(utils, "connect_openbis_aiida", lambda: (None, None))
    sys.modules.pop("src.aiida_utils", None)
    return importlib.import_module("src.aiida_utils")


def test_preceding_main_workchains_ignore_noncausal_return_links(
    monkeypatch,
    aiida_utils,
):
    class Incoming:
        def __init__(self, links):
            self._links = links

        def all(self):
            return list(self._links)

    class Links:
        def __init__(self):
            self.incoming = []

        def get_incoming(self, link_type=None):
            links = self.incoming
            if link_type is not None:
                links = [link for link in links if link.link_type == link_type]
            return Incoming(links)

    class Node:
        def __init__(self, pk, uuid, ctime):
            self.pk = pk
            self.uuid = uuid
            self.ctime = ctime
            self.base = SimpleNamespace(links=Links())
            self.process_label = ""

    class WorkChain(Node):
        def __init__(self, pk, uuid, ctime, process_label):
            super().__init__(pk, uuid, ctime)
            self.process_label = process_label

    def incoming(target, source, link_type):
        target.base.links.incoming.append(
            SimpleNamespace(node=source, link_type=link_type)
        )

    geometry = WorkChain(1, "geometry-uuid", "2026-01-01", "Cp2kGeoOptWorkChain")
    creator = Node(2, "creator-uuid", "2026-01-02")
    structure = Node(3, "structure-uuid", "2026-01-03")
    current = WorkChain(4, "scf-uuid", "2026-01-04", "Cp2kScfWorkChain")
    later_replica = WorkChain(
        5,
        "replica-uuid",
        "2026-01-05",
        "Cp2kReplicaWorkChain",
    )

    incoming(creator, geometry, aiida_utils.LinkType.CALL_CALC)
    incoming(structure, creator, aiida_utils.LinkType.CREATE)
    incoming(structure, geometry, aiida_utils.LinkType.RETURN)
    incoming(structure, later_replica, aiida_utils.LinkType.RETURN)
    incoming(current, structure, aiida_utils.LinkType.INPUT_WORK)

    monkeypatch.setattr(aiida_utils.orm, "WorkChainNode", WorkChain)
    monkeypatch.setattr(aiida_utils.orm, "load_node", lambda _identifier: current)

    assert aiida_utils.get_all_preceding_main_workchains(current.uuid) == [
        geometry.uuid,
        current.uuid,
    ]

    # A continuation through ordinary input provenance stops at the nearest path.
    current.process_label = "Cp2kNebWorkChain"
    geometry.process_label = "Cp2kReplicaWorkChain"
    older = WorkChain(6, "older", "2025-12-01", "Cp2kReplicaWorkChain")
    incoming(geometry, older, aiida_utils.LinkType.INPUT_WORK)
    assert aiida_utils.get_all_preceding_main_workchains(
        current.uuid, stop_at_prior_mep=True
    ) == [geometry.uuid, current.uuid]


def test_stm_export_scope_includes_only_provenance_linked_geoopt(
    aiida_profile_clean, aiida_utils
):
    orm = aiida_utils.orm
    links = aiida_utils.LinkType
    initial = orm.StructureData(pbc=False)
    initial.append_atom(position=(0, 0, 0), symbols="C")
    initial.store()

    geo = orm.WorkChainNode()
    geo.set_process_label("Cp2kGeoOptWorkChain")
    geo.base.links.add_incoming(initial, links.INPUT_WORK, "structure")
    geo.store()
    calculation = orm.CalcJobNode()
    calculation.base.links.add_incoming(geo, links.CALL_CALC, "cp2k")
    calculation.store()
    output = initial.clone()
    output.base.links.add_incoming(calculation, links.CREATE, "output_structure")
    output.store()
    output.base.links.add_incoming(geo, links.RETURN, "output_structure")
    for process in (calculation, geo):
        process.set_process_state("finished")
        process.set_exit_status(0)
        process.seal()

    independent = output.clone().store()
    for structure, preceding in [(output, [geo.uuid]), (independent, [])]:
        stm = orm.WorkChainNode()
        stm.set_process_label("Cp2kStmWorkChain")
        stm.base.links.add_incoming(structure, links.INPUT_WORK, "structure")
        stm.store()
        stm.set_process_state("finished")
        stm.set_exit_status(0)
        stm.seal()
        expected = [*preceding, stm.uuid]
        assert aiida_utils.get_export_main_workchains(stm.uuid) == expected
        assert [
            node.uuid for node in aiida_utils._exportable_workchains(stm)
        ] == expected


def test_log_paths_are_anchored_to_app_root(aiida_utils):
    from src import utils

    expected_root = Path(utils.__file__).resolve().parent.parent
    assert utils.APP_ROOT == expected_root
    assert utils.LOG_DIR == expected_root / "logs"
    assert (
        utils.LOG_FILE_PATH == expected_root / "logs" / "aiidalab_openbis_interface.log"
    )


def make_calculation(label, inputs=None, outputs=None):
    return SimpleNamespace(
        label=label,
        inputs=SimpleNamespace(**(inputs or {})),
        outputs=SimpleNamespace(**(outputs or {})),
    )


def make_workchain(include_cell_optimization):
    scf_output_parameters = {
        "number_of_electrons": 12.0,
        "dft_exchange_correlation": "PBE",
        "lda_plus_u_calculation": False,
        "spin_orbit_calculation": False,
        "non_colinear_calculation": False,
        "lsda": True,
        "fermi_energy": -3.2,
        "total_magnetization": 0.0,
        "absolute_magnetization": 0.87,
    }
    scf = make_calculation(
        "scf",
        inputs={
            "parameters": FakeDict(
                {"SYSTEM": {"tot_charge": -1.0, "vdw_corr": "grimme-d3"}}
            )
        },
        outputs={"output_parameters": FakeDict(scf_output_parameters)},
    )
    bands = make_calculation(
        "bands", outputs={"output_band": SimpleNamespace(uuid="bands-uuid")}
    )
    export_pdos = make_calculation(
        "export_pdos", outputs={"Dos": SimpleNamespace(uuid="dos-uuid")}
    )
    descendants = [scf, bands, export_pdos]

    if include_cell_optimization:
        descendants.insert(
            0,
            make_calculation(
                "cell_opt2",
                inputs={
                    "parameters": FakeDict(
                        {
                            "CONTROL": {"forc_conv_thr": 0.0001},
                            "CELL": {"cell_dofree": "x"},
                        }
                    )
                },
                outputs={
                    "output_parameters": FakeDict(
                        {
                            "energy": -272.11386245988,
                            "energy_units": "eV",
                            "total_magnetization": 0.0,
                            "absolute_magnetization": 0.87,
                        }
                    ),
                    "output_structure": SimpleNamespace(uuid="optimized-structure"),
                },
            ),
        )

    return SimpleNamespace(
        uuid="nanoribbon-uuid",
        description="A nanoribbon calculation with a long description",
        is_finished_ok=True,
        called_descendants=descendants,
        inputs=SimpleNamespace(structure=SimpleNamespace(uuid="input-structure")),
    )


def configure_export_mocks(monkeypatch, aiida_utils, workchain):
    created_objects = []
    previews = []
    structures = {}
    session = FakeSession()

    def create_openbis_object(_session, type, props, collection, parents=None):
        obj = FakeOpenbisObject(type, props)
        obj.collection = collection
        obj.parents = list(parents or [])
        created_objects.append(obj)
        session.objects.setdefault(type, []).append(obj)
        return obj

    def structure_to_atomistic_model(_session, structure_uuid, _uuids):
        return structures.setdefault(
            structure_uuid, FakeOpenbisObject(f"structure:{structure_uuid}")
        )

    monkeypatch.setattr(aiida_utils.orm, "load_node", lambda _uuid: workchain)
    monkeypatch.setattr(
        aiida_utils.utils, "create_openbis_object", create_openbis_object
    )
    monkeypatch.setattr(aiida_utils.utils, "update_openbis_object", lambda _obj: None)
    monkeypatch.setattr(
        aiida_utils, "structure_to_atomistic_model", structure_to_atomistic_model
    )
    monkeypatch.setattr(
        aiida_utils, "find_bandgap", lambda *_args, **_kwargs: (True, 1.2, -0.6, 0.6)
    )
    monkeypatch.setattr(
        aiida_utils,
        "_ensure_executables",
        lambda _session, _workchain: ["executable-pw", "executable-projwfc"],
    )
    monkeypatch.setattr(
        aiida_utils,
        "_upload_preview",
        lambda _session, obj, _renderer, stem: (
            previews.append((obj, stem)),
            publish_dataset(type="ELN_PREVIEW", sample=obj, files=[stem + ".png"]),
        ),
    )
    return created_objects, previews, structures, session


def test_normalize_exported_objects(aiida_utils):
    first = object()
    second = object()

    assert aiida_utils.normalize_exported_objects(None) == ()
    assert aiida_utils.normalize_exported_objects(first) == (first,)
    assert aiida_utils.normalize_exported_objects([first, None, second]) == (
        first,
        second,
    )


def test_find_nanoribbon_calculations_reports_missing_nodes(aiida_utils):
    workchain = SimpleNamespace(
        uuid="missing-children",
        called_descendants=[make_calculation("scf")],
    )

    with pytest.raises(ValueError, match="bands, export_pdos"):
        aiida_utils._find_nanoribbon_calculations(workchain)


@pytest.mark.parametrize(
    ("value", "unit", "expected"),
    [(-10.0, "Hartree", -10.0), (-272.11386245988, "eV", -10.0), (-20.0, "Ry", -10.0)],
)
def test_energy_is_normalized_to_hartree(aiida_utils, value, unit, expected):
    value_hartree = aiida_utils._energy_in_hartree(
        {"energy": value, "energy_units": unit}
    )
    assert isinstance(value_hartree, float)
    assert value_hartree == pytest.approx(expected)


def test_cp2k_method_uses_workflow_parameters(aiida_utils):
    parameters = aiida_utils.get_dft_parameters_cp2k(
        "CP2K", {"xc_functional": "PBE0", "hfx_fraction": 0.25, "vdw": True}
    )
    assert parameters["xc_functional"] == "PBE0"
    assert aiida_utils._method_modifiers(parameters) == ["HYBRID", "VDW"]
    assert aiida_utils._method_modifiers({"vdw_corr": "none"}) == []


def test_fermi_energy_keeps_singleton_array(aiida_utils):
    quantities = aiida_utils._fermi_energy({"fermi_energy": -3.2})
    assert len(quantities) == 1
    assert quantities == [-3.2]
    assert aiida_utils._fermi_energy({}) is None


@pytest.mark.parametrize(
    ("arrays", "attributes", "expected"),
    [
        (("force_constants",), {}, "PHONONS"),
        (("force_constants", "born_charges"), {"dielectric": [[1.0]]}, "PHONONS_IR"),
        (("force_constants", "raman_tensors"), {}, "PHONONS_RAMAN"),
        (
            ("force_constants", "born_charges", "raman_tensors"),
            {"dielectric": [[1.0]]},
            "PHONONS_IR_RAMAN",
        ),
    ],
)
def test_qe_vibrational_mode_follows_single_vibro_workchain(
    aiida_utils, arrays, attributes, expected
):
    data = SimpleNamespace(
        get_arraynames=lambda: arrays,
        base=SimpleNamespace(attributes=SimpleNamespace(all=attributes)),
    )
    workchain = SimpleNamespace(
        outputs={"harmonic": {"vibrational_data": {"result": data}}}
    )

    assert aiida_utils._qe_vibrational_mode(workchain) == expected


def test_qe_relax_metadata_uses_final_forces_and_direct_ionic_steps(
    monkeypatch, aiida_utils
):
    trajectory = SimpleNamespace(
        get_array=lambda name: (
            np.asarray(
                [
                    [[1.0, 0.0, 0.0], [-1.0, 0.0, 0.0]],
                    [[0.003, 0.004, 0.0], [0.0, 0.0, 0.0]],
                ]
            )
            if name == "forces"
            else None
        )
    )
    called = [
        SimpleNamespace(
            process_label="PwBaseWorkChain",
            outputs=SimpleNamespace(
                output_parameters=FakeDict({"number_ionic_steps": 2})
            ),
        ),
        SimpleNamespace(
            process_label="PwBaseWorkChain",
            outputs=SimpleNamespace(
                output_parameters=FakeDict({"number_ionic_steps": 0})
            ),
        ),
    ]
    workchain = SimpleNamespace(
        called=called,
        outputs=SimpleNamespace(
            output_trajectory=trajectory,
            output_band=SimpleNamespace(uuid="bands-uuid"),
        ),
    )
    monkeypatch.setattr(
        aiida_utils,
        "find_bandgap",
        lambda *_args, **_kwargs: (True, 0.47, 6.1, 6.57),
    )

    metadata = aiida_utils._qe_relax_metadata(
        workchain,
        {
            "forces_units": "eV / angstrom",
            "fermi_energy": 6.166,
            "number_of_electrons": 8.0,
            "total_magnetization": 0.0,
            "absolute_magnetization": 0.87,
        },
    )

    assert metadata["final_max_force_hartree_per_bohr"] == pytest.approx(
        0.005 * aiida_utils.Bohr / aiida_utils.Hartree
    )
    assert metadata["number_of_steps"] == 2
    assert metadata["fermi_energy_ev"] == [6.166]
    assert metadata["electronic_gap_ev"] == [0.47]
    assert metadata["total_magnetization_bohr_magneton"] == 0.0
    assert metadata["absolute_magnetization_bohr_magneton"] == pytest.approx(0.87)


def test_magnetization_properties_preserve_reported_zero_values(aiida_utils):
    properties = aiida_utils._magnetization_properties(
        {"total_magnetization": 0.0, "absolute_magnetization": 0.0}
    )

    assert properties == {
        "total_magnetization_bohr_magneton": 0.0,
        "absolute_magnetization_bohr_magneton": 0.0,
    }


def test_unknown_method_label_is_omitted(aiida_utils):
    workchain = SimpleNamespace(
        uuid="workflow-uuid",
        description="",
        is_finished_ok=True,
        inputs=SimpleNamespace(),
    )

    properties = aiida_utils._simulation_properties(
        workchain, "Energy calculation", {"xc_functional": "unknown"}, None
    )

    assert "method_label" not in properties


def test_legacy_qe_mapping_and_namespace_compatibility(aiida_utils):
    legacy = SimpleNamespace(
        base=SimpleNamespace(attributes=SimpleNamespace(all={"value": 7}))
    )
    modern_scalar = SimpleNamespace(value=3)
    plain_value = "already-unwrapped"
    aqe4_relax = SimpleNamespace(
        inputs=SimpleNamespace(base=SimpleNamespace(pw="aqe4-pw"))
    )
    aqe5_relax = SimpleNamespace(
        inputs=SimpleNamespace(base_relax=SimpleNamespace(pw="aqe5-pw"))
    )

    assert aiida_utils._node_mapping(FakeDict({"value": 3})) == {"value": 3}
    assert aiida_utils._node_mapping(legacy) == {"value": 7}
    assert aiida_utils._node_value(modern_scalar) == 3
    assert aiida_utils._node_value(legacy) == 7
    assert aiida_utils._node_value(plain_value) == plain_value
    assert aiida_utils._pw_relax_base(aqe4_relax).pw == "aqe4-pw"
    assert aiida_utils._pw_relax_base(aqe5_relax).pw == "aqe5-pw"


@pytest.mark.usefixtures("aiida_profile_clean")
def test_structure_optimization_supports_aqe5_relax_namespace(monkeypatch, aiida_utils):
    final = aiida_utils.orm.StructureData()
    relax = SimpleNamespace(
        process_label="PwRelaxWorkChain",
        outputs=SimpleNamespace(output_structure=final),
        inputs=SimpleNamespace(
            base_relax=SimpleNamespace(
                pw=SimpleNamespace(
                    parameters=FakeDict(
                        {
                            "CONTROL": {"calculation": "vc-relax"},
                            "CELL": {"cell_dofree": "2Dshape"},
                        }
                    )
                )
            )
        ),
    )
    app = SimpleNamespace(
        process_label="QeAppWorkChain",
        called_descendants=[relax],
    )
    monkeypatch.setattr(
        aiida_utils,
        "creator_of_structure",
        lambda _structure_uuid: "creator-uuid",
    )
    monkeypatch.setattr(
        aiida_utils.orm,
        "load_node",
        lambda _identifier: app,
    )

    assert aiida_utils.is_structure_optimized(final.uuid) == (
        True,
        True,
        "2Dshape",
    )
    assert aiida_utils.is_structure_optimized("another-structure") == (False, False, "")


@pytest.mark.usefixtures("aiida_profile_clean")
@pytest.mark.parametrize("namespace", ["base", "base_relax"])
@pytest.mark.parametrize(
    "mode,has_structure,expected",
    [
        ("scf", False, False),
        ("scf", True, False),
        (None, True, False),
        ("relax", False, False),
        ("vc-relax", False, False),
        ("relax", True, True),
        ("vc-relax", True, True),
    ],
)
def test_qe_relax_export_requires_mode_and_final_structure(
    aiida_utils, monkeypatch, namespace, mode, has_structure, expected
):
    pw = SimpleNamespace(
        parameters=FakeDict({"CONTROL": {"calculation": mode}} if mode else {})
    )
    final = aiida_utils.orm.StructureData()
    outputs = SimpleNamespace(**({"output_structure": final} if has_structure else {}))
    workchain = SimpleNamespace(
        process_label="PwRelaxWorkChain",
        inputs=SimpleNamespace(**{namespace: SimpleNamespace(pw=pw)}),
        outputs=outputs,
    )
    assert aiida_utils.is_exportable_process(workchain) is expected
    suggestions = aiida_utils._preview_definitions(workchain)
    if expected:
        assert [(role, title) for role, title, *_ in suggestions] == [
            ("geometry_optimization", "Optimized geometry")
        ]
        assert aiida_utils._qe_relax_mode(workchain) == mode
    else:
        assert suggestions == []
        assert aiida_utils._result_property_definitions(workchain) == {}
        monkeypatch.setattr(aiida_utils.orm, "load_node", lambda _: workchain)
        with pytest.raises(ValueError, match="requires relax or vc-relax"):
            aiida_utils.PwRelaxWorkChain_export(None, None, "scf", {}, None)


def test_bands_only_output_does_not_invent_pdos(aiida_utils):
    bands_only = SimpleNamespace(band_structure=object())
    with_pdos = SimpleNamespace(projwfc=SimpleNamespace(Dos="dos-node"))

    assert aiida_utils._bands_dos_node(bands_only) is None
    assert aiida_utils._bands_dos_node(with_pdos) == "dos-node"


def test_executables_require_confirmation_and_reuse_openbis_links(
    monkeypatch, aiida_utils
):
    computer = SimpleNamespace(
        uuid="computer-uuid",
        label="localhost",
        hostname="localhost",
        description="Empa MacBook Pro 7723 of Carlo Pignedoli",
    )
    code = SimpleNamespace(
        uuid="code-uuid",
        label="cp2k-2024.3",
        full_label="cp2k-2024.3@localhost",
        description="cp2k.psmp (2024.3) setup by AiiDAlab.",
        filepath_executable="/opt/cp2k/bin/cp2k.psmp",
        default_calc_job_plugin="cp2k",
        computer=computer,
    )
    software = FakeOpenbisObject("CODE", {"name": "CP2K"})
    openbis_computer = FakeOpenbisObject(
        "COMPUTER",
        {"name": "MacBook Pro 7723"},
    )
    objects = {
        "CODE": [software],
        "COMPUTER": [openbis_computer],
        "EXECUTABLE": [],
    }
    session = FakeSession(objects)

    def create_openbis_object(_session, type, props, collection, parents=None):
        obj = FakeOpenbisObject(type, props)
        obj.collection = collection
        objects[type].append(obj)
        return obj

    monkeypatch.setattr(aiida_utils, "_workchain_codes", lambda _workchain: [code])
    monkeypatch.setattr(
        aiida_utils.utils,
        "get_openbis_objects",
        lambda _session, type: objects[type],
    )
    monkeypatch.setattr(
        aiida_utils.utils, "create_openbis_object", create_openbis_object
    )

    with pytest.raises(aiida_utils.MissingExecutablesError) as error:
        aiida_utils._ensure_executables(session, object())

    requirement = error.value.requirements[0]
    assert requirement["code_name"] == "CP2K"
    assert requirement["computer_name"] == "MacBook Pro 7723"
    assert requirement["version"] == "2024.3"
    assert objects["EXECUTABLE"] == []

    first = aiida_utils._ensure_executables(session, object(), create_missing=True)
    second = aiida_utils._ensure_executables(session, object())

    assert first == second
    assert len(objects["CODE"]) == 1
    assert len(objects["COMPUTER"]) == 1
    assert len(objects["EXECUTABLE"]) == 1
    executable = objects["EXECUTABLE"][0]
    assert executable.collection == aiida_utils.OPENBIS_COLLECTIONS_PATHS["Executable"]
    assert executable.props["code"] == software.permId
    assert executable.props["computer"] == openbis_computer.permId
    assert "AiiDA Code UUID: code-uuid" in executable.props["comments"]
    assert "AiiDA Computer UUID: computer-uuid" in executable.props["comments"]
    assert (
        "AiiDA executable path: /opt/cp2k/bin/cp2k.psmp" in executable.props["comments"]
    )
    assert "AiiDA plugin: cp2k" in executable.props["comments"]


@pytest.mark.parametrize(
    "plugin",
    (
        "quantumespresso.pw",
        "quantumespresso.pp",
        "quantumespresso.dos",
        "quantumespresso.projwfc",
        "quantumespresso.ph",
        "quantumespresso.q2r",
        "quantumespresso.matdyn",
        "quantumespresso.dynmat",
    ),
)
def test_qe_plugin_family_maps_to_quantum_espresso(plugin, aiida_utils):
    code = SimpleNamespace(
        label=f"{plugin.rpartition('.')[2]}-7.4",
        default_calc_job_plugin=plugin,
    )

    assert aiida_utils._software_search_names(code) == (
        "Quantum ESPRESSO",
        code.label,
    )


def test_qe_code_matches_software_suite(monkeypatch, aiida_utils):
    computer = SimpleNamespace(
        uuid="computer-uuid",
        label="localhost",
        description="Empa MacBook Pro 7723 of Carlo Pignedoli",
    )
    code = SimpleNamespace(
        uuid="code-uuid",
        label="pw-7.4",
        full_label="pw-7.4@localhost",
        description="Quantum ESPRESSO pw.x (7.4)",
        filepath_executable="/opt/qe/bin/pw.x",
        default_calc_job_plugin="quantumespresso.pw",
        computer=computer,
    )
    objects = {
        "CODE": [FakeOpenbisObject("CODE", {"name": "Quantum ESPRESSO"})],
        "COMPUTER": [FakeOpenbisObject("COMPUTER", {"name": "MacBook Pro 7723"})],
        "EXECUTABLE": [],
    }
    session = FakeSession(objects)
    monkeypatch.setattr(aiida_utils, "_workchain_codes", lambda _workchain: [code])
    monkeypatch.setattr(
        aiida_utils.utils,
        "get_openbis_objects",
        lambda _session, type: objects[type],
    )

    with pytest.raises(aiida_utils.MissingExecutablesError) as error:
        aiida_utils._ensure_executables(session, object())

    assert error.value.requirements[0]["code_name"] == "Quantum ESPRESSO"
    assert error.value.requirements[0]["properties"]["name"] == "pw-7.4"


def test_manual_code_and_computer_selection_override_failed_name_match(
    monkeypatch, aiida_utils
):
    computer = SimpleNamespace(
        uuid="computer-uuid",
        label="unmatched-computer",
        description="",
    )
    code = SimpleNamespace(
        uuid="code-uuid",
        label="pw-7.4",
        full_label="pw-7.4@localhost",
        description="Quantum ESPRESSO pw.x",
        filepath_executable="/opt/qe/bin/pw.x",
        default_calc_job_plugin="quantumespresso.pw",
        computer=computer,
    )
    software = FakeOpenbisObject("CODE", {"name": "Quantum ESPRESSO"})
    openbis_computer = FakeOpenbisObject("COMPUTER", {"name": "MacBook Pro 7723"})
    objects = {
        "CODE": [software],
        "COMPUTER": [openbis_computer],
        "EXECUTABLE": [],
    }
    session = FakeSession(objects)
    monkeypatch.setattr(aiida_utils, "_workchain_codes", lambda _workchain: [code])
    monkeypatch.setattr(
        aiida_utils.utils,
        "get_openbis_objects",
        lambda _session, type: objects[type],
    )

    with pytest.raises(aiida_utils.MissingExecutablesError) as error:
        aiida_utils._ensure_executables(
            session,
            object(),
            provenance_overrides={
                "Code": {"code-uuid": software.permId},
                "Computer": {
                    "computer-uuid": openbis_computer.permId,
                },
            },
        )

    assert error.value.requirements[0]["code_name"] == "Quantum ESPRESSO"


def test_manual_executable_selection_bypasses_name_matching(monkeypatch, aiida_utils):
    computer = SimpleNamespace(
        uuid="computer-uuid",
        label="unmatched-computer",
        description="",
    )
    code = SimpleNamespace(
        uuid="code-uuid",
        label="unmatched-code",
        full_label="unmatched-code@unmatched-computer",
        description="",
        filepath_executable="/opt/code",
        default_calc_job_plugin="custom.code",
        computer=computer,
    )
    executable = FakeOpenbisObject("EXECUTABLE", {"name": "Existing executable"})
    objects = {"CODE": [], "COMPUTER": [], "EXECUTABLE": [executable]}
    session = FakeSession(objects)
    monkeypatch.setattr(aiida_utils, "_workchain_codes", lambda _workchain: [code])
    monkeypatch.setattr(
        aiida_utils.utils,
        "get_openbis_objects",
        lambda _session, type: objects[type],
    )

    resolved = aiida_utils._ensure_executables(
        session,
        object(),
        provenance_overrides={
            "Executable": {"code-uuid": executable.permId},
        },
    )

    assert resolved == [executable.permId]


def test_failed_match_exposes_manual_resolution_context(monkeypatch, aiida_utils):
    computer = SimpleNamespace(
        uuid="computer-uuid",
        label="localhost",
        description="Empa MacBook Pro 7723",
    )
    code = SimpleNamespace(
        uuid="code-uuid",
        label="cubehandler",
        full_label="cubehandler@localhost",
        description="cubehandler from https://example.org/cubehandler",
        filepath_executable="/opt/cubehandler",
        default_calc_job_plugin="nanotech_empa.cubehandler",
        computer=computer,
    )
    software = FakeOpenbisObject("CODE", {"name": "CP2K"})
    objects = {
        "CODE": [software],
        "COMPUTER": [FakeOpenbisObject("COMPUTER", {"name": "MacBook Pro 7723"})],
        "EXECUTABLE": [],
    }
    session = FakeSession(objects)
    monkeypatch.setattr(aiida_utils, "_workchain_codes", lambda _workchain: [code])
    monkeypatch.setattr(
        aiida_utils.utils,
        "get_openbis_objects",
        lambda _session, type: objects[type],
    )

    with pytest.raises(aiida_utils.OpenbisNameMatchError) as error:
        aiida_utils._ensure_executables(session, object())

    assert error.value.object_kind == "Code"
    assert error.value.aiida_uuid == "code-uuid"
    assert error.value.aiida_label == "cubehandler"
    assert error.value.openbis_options == ((software.permId, "CP2K"),)


def test_name_matching_prefers_label_then_longest_name(aiida_utils):
    generic = FakeOpenbisObject("COMPUTER", {"name": "Daint"})
    specific = FakeOpenbisObject("COMPUTER", {"name": "daint@ALPS"})
    description_match = FakeOpenbisObject("COMPUTER", {"name": "MacBook Pro 7723"})

    matched = aiida_utils._match_named_openbis_object(
        "daint.alps_lp83",
        [generic, specific, description_match],
        "Computer",
        additional_names=("Empa MacBook Pro 7723",),
    )
    assert matched is specific


def test_name_matching_rejects_duplicate_best_matches(aiida_utils):
    first = FakeOpenbisObject("CODE", {"name": "CP2K"})
    duplicate = FakeOpenbisObject("CODE", {"name": "CP2K"})

    with pytest.raises(aiida_utils.OpenbisNameMatchError, match="ambiguously"):
        aiida_utils._match_named_openbis_object(
            "cp2k-2024.3", [first, duplicate], "Code"
        )


def test_export_workchain_preflights_before_archive(monkeypatch, aiida_utils):
    workchain = SimpleNamespace(
        uuid="workchain-uuid",
        pk=123,
        process_label="Cp2kGeoOptWorkChain",
        is_finished_ok=True,
    )
    monkeypatch.setattr(aiida_utils.orm, "load_node", lambda _uuid: workchain)
    monkeypatch.setattr(
        aiida_utils,
        "get_all_preceding_main_workchains",
        lambda _uuid: [workchain.uuid],
    )
    monkeypatch.setattr(
        aiida_utils,
        "get_uuids_from_oBIS",
        lambda _session: {"wc_uuids": [], "structure_uuids": []},
    )
    requirement = {
        "full_label": "cp2k@localhost",
        "properties": {},
    }

    def stop_at_preflight(
        _session,
        pending,
        create_missing=False,
        provenance_overrides=None,
    ):
        assert pending == [workchain]
        assert create_missing is False
        assert provenance_overrides is None
        raise aiida_utils.MissingExecutablesError([requirement])

    archives = []
    monkeypatch.setattr(
        aiida_utils, "_ensure_executables_for_workchains", stop_at_preflight
    )
    monkeypatch.setattr(
        aiida_utils,
        "create_and_export_AiiDA_archive",
        lambda *_args: archives.append(object()),
    )

    with pytest.raises(aiida_utils.MissingExecutablesError):
        aiida_utils.export_workchain(object(), "/PROJECT/EXPERIMENT", workchain.uuid)

    assert archives == []


def test_generated_archive_records_one_scalar_root_uuid(
    monkeypatch,
    aiida_utils,
):
    created = []
    datasets = []
    aiida_node = FakeOpenbisObject("AIIDA_NODE")

    monkeypatch.setattr(aiida_utils, "_objects_by_property", lambda *_args: [])

    def run(command, **kwargs):
        Path(command[3]).write_bytes(b"archive")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(aiida_utils.subprocess, "run", run)
    monkeypatch.setattr(
        aiida_utils.utils,
        "create_openbis_object",
        lambda session, **kwargs: created.append((session, kwargs)) or aiida_node,
    )
    monkeypatch.setattr(
        aiida_utils.utils,
        "create_openbis_dataset",
        lambda session, **kwargs: (
            datasets.append((session, kwargs)),
            publish_dataset(session, **kwargs),
        ),
    )

    result = aiida_utils.create_and_export_AiiDA_archive(
        "session",
        "11111111-1111-1111-1111-111111111111",
    )

    assert result is aiida_node
    assert created[0][1]["props"] == {
        "wfms_uuid": "11111111-1111-1111-1111-111111111111",
        "comments": "",
    }
    assert datasets[0][1]["sample"] is aiida_node


def test_export_workchain_passes_preflight_executables_to_exporter(
    monkeypatch, aiida_utils
):
    workchain = SimpleNamespace(
        uuid="workchain-uuid",
        pk=123,
        process_label="Cp2kGeoOptWorkChain",
        is_finished_ok=True,
    )
    resolved = {"code-uuid": "executable-permid"}
    monkeypatch.setattr(aiida_utils.orm, "load_node", lambda _uuid: workchain)
    monkeypatch.setattr(
        aiida_utils,
        "get_all_preceding_main_workchains",
        lambda _uuid: [workchain.uuid],
    )
    monkeypatch.setattr(
        aiida_utils,
        "get_uuids_from_oBIS",
        lambda _session: {"wc_uuids": [], "structure_uuids": []},
    )
    monkeypatch.setattr(
        aiida_utils,
        "_ensure_executables_for_workchains",
        lambda *_args, **_kwargs: resolved,
    )
    monkeypatch.setattr(
        aiida_utils,
        "create_and_export_AiiDA_archive",
        lambda *_args: SimpleNamespace(permId="archive-permid"),
    )
    exporter_calls = []

    def run_exporter(*args, **kwargs):
        exporter_calls.append((args, kwargs))
        return "exported"

    monkeypatch.setattr(aiida_utils, "_run_exporter", run_exporter)
    monkeypatch.setattr(
        aiida_utils, "record_openbis_exports", lambda *_args, **_kwargs: None
    )
    from src import export_status
    from src.export_recovery import ExportCheck, ExportReport

    monkeypatch.setattr(
        export_status,
        "inspect_workchain_export",
        lambda *_args: ExportReport([ExportCheck("dispatch", "Dispatch", "complete")]),
    )

    result = aiida_utils.export_workchain(
        object(), "/PROJECT/EXPERIMENT", workchain.uuid
    )

    assert result == ("exported",)
    args, kwargs = exporter_calls[0]
    assert args[-1] is resolved
    assert kwargs["preview_overrides"] is None


@pytest.mark.parametrize("include_cell_optimization", [False, True])
def test_nanoribbon_export_uses_simplified_schema(
    monkeypatch, aiida_utils, include_cell_optimization
):
    workchain = make_workchain(include_cell_optimization)
    created_objects, previews, structures, session = configure_export_mocks(
        monkeypatch, aiida_utils, workchain
    )

    geometry, bands, dos = aiida_utils.NanoribbonWorkChain_export(
        session,
        "/PROJECT/EXPERIMENT",
        workchain.uuid,
        [],
        "aiida-archive-permid",
    )

    assert bands.type == "BAND_STRUCTURE"
    assert dos.type == "DOS"
    assert bands.props["band_gap_ev"] == pytest.approx(1.2)
    assert dos.props["pdos"] is True
    assert dos.props["projection_description"]
    for simulation in (bands, dos):
        assert simulation.props["method_family"] == "DFT"
        assert simulation.props["method_label"] == "PBE"
        assert simulation.props["method_modifiers"] == ["VDW", "SPIN_COLLINEAR"]
        assert simulation.props["charge"] == -1.0
        assert simulation.props["converged"] is True
        assert simulation.props["total_magnetization_bohr_magneton"] == 0.0
        assert simulation.props[
            "absolute_magnetization_bohr_magneton"
        ] == pytest.approx(0.87)
        assert simulation.props["comments"] == workchain.description
        assert simulation.props["aiida_node"] == "aiida-archive-permid"
        assert simulation.props["executables"] == [
            "executable-pw",
            "executable-projwfc",
        ]
        assert "input_parameters" not in simulation.props
        assert "output_parameters" not in simulation.props

    expected_structure = (
        "optimized-structure" if include_cell_optimization else "input-structure"
    )
    assert bands.parents == [structures[expected_structure]]
    assert dos.parents == [structures[expected_structure]]

    if include_cell_optimization:
        assert geometry.type == "GEOMETRY_OPTIMISATION"
        assert geometry.props["cell_optimization"] is True
        assert geometry.props["cell_constraints"] == "x"
        assert geometry.props["final_energy_hartree"] == pytest.approx(-10.0)
        assert geometry.props["total_magnetization_bohr_magneton"] == 0.0
        assert geometry.props["absolute_magnetization_bohr_magneton"] == pytest.approx(
            0.87
        )
        assert geometry.props["aiida_node"] == "aiida-archive-permid"
        assert geometry.parents == [structures["input-structure"]]
        assert structures["optimized-structure"].parents == [geometry]
        assert geometry.children == [structures["optimized-structure"]]
        assert len(created_objects) == 3
        assert [stem for _, stem in previews] == [
            "band_structure",
            "pdos",
            "optimized_geometry",
        ]
    else:
        assert geometry is None
        assert len(created_objects) == 2
        assert [stem for _, stem in previews] == ["band_structure", "pdos"]


@pytest.mark.parametrize("gallery_supported", [True, False])
def test_new_spm_result_uses_the_existing_gallery_field(
    monkeypatch, aiida_utils, gallery_supported
):
    def get_type(_session, code):
        assert code == "SPM_SIMULATION"
        fields = ["NAME", "ISOVALUES_AU"]
        if gallery_supported:
            fields.append("DEFAULT_OBJECT_VIEW")
        return SimpleNamespace(
            get_property_assignments=lambda: SimpleNamespace(
                df=pd.DataFrame({"code": fields})
            )
        )

    monkeypatch.setattr(aiida_utils.utils, "get_openbis_object_type", get_type)
    monkeypatch.setattr(aiida_utils, "find_existing_simulation_result", lambda *_: None)
    monkeypatch.setattr(aiida_utils, "_upload_preview_content", lambda *_, **__: None)
    monkeypatch.setattr(
        aiida_utils.utils,
        "create_openbis_object",
        lambda _session, type, props, collection, parents: FakeOpenbisObject(
            type, props
        ),
    )

    result = aiida_utils._create_simulation_object(
        object(),
        "collection",
        "SPM_SIMULATION",
        {"name": "STM benzene", "isovalues_au": [1e-7]},
        [],
        object(),
        "spm",
    )

    assert result.props["isovalues_au"] == [1e-7]
    assert result.props.get("default_object_view") == (
        "IMAGING_GALLERY_VIEW" if gallery_supported else None
    )


def test_simulation_identity_is_scoped_to_target_space(monkeypatch, aiida_utils):
    existing = FakeOpenbisObject(
        "DOS",
        {
            "name": "unused",
            "aiida_source_uuid": "source-uuid",
            "aiida_node": "shared-aiida-node",
        },
    )
    existing.collection = "/SPACE/PROJECT/COLLECTION_A"
    publish_dataset(type="ELN_PREVIEW", sample=existing, files=["pdos.png"])
    session = FakeSession({"DOS": [existing]})
    rendered = []
    created = []

    def create(_session, type, props, collection, parents):
        obj = FakeOpenbisObject(type, props)
        obj.collection = collection
        obj.parents = list(parents)
        created.append(obj)
        session.objects.setdefault(type, []).append(obj)
        return obj

    monkeypatch.setattr(aiida_utils.utils, "create_openbis_object", create)
    monkeypatch.setattr(
        aiida_utils,
        "_upload_preview",
        lambda _session, obj, _renderer, stem: (
            rendered.append(True),
            publish_dataset(type="ELN_PREVIEW", sample=obj, files=[stem + ".png"]),
        ),
    )
    properties = {
        "name": "PDOS",
        "aiida_source_uuid": "source-uuid",
        "aiida_node": "shared-aiida-node",
    }

    reused_in_same_space = aiida_utils._create_simulation_object(
        session,
        "/SPACE/OTHER_PROJECT/COLLECTION_B",
        "DOS",
        properties,
        [],
        object(),
        "pdos",
    )
    exported_to_different_space = aiida_utils._create_simulation_object(
        session,
        "/PRIVATE/PROJECT/COLLECTION",
        "DOS",
        properties,
        ["parent"],
        object(),
        "pdos",
    )
    duplicate_properties = aiida_utils._apply_property_overrides(
        properties,
        {aiida_utils._ALLOW_DUPLICATE_SIMULATIONS: True},
        SimpleNamespace(uuid="source-uuid"),
        "pdos",
    )
    duplicated_in_same_space = aiida_utils._create_simulation_object(
        session,
        "/SPACE/OTHER_PROJECT/COLLECTION_B",
        "DOS",
        duplicate_properties,
        ["parent"],
        object(),
        "pdos",
    )

    assert reused_in_same_space is existing
    assert reused_in_same_space._aiidalab_created is False
    assert exported_to_different_space is created[0]
    assert exported_to_different_space._aiidalab_created is True
    assert exported_to_different_space.parents == ["parent"]
    assert exported_to_different_space.props["aiida_node"] == "shared-aiida-node"
    assert duplicated_in_same_space is created[1]
    assert duplicated_in_same_space is not existing
    assert duplicated_in_same_space.props["aiida_node"] == "shared-aiida-node"
    assert (
        aiida_utils._DUPLICATE_SIMULATION_MARKER not in duplicated_in_same_space.props
    )
    assert (
        aiida_utils.find_existing_simulation_result(
            session,
            "/SPACE/OTHER_PROJECT/COLLECTION_B",
            "DOS",
            "source-uuid",
        )
        is duplicated_in_same_space
    )
    assert rendered == [True, True]


def test_simulation_identity_resolves_collection_permid_to_space(aiida_utils):
    existing = FakeOpenbisObject(
        "SPM_SIMULATION",
        {
            "aiida_source_uuid": "source-uuid",
        },
    )
    queried_spaces = []
    publish_dataset(type="ELN_PREVIEW", sample=existing, files=["stm.png"])

    class PermidCollectionSession:
        def get_collection(self, collection_id):
            assert collection_id == "collection-permid"
            return SimpleNamespace(
                project=SimpleNamespace(space=SimpleNamespace(code="SPACE"))
            )

        def get_objects(self, **kwargs):
            queried_spaces.append(kwargs["space"])
            return [existing]

    reused = aiida_utils._create_simulation_object(
        PermidCollectionSession(),
        "collection-permid",
        "SPM_SIMULATION",
        {
            "aiida_source_uuid": "source-uuid",
        },
        [],
        object(),
        "stm",
    )

    assert reused is existing
    assert reused._aiidalab_created is False
    assert queried_spaces == ["SPACE"]


def test_collection_space_code_accepts_collection_identifier(aiida_utils):
    class NoLookupSession:
        def get_collection(self, _collection_id):
            pytest.fail("collection identifiers do not require a server lookup")

    assert (
        aiida_utils._collection_space_code(
            NoLookupSession(), "/SPACE/PROJECT/COLLECTION"
        )
        == "SPACE"
    )


def test_record_openbis_exports_updates_structured_workchain_extra(
    monkeypatch, aiida_utils
):
    class Extras:
        def __init__(self):
            self.values = {}

        def get(self, key, default=None):
            return self.values.get(key, default)

        def set(self, key, value):
            self.values[key] = value

    extras = Extras()
    source = SimpleNamespace(base=SimpleNamespace(extras=extras))
    monkeypatch.setattr(aiida_utils.orm, "load_node", lambda _uuid: source)
    result = FakeOpenbisObject(
        "DOS",
        {
            "aiida_source_uuid": "source-uuid",
        },
    )
    result.collection = "/SPACE/PROJECT/COLLECTION"
    session = FakeSession()

    aiida_utils.record_openbis_exports(session, [result])
    result.permId = "replacement-permid"
    aiida_utils.record_openbis_exports(session, [result])

    records = extras.values[aiida_utils.OPENBIS_EXPORTS_EXTRA]
    assert records == [
        {
            "server": "https://openbis.example",
            "collection": "/SPACE/PROJECT/COLLECTION",
            "object_type": "DOS",
            "result_role": "dos",
            "permid": "replacement-permid",
            "url": "",
        }
    ]


def test_cached_preview_renderer_renders_once_and_copies_bytes(tmp_path, aiida_utils):
    calls = []

    def render(path):
        calls.append(Path(path))
        Path(path).write_bytes(b"shared-preview")

    cached = aiida_utils._cached_preview_renderer(render)
    first = tmp_path / "bands.png"
    second = tmp_path / "pdos.png"
    cached(first)
    cached(second)

    assert calls == [first]
    assert first.read_bytes() == second.read_bytes() == b"shared-preview"


def test_upload_preview_content_uses_user_replacement(
    tmp_path, monkeypatch, aiida_utils
):
    uploaded = []

    def create_dataset(_session, **kwargs):
        path = Path(kwargs["files"][0])
        uploaded.append((kwargs["type"], path.suffix, path.read_bytes()))

    monkeypatch.setattr(aiida_utils.utils, "create_openbis_dataset", create_dataset)
    aiida_utils._write_preview_content(
        object(),
        object(),
        lambda _path: pytest.fail("renderer should not run for a replacement"),
        "pdos",
        preview_override={"name": "chosen.jpg", "content": b"replacement"},
    )

    assert uploaded == [("ELN_PREVIEW", ".jpg", b"replacement")]


def test_upload_preview_content_resamples_with_preserved_aspect_ratio(
    monkeypatch, aiida_utils
):
    from PIL import Image

    source = io.BytesIO()
    Image.new("RGB", (900, 1600), color="white").save(source, format="PNG")
    uploaded = []

    def create_dataset(_session, **kwargs):
        path = Path(kwargs["files"][0])
        uploaded.append(path.read_bytes())

    monkeypatch.setattr(aiida_utils.utils, "create_openbis_dataset", create_dataset)
    aiida_utils._write_preview_content(
        object(),
        object(),
        lambda _path: pytest.fail("renderer should not run for a replacement"),
        "pdos",
        preview_override={"name": "chosen.png", "content": source.getvalue()},
    )

    with Image.open(io.BytesIO(uploaded[0])) as image:
        assert image.size == (281, 500)


def test_render_workchain_preview_suggestions_reports_each_result(
    tmp_path, monkeypatch, aiida_utils
):
    root = SimpleNamespace(uuid="root-uuid")
    target = SimpleNamespace(uuid="target-uuid", process_label="Cp2kPdosWorkChain")

    def render(path):
        Path(path).write_bytes(b"suggested-png")

    monkeypatch.setattr(aiida_utils.orm, "load_node", lambda _uuid: root)
    monkeypatch.setattr(aiida_utils, "_exportable_workchains", lambda _wc: [target])
    monkeypatch.setattr(
        aiida_utils,
        "_preview_definitions",
        lambda _wc: [("pdos", "Projected DOS", "pdos", render)],
    )
    monkeypatch.setattr(
        aiida_utils,
        "_result_property_definitions",
        lambda _wc: {
            "pdos": {
                "object_type": "DOS",
                "properties": {"name": "PDOS result"},
            }
        },
    )

    suggestions = aiida_utils.render_workchain_preview_suggestions(root.uuid)

    assert suggestions == [
        {
            "key": "target-uuid:pdos",
            "source_uuid": "target-uuid",
            "process_label": "Cp2kPdosWorkChain",
            "result_role": "pdos",
            "title": "Projected DOS",
            "object_type": "DOS",
            "properties": {"name": "PDOS result"},
            "name": "pdos.png",
            "content": b"suggested-png",
            "error": None,
        }
    ]


def test_preview_suggestions_skip_rendering_existing_results(
    monkeypatch,
    aiida_utils,
):
    root = SimpleNamespace(uuid="root-uuid")
    target = SimpleNamespace(uuid="target-uuid", process_label="Cp2kPdosWorkChain")
    existing = FakeOpenbisObject(
        "DOS",
        {"name": "Existing PDOS", "aiida_source_uuid": target.uuid},
    )
    existing.collection = "/SPACE/PROJECT/OLD_COLLECTION"
    existing.get_eln_url = lambda: "https://openbis.example/existing"
    publish_dataset(type="ELN_PREVIEW", sample=existing, files=["pdos.png"])
    session = FakeSession({"DOS": [existing]})

    monkeypatch.setattr(aiida_utils.orm, "load_node", lambda _uuid: root)
    monkeypatch.setattr(aiida_utils, "_exportable_workchains", lambda _wc: [target])
    monkeypatch.setattr(
        aiida_utils,
        "_preview_definitions",
        lambda _wc: [
            (
                "pdos",
                "Projected DOS",
                "pdos",
                lambda _path: pytest.fail("existing previews must not be rendered"),
            )
        ],
    )
    monkeypatch.setattr(
        aiida_utils,
        "_result_property_definitions",
        lambda _wc: {
            "pdos": {
                "object_type": "DOS",
                "properties": {
                    "name": "Newly derived PDOS",
                    "aiida_source_uuid": target.uuid,
                },
            }
        },
    )

    suggestions = aiida_utils.render_workchain_preview_suggestions(
        root.uuid,
        openbis_session=session,
        experiment_id="/SPACE/PROJECT/NEW_COLLECTION",
    )

    assert suggestions[0]["content"] is None
    assert suggestions[0]["error"] is None
    assert suggestions[0]["existing"] == {
        "permid": existing.permId,
        "name": "Existing PDOS",
        "url": "https://openbis.example/existing",
    }
    assert suggestions[0]["accessible_existing"] == [
        {
            "permid": existing.permId,
            "name": "Existing PDOS",
            "url": "https://openbis.example/existing",
            "collection": "/SPACE/PROJECT/OLD_COLLECTION",
        }
    ]


def test_reviewed_properties_override_values_but_not_provenance(aiida_utils):
    workchain = SimpleNamespace(uuid="source-uuid")
    properties = {
        "name": "Automatic name",
        "comments": "Automatic comments",
        "projection_description": "Automatic projection",
        "aiida_node": "archive",
    }

    reviewed = aiida_utils._apply_property_overrides(
        properties,
        {
            "source-uuid:pdos": {
                "name": "Reviewed name",
                "comments": "Reviewed comments",
                "projection_description": None,
                "aiida_node": "not-allowed",
            }
        },
        workchain,
        "pdos",
    )

    assert reviewed["name"] == "Reviewed name"
    assert reviewed["comments"] == "Reviewed comments"
    assert "projection_description" not in reviewed
    assert reviewed["aiida_node"] == "archive"


def test_nonfinite_properties_are_omitted_as_whole_fields(aiida_utils):
    workchain = SimpleNamespace(uuid="source-uuid")

    reviewed = aiida_utils._apply_property_overrides(
        {
            "name": "Finite result",
            "fermi_energy_ev": [-1.0, float("nan")],
            "electronic_gap_ev": float("inf"),
            "charge": 0.0,
        },
        None,
        workchain,
        "charge_analysis",
    )

    assert reviewed == {"name": "Finite result", "charge": 0.0}


def test_pybis_eln_url_is_normalized(aiida_utils):
    obj = SimpleNamespace(
        get_eln_url=lambda: "https://openbis.example/webapp/eln-lims/?viewName=example"
    )

    assert aiida_utils._openbis_eln_url(obj) == (
        "https://openbis.example/openbis/webapp/eln-lims/?viewName=example"
    )


def test_duplicate_aiida_nodes_remain_an_explicit_provenance_error(aiida_utils):
    first = FakeOpenbisObject("AIIDA_NODE", {"wfms_uuid": "workflow-uuid"})
    second = FakeOpenbisObject("AIIDA_NODE", {"wfms_uuid": "workflow-uuid"})
    session = FakeSession({"AIIDA_NODE": [first, second]})

    with pytest.raises(
        aiida_utils.recovery.ExportVerificationError,
        match="Multiple AIIDA_NODE objects reference workflow-uuid",
    ):
        aiida_utils.find_aiida_archive(session, "workflow-uuid")


def test_mark_export_result_bypasses_pybis_attribute_validation(aiida_utils):
    class PybisLikeObject:
        def __setattr__(self, name, value):
            raise ValueError(f"No such pyBIS attribute: {name}")

    obj = PybisLikeObject()
    result = aiida_utils._mark_export_result(obj, created=True)

    assert result is obj
    assert obj._aiidalab_created is True


def make_npz_bytes(**arrays):
    buffer = io.BytesIO()
    np.savez(buffer, **arrays)
    return buffer.getvalue()


class FakeRepository:
    def __init__(self, text_files=None, object_names=None):
        self.text_files = dict(text_files or {})
        self.object_names = list(object_names or self.text_files)

    def open(self, filename, mode="r"):
        import io

        if filename not in self.text_files:
            raise FileNotFoundError(filename)
        value = self.text_files[filename]
        if "b" in mode:
            value = value if isinstance(value, bytes) else value.encode()
            return _ClosingBuffer(io.BytesIO(value))
        return _ClosingBuffer(io.StringIO(value))

    def list_object_names(self):
        return list(self.object_names)


class _ClosingBuffer:
    def __init__(self, buffer):
        self.buffer = buffer

    def __enter__(self):
        return self.buffer

    def __exit__(self, *_args):
        self.buffer.close()


def make_cp2k_scf_workchain(include_bader=True, include_unfolding=False):
    output_text = """
                     Mulliken Population Analysis
                           Hirshfeld Charges
 LOWDIN POPULATION ANALYSIS
 Fermi Energy [eV] :   -9.320618
 HOMO - LUMO gap [eV] :   11.176662
"""
    structure = SimpleNamespace(
        uuid="methane-structure",
        get_formula=lambda: "CH4",
    )
    outputs = {
        "output_parameters": FakeDict(
            {
                "dft_type": "RKS",
                "energy": -8.076608987239,
                "energy_units": "a.u.",
                "printed_bandgap_spin1_ev": 11.176662,
                "motion_step_info": {"scf_converged": [True]},
            }
        ),
        "retrieved": SimpleNamespace(
            base=SimpleNamespace(repository=FakeRepository({"aiida.out": output_text}))
        ),
    }
    if include_bader:
        outputs["bader_retrieved"] = SimpleNamespace(
            base=SimpleNamespace(
                repository=FakeRepository(
                    {
                        "ACF.dat": b"bader charges",
                        "AVF.dat": b"bader volumes",
                        "BCF.dat": b"bader distances",
                    }
                )
            )
        )
    if include_unfolding:
        outputs["unfolding_retrieved"] = SimpleNamespace(
            base=SimpleNamespace(
                repository=FakeRepository(
                    {
                        "unfolding_bands.npz": make_npz_bytes(
                            supercell_matrix=[[2, 0, 0], [0, 2, 0], [0, 0, 1]],
                            path_labels=["G", "K", "M", "G"],
                            path_k_indices=[0, 1],
                            path_x=[0.0, 1.0],
                            ref_energy_ev=-5.0,
                            evals_ev_spin_0=[-6.0, -4.0],
                            weights_spin_0=[[1.0, 0.2], [0.4, 0.8]],
                            x_ticks=[0.0, 1.0],
                            x_tick_labels=["G", "K"],
                        )
                    }
                )
            )
        )
    return SimpleNamespace(
        uuid="cp2k-scf-uuid",
        process_label="Cp2kScfWorkChain",
        description="1001 test Bader charges",
        is_finished_ok=True,
        inputs=SimpleNamespace(
            structure=structure,
            cp2k_code=SimpleNamespace(description="CP2K"),
            dft_params=FakeDict(
                {
                    "charge": 0,
                    "multiplicity": 1,
                    "uks": False,
                    "vdw": True,
                    "xc_functional": "PBE",
                }
            ),
            unfolding_path=SimpleNamespace(value="G-K-M-G"),
        ),
        outputs=SimpleNamespace(**outputs),
        called_descendants=[],
    )


def make_cp2k_geo_opt_workchain():
    workchain = make_cp2k_scf_workchain(include_bader=False)
    workchain.uuid = "cp2k-geo-opt-uuid"
    workchain.process_label = "Cp2kGeoOptWorkChain"
    workchain.label = "CP2K_GeoOpt"
    workchain.inputs.code = workchain.inputs.cp2k_code
    workchain.inputs.sys_params = FakeDict({"constraints": []})
    workchain.outputs.output_structure = SimpleNamespace(
        uuid="optimized-methane-structure",
        get_formula=lambda: "CH4",
    )
    output_parameters = workchain.outputs.output_parameters.get_dict()
    output_parameters["motion_step_info"] = {
        "scf_converged": [True],
        "max_grad_au": [0.01],
        "step": [3],
    }
    workchain.outputs.retrieved = SimpleNamespace(
        base=SimpleNamespace(
            repository=FakeRepository(
                {
                    "aiida.out": """
 !------------------------------!
                     Mulliken Population Analysis
 # Atom  Element  Net charge
      1  C       -0.30
 !------------------------------!
 !------------------------------!
                           Hirshfeld Charges
 # Atom  Element  Net charge
      1  C       -0.10
 !------------------------------!
"""
                }
            )
        )
    )
    return workchain


def make_cp2k_pdos_workchain():
    structure = SimpleNamespace(uuid="pdos-structure", get_formula=lambda: "C2H2")
    retrieved = SimpleNamespace(
        base=SimpleNamespace(
            repository=FakeRepository(
                {
                    "aiida.out": (
                        "Fermi Energy [eV] : -2.0\nFermi Energy [eV] : -1.5\n"
                    ),
                    "aiida-ALPHA_k1-1.pdos": (
                        "# Projected DOS for atomic kind C\n"
                        "1 -0.20 1.0 1.0 2.0\n"
                        "2  0.10 0.0 3.0 4.0\n"
                    ),
                    "aiida-BETA_k1-1.pdos": (
                        "# Projected DOS for atomic kind C\n"
                        "1 -0.20 1.0 0.5 1.0\n"
                        "2  0.10 0.0 1.5 2.0\n"
                    ),
                    "aiida-ALPHA_list1-1.pdos": (
                        "# User-selected projection\n1 -0.20 1.0 9.0\n"
                    ),
                }
            )
        )
    )
    output_parameters = FakeDict(
        {
            "dft_type": "UKS",
            "bandgap_spin1_au": 0.1,
            "bandgap_spin2_au": 0.2,
            "eigen_spin1_au": [-0.2, -0.1],
            "eigen_spin2_au": [-0.2, -0.05],
        }
    )
    diag = SimpleNamespace(
        pk=2,
        ctime="2026-01-02",
        process_label="Cp2kDiagWorkChain",
        inputs=SimpleNamespace(
            structure=structure,
            dft_params=FakeDict(
                {
                    "charge": -1,
                    "multiplicity": 2,
                    "uks": True,
                    "vdw": True,
                    "xc_functional": "PBE0",
                }
            ),
        ),
        outputs=SimpleNamespace(
            output_parameters=output_parameters,
            retrieved=retrieved,
        ),
    )
    return SimpleNamespace(
        pk=1,
        uuid="cp2k-pdos-uuid",
        process_label="Cp2kPdosWorkChain",
        description="acetylene PDOS with overlap",
        is_finished_ok=True,
        inputs=SimpleNamespace(
            structure=structure,
            cp2k_code=SimpleNamespace(description="CP2K"),
            dft_params=FakeDict({"charges": {"all": -1}}),
            pdos_lists=SimpleNamespace(get_list=lambda: [["1..2", "molecule"]]),
            do_overlap=SimpleNamespace(value=True),
        ),
        outputs=SimpleNamespace(slab_retrieved=retrieved),
        called_descendants=[diag],
    )


def test_cp2k_pdos_properties_use_full_system_data(aiida_utils):
    workchain = make_cp2k_pdos_workchain()

    properties = aiida_utils._cp2k_pdos_property_definition(
        workchain,
        aiida_node_id="archive-permid",
        executable_ids=["cp2k-executable", "overlap-executable"],
    )["pdos"]["properties"]

    assert properties["name"].startswith("PDOS C2H2")
    assert properties["charge"] == pytest.approx(-1.0)
    assert properties["spin_multiplicity"] == 2
    assert properties["method_label"] == "PBE0"
    assert properties["method_modifiers"] == ["HYBRID", "VDW", "SPIN_COLLINEAR"]
    assert properties["fermi_energy_ev"] == pytest.approx([-2.0, -1.5])
    assert properties["electronic_gap_ev"] == pytest.approx(
        [0.1 * aiida_utils.Hartree, 0.2 * aiida_utils.Hartree]
    )
    assert properties["energy_min_ev"] < properties["energy_max_ev"]
    assert "molecule (1..2)" in properties["projection_description"]
    assert "overlap analysis is also included" in properties["projection_description"]
    assert properties["executables"] == [
        "cp2k-executable",
        "overlap-executable",
    ]
    assert properties["aiida_node"] == "archive-permid"


def test_cp2k_pdos_export_creates_one_dos_object(monkeypatch, aiida_utils):
    workchain = make_cp2k_pdos_workchain()
    monkeypatch.setattr(
        aiida_utils,
        "_workchain_codes",
        lambda _workchain: [
            SimpleNamespace(label="cp2k", full_label="cp2k@localhost"),
            SimpleNamespace(label="overlap", full_label="overlap@localhost"),
        ],
    )
    created, previews, structures, session = configure_export_mocks(
        monkeypatch, aiida_utils, workchain
    )

    exported = aiida_utils.Cp2kPdosWorkChain_export(
        session,
        "/PROJECT/EXPERIMENT",
        workchain.uuid,
        [],
        "archive-permid",
        executable_ids=["cp2k-executable", "overlap-executable"],
    )

    assert [obj.type for obj in created] == ["DOS"]
    assert exported.parents == [structures["pdos-structure"]]
    assert exported.props["pdos"] is True
    assert exported._aiidalab_result_role == "pdos"
    assert [stem for _obj, stem in previews] == ["cp2k_pdos"]
    assert aiida_utils.workchain_exporters["Cp2kPdosWorkChain"] is (
        aiida_utils.Cp2kPdosWorkChain_export
    )


def make_qe_banduppy_workchain():
    structure = SimpleNamespace(
        uuid="mos2-supercell",
        get_formula=lambda: "MoS2",
    )
    archive = make_npz_bytes(
        unfolded_bandstructure=[
            [0.0, 0.0, -4.0, 1.0],
            [0.0, 0.0, -2.0, 0.5],
            [1.0, 1.0, -3.5, 0.7],
            [1.0, 1.0, -2.5, 0.8],
        ],
        kline=[0.0, 1.0],
        special_labels=json.dumps({"0": "G", "1": "M"}),
        supercell_matrix=[[6, 0, 0], [0, 6, 0], [0, 0, 1]],
        fermi_energy=-3.0,
    )
    return SimpleNamespace(
        uuid="qe-banduppy-uuid",
        process_label="QeBanduppyUnfoldingWorkChain",
        description="charged MoS2 unfolding",
        is_finished_ok=True,
        inputs=SimpleNamespace(
            structure=structure,
            parameters=FakeDict(
                {"SYSTEM": {"tot_charge": -1.0, "vdw_corr": "grimme-d3"}}
            ),
            unfolding_parameters=FakeDict(
                {
                    "supercell_matrix": [[6, 0, 0], [0, 6, 0], [0, 0, 1]],
                    "labels": ["G", "M", "K", "G"],
                }
            ),
        ),
        outputs=SimpleNamespace(
            reference_bands_parameters=FakeDict(
                {
                    "dft_exchange_correlation": "PBE",
                    "lsda": True,
                    "non_colinear_calculation": False,
                }
            ),
            banduppy_retrieved=SimpleNamespace(
                base=SimpleNamespace(
                    repository=FakeRepository({"unfolding_bands.npz": archive})
                )
            ),
        ),
        called_descendants=[],
    )


def test_qe_banduppy_properties_use_common_unfolding_schema(aiida_utils):
    definition = aiida_utils._qe_banduppy_property_definition(
        make_qe_banduppy_workchain(),
        aiida_node_id="archive-permid",
        executable_ids=["pw-executable", "banduppy-executable"],
    )["band_unfolding"]

    properties = definition["properties"]
    assert definition["object_type"] == "BAND_UNFOLDING"
    assert properties["unfolding_implementation"] == "BANDUPPY"
    assert properties["charge"] == pytest.approx(-1.0)
    assert properties["method_modifiers"] == ["VDW", "SPIN_COLLINEAR"]
    assert json.loads(properties["supercell_matrix"]) == [
        [6, 0, 0],
        [0, 6, 0],
        [0, 0, 1],
    ]
    assert properties["k_path"] == "G-M-K-G"
    assert properties["fermi_energy_ev"] == pytest.approx([-3.0])
    assert properties["energy_min_ev"] == pytest.approx(-1.0)
    assert properties["energy_max_ev"] == pytest.approx(1.0)
    assert properties["executables"] == [
        "pw-executable",
        "banduppy-executable",
    ]


@pytest.mark.parametrize(
    "workchain",
    [
        make_cp2k_scf_workchain(include_bader=False, include_unfolding=True),
        make_qe_banduppy_workchain(),
    ],
)
def test_unfolding_preview_supports_cp2k_and_banduppy(aiida_utils, tmp_path, workchain):
    output = tmp_path / f"{workchain.process_label}.png"
    aiida_utils._render_unfolding_preview(workchain, output)
    assert output.is_file()
    assert output.stat().st_size > 0


def test_qe_banduppy_export_uses_input_supercell_as_parent(monkeypatch, aiida_utils):
    workchain = make_qe_banduppy_workchain()
    created, previews, structures, session = configure_export_mocks(
        monkeypatch, aiida_utils, workchain
    )

    result = aiida_utils.QeBanduppyUnfoldingWorkChain_export(
        session,
        "/PROJECT/EXPERIMENT",
        workchain.uuid,
        [],
        "archive-permid",
        executable_ids=["pw-executable", "banduppy-executable"],
    )

    assert [obj.type for obj in created] == ["BAND_UNFOLDING"]
    assert result.parents == [structures["mos2-supercell"]]
    assert result.props["aiida_node"] == "archive-permid"
    assert [stem for _obj, stem in previews] == ["band_unfolding"]


def test_cp2k_fermi_and_gap_values_preserve_spin_channels(aiida_utils):
    output = """
 Fermi Energy [eV] :   -5.169447
 Fermi Energy [eV] :   -5.145157
"""
    parameters = {
        "dft_type": "UKS",
        "bandgap_spin1_au": 0.1,
        "bandgap_spin2_au": 0.2,
    }

    assert aiida_utils._cp2k_fermi_energies(parameters, output) == [
        -5.169447,
        -5.145157,
    ]
    assert aiida_utils._cp2k_electronic_gaps(parameters) == pytest.approx(
        [0.1 * aiida_utils.Hartree, 0.2 * aiida_utils.Hartree]
    )


def test_cp2k_scf_properties_detect_real_charge_outputs(monkeypatch, aiida_utils):
    workchain = make_cp2k_scf_workchain()
    codes = [
        SimpleNamespace(label="bader", full_label="bader@localhost"),
        SimpleNamespace(label="cp2k", full_label="cp2k@localhost"),
    ]
    monkeypatch.setattr(aiida_utils, "_workchain_codes", lambda _workchain: codes)

    definitions = aiida_utils._cp2k_scf_property_definitions(
        workchain,
        aiida_node_id="archive-permid",
        executable_ids=["bader-executable", "cp2k-executable"],
    )

    assert list(definitions) == ["energy_calculation", "charge_analysis"]
    energy = definitions["energy_calculation"]["properties"]
    charge = definitions["charge_analysis"]["properties"]
    assert energy["name"].startswith("Energy calculation CH4")
    assert energy["total_energy_hartree"] == pytest.approx(-8.076608987239)
    assert energy["fermi_energy_ev"] == pytest.approx([-9.320618])
    assert energy["electronic_gap_ev"] == pytest.approx([11.176662])
    assert energy["executables"] == ["cp2k-executable"]
    assert energy["converged"] is True
    assert charge["name"].startswith("Post-SCF charge analysis with Bader CH4")
    assert charge["charge_analysis_method"] == ("Mulliken; Hirshfeld; Löwdin; Bader")
    assert charge["executables"] == ["cp2k-executable", "bader-executable"]
    assert charge["aiida_node"] == "archive-permid"
    assert "total_energy_hartree" not in charge


def test_cp2k_charge_analysis_extract_keeps_final_complete_tables(aiida_utils):
    output = """
 !------------------------------!
                     Mulliken Population Analysis
 # Atom  Element  Net charge
      1  C       -0.20
 !------------------------------!
 unrelated output
 !------------------------------!
                           Hirshfeld Charges
 # Atom  Element  Net charge
      1  C       -0.10
 !------------------------------!
 later output
 !------------------------------!
                     Mulliken Population Analysis
 # Atom  Element  Net charge
      1  C       -0.30
 !------------------------------!
"""

    extract = aiida_utils._cp2k_charge_analysis_extract(output)

    assert "-0.30" in extract
    assert "-0.20" not in extract
    assert "-0.10" in extract
    assert "unrelated output" not in extract
    assert "later output" not in extract


def test_cp2k_charge_analysis_files_include_bader_results(aiida_utils, tmp_path):
    workchain = make_cp2k_scf_workchain()

    files = aiida_utils._cp2k_charge_analysis_files(workchain, tmp_path)

    assert [path.name for path in files] == [
        "cp2k_charge_analysis.txt",
        "ACF.dat",
        "AVF.dat",
        "BCF.dat",
    ]
    assert (tmp_path / "ACF.dat").read_bytes() == b"bader charges"


def test_cp2k_scf_properties_add_unfolding_band_without_duplicate_arrays(
    monkeypatch, aiida_utils
):
    workchain = make_cp2k_scf_workchain(include_bader=False, include_unfolding=True)
    codes = [
        SimpleNamespace(label="cp2k", full_label="cp2k@localhost"),
        SimpleNamespace(label="cp2k-unfolding", full_label="cp2k-unfolding@localhost"),
    ]
    monkeypatch.setattr(aiida_utils, "_workchain_codes", lambda _workchain: codes)

    definitions = aiida_utils._cp2k_scf_property_definitions(
        workchain,
        aiida_node_id="archive-permid",
        executable_ids=["cp2k-executable", "unfolding-executable"],
    )

    definition = definitions["band_unfolding"]
    band = definition["properties"]
    assert definition["object_type"] == "BAND_UNFOLDING"
    assert band["unfolding_implementation"] == "CP2K_SPARSE_AO"
    assert band["spin_multiplicity"] == 1
    assert json.loads(band["supercell_matrix"]) == [
        [2, 0, 0],
        [0, 2, 0],
        [0, 0, 1],
    ]
    assert band["k_path"] == "G-K-M-G"
    assert band["fermi_energy_ev"] == pytest.approx([-9.320618])
    assert band["energy_min_ev"] == pytest.approx(-1.0)
    assert band["energy_max_ev"] == pytest.approx(1.0)
    assert band["executables"] == [
        "cp2k-executable",
        "unfolding-executable",
    ]
    assert "unfolding_bands" not in band
    assert "unfolding_projections" not in band


def test_cp2k_scf_export_links_charge_to_structure_and_energy(monkeypatch, aiida_utils):
    workchain = make_cp2k_scf_workchain()
    codes = [
        SimpleNamespace(label="bader", full_label="bader@localhost"),
        SimpleNamespace(label="cp2k", full_label="cp2k@localhost"),
    ]
    monkeypatch.setattr(aiida_utils, "_workchain_codes", lambda _workchain: codes)
    created, previews, structures, session = configure_export_mocks(
        monkeypatch, aiida_utils, workchain
    )
    datasets = []

    def create_dataset(_session, **kwargs):
        datasets.append(
            (
                kwargs["type"],
                kwargs["sample"],
                {Path(path).name: Path(path).read_bytes() for path in kwargs["files"]},
            )
        )
        publish_dataset(_session, **kwargs)

    monkeypatch.setattr(aiida_utils.utils, "create_openbis_dataset", create_dataset)

    energy, charge = aiida_utils.Cp2kScfWorkChain_export(
        session,
        "/PROJECT/EXPERIMENT",
        workchain.uuid,
        [],
        "archive-permid",
        executable_ids=["bader-executable", "cp2k-executable"],
    )

    assert [obj.type for obj in created] == [
        "ENERGY_CALCULATION",
        "CHARGE_ANALYSIS",
    ]
    assert energy.parents == [structures["methane-structure"]]
    assert charge.parents == [structures["methane-structure"], energy]
    assert "aiida_result_role" not in charge.props
    assert charge._aiidalab_result_role == "charge_analysis"
    assert [stem for _, stem in previews] == [
        "energy_calculation",
        "charge_analysis",
    ]
    assert len(datasets) == 1
    assert datasets[0][0] == "RAW_DATA"
    assert datasets[0][1] is charge
    assert set(datasets[0][2]) == {
        "cp2k_charge_analysis.txt",
        "ACF.dat",
        "AVF.dat",
        "BCF.dat",
    }


def test_cp2k_geo_opt_export_adds_final_charge_analysis(
    monkeypatch,
    aiida_utils,
):
    workchain = make_cp2k_geo_opt_workchain()
    codes = [SimpleNamespace(label="cp2k", full_label="cp2k@localhost")]
    monkeypatch.setattr(aiida_utils, "_workchain_codes", lambda _workchain: codes)
    created, previews, structures, session = configure_export_mocks(
        monkeypatch, aiida_utils, workchain
    )
    datasets = []

    def create_dataset(_session, **kwargs):
        datasets.append(
            (
                kwargs["type"],
                kwargs["sample"],
                {Path(path).name: Path(path).read_text() for path in kwargs["files"]},
            )
        )
        publish_dataset(_session, **kwargs)

    monkeypatch.setattr(aiida_utils.utils, "create_openbis_dataset", create_dataset)

    geometry, charge = aiida_utils.Cp2kGeoOptWorkChain_export(
        session,
        "/PROJECT/EXPERIMENT",
        workchain.uuid,
        [],
        "archive-permid",
        executable_ids=["cp2k-executable"],
    )

    assert [obj.type for obj in created] == [
        "GEOMETRY_OPTIMISATION",
        "CHARGE_ANALYSIS",
    ]
    assert geometry.parents == [structures["methane-structure"]]
    assert charge.parents == [structures["optimized-methane-structure"], geometry]
    assert charge.props["name"].startswith("Final geometry population analysis CH4")
    assert charge.props["charge_analysis_method"] == "Mulliken; Hirshfeld"
    assert charge.props["aiida_node"] == "archive-permid"
    assert charge.props["executables"] == ["cp2k-executable"]
    assert [stem for _obj, stem in previews] == [
        "optimized_geometry",
        "charge_analysis",
    ]
    assert len(datasets) == 1
    assert datasets[0][0] == "RAW_DATA"
    assert datasets[0][1] is charge
    assert set(datasets[0][2]) == {"cp2k_charge_analysis.txt"}
    assert "-0.30" in datasets[0][2]["cp2k_charge_analysis.txt"]
    assert "-0.10" in datasets[0][2]["cp2k_charge_analysis.txt"]


def test_cp2k_geo_opt_preview_definitions_include_charge_analysis(aiida_utils):
    workchain = make_cp2k_geo_opt_workchain()

    roles = [
        definition[0] for definition in aiida_utils._preview_definitions(workchain)
    ]

    assert roles == ["geometry_optimization", "charge_analysis"]


class FakeArray:
    def __init__(self, **arrays):
        self.arrays = arrays

    def get_array(self, name):
        return self.arrays[name]


def _mep_structure(uuid):
    return SimpleNamespace(uuid=uuid, get_formula=lambda: "CH4")


def _mep_inputs(**extra):
    values = {
        "code": SimpleNamespace(description="CP2K"),
        "dft_params": FakeDict({"charge": 0, "vdw": True, "xc_functional": "PBE"}),
        "sys_params": FakeDict(
            {
                "colvars": "distance atoms 1 2",
                "colvars_targets": [1.2],
                "colvars_increments": [0.05],
                "constraints": ("collective 1 [eV/angstrom^2] 40 [angstrom] 1.095"),
            }
        ),
    }
    values.update(extra)
    return SimpleNamespace(**values)


def test_replica_chain_mep_properties(aiida_utils):
    structures = {
        "initial_scf": _mep_structure("initial"),
        "step_0001": _mep_structure("middle"),
        "step_0002": _mep_structure("final"),
    }
    details = {
        "initial_scf": FakeDict(
            {
                "output_parameters": {
                    "energy_scf": -8.076609,
                    "energy_units": "a.u.",
                },
                "cvs_actual": [1.095],
            }
        ),
        "step_0001": FakeDict(
            {
                "output_parameters": {
                    "energy_scf": -8.075873,
                    "energy_units": "a.u.",
                },
                "cvs_actual": [1.132],
            }
        ),
        "step_0002": FakeDict(
            {
                "output_parameters": {
                    "energy_scf": -8.073712,
                    "energy_units": "a.u.",
                },
                "cvs_actual": [1.171],
            }
        ),
    }
    workchain = SimpleNamespace(
        uuid="replica-uuid",
        process_label="Cp2kReplicaWorkChain",
        description="1001 gas phase replica chain",
        is_finished_ok=True,
        inputs=_mep_inputs(structure=structures["initial_scf"]),
        outputs=SimpleNamespace(
            structures=SimpleNamespace(**structures),
            details=SimpleNamespace(**details),
        ),
    )

    definition = aiida_utils._cp2k_mep_property_definition(workchain)[
        "minimum_energy_path"
    ]
    properties = definition["properties"]

    assert definition["object_type"] == "MINIMUM_ENERGY_PATH"
    assert properties["mep_method"] == "REPLICA_CHAIN"
    assert properties["relative_energies_ev"][0] == pytest.approx(0.0)
    assert properties["forward_barrier_ev"] == pytest.approx(
        (8.076609 - 8.073712) * aiida_utils.Hartree
    )
    assert properties["backward_barrier_ev"] == pytest.approx(0.0)
    assert properties["number_of_images"] == 3
    assert '"actual_values"' in properties["collective_variables"]
    assert properties["constraints_description"].startswith("collective 1")


def test_neb_mep_properties_and_endpoints(monkeypatch, aiida_utils):
    initial = _mep_structure("initial")
    final = _mep_structure("final")
    workchain = SimpleNamespace(
        uuid="neb-uuid",
        process_label="Cp2kNebWorkChain",
        description="1001 gas phase CI-NEB",
        is_finished_ok=True,
        inputs=_mep_inputs(
            structure=initial,
            replicas=SimpleNamespace(replica_001=final),
            neb_params=FakeDict({"band_type": "CI-NEB"}),
        ),
        outputs=SimpleNamespace(
            replica_energies=FakeArray(
                energies=[
                    [-8.0, -7.9, -7.8, -7.7],
                    [-8.076609, -8.076211, -8.076182, -8.073712],
                ]
            ),
            replica_distances=FakeArray(
                distances=[
                    [0.0, 0.2, 0.2, 0.2],
                    [0.0, 0.1, 0.2, 0.3],
                ]
            ),
        ),
    )

    definition = aiida_utils._cp2k_mep_property_definition(workchain)[
        "minimum_energy_path"
    ]
    properties = definition["properties"]
    endpoints = aiida_utils._neb_input_endpoints(workchain)

    assert endpoints == (initial, final)
    assert properties["mep_method"] == "NEB"
    assert properties["neb_variant"] == "CI_NEB"
    assert properties["relative_energies_ev"] == pytest.approx(
        [
            0.0,
            0.000398 * aiida_utils.Hartree,
            0.000427 * aiida_utils.Hartree,
            0.002897 * aiida_utils.Hartree,
        ]
    )
    assert properties["forward_barrier_ev"] == pytest.approx(
        0.002897 * aiida_utils.Hartree
    )
    assert properties["backward_barrier_ev"] == pytest.approx(0.0)


@pytest.mark.parametrize("stored", [("old", "direct"), ("old",), ()])
def test_chained_restart_links_direct_source_only(monkeypatch, aiida_utils, stored):
    def path(uid, previous=None):
        return SimpleNamespace(
            uuid=uid,
            process_label="Cp2kNebWorkChain",
            inputs=SimpleNamespace(restart_from=SimpleNamespace(value=previous)),
        )

    nodes = {"old": path("old"), "direct": path("direct", "old")}
    current = path("current", "direct")
    monkeypatch.setattr(aiida_utils.orm, "load_node", nodes.__getitem__)
    monkeypatch.setattr(aiida_utils, "_collection_space_code", lambda *_: "SPACE")
    queries = []

    def objects(type, space, where):
        uid = where["AIIDA_SOURCE_UUID"]
        queries.append(uid)
        return [uid] if uid in stored else []

    session = SimpleNamespace(get_objects=objects)
    result = aiida_utils._preceding_mep_objects(session, "experiment", current)
    assert queries == ["direct"]
    assert result == (["direct"] if "direct" in stored else [])


def test_old_mep_links_require_review_without_mutation(aiida_utils):
    older, direct, current = [
        FakeOpenbisObject("MINIMUM_ENERGY_PATH") for _ in range(3)
    ]
    current.parents = [direct, older]
    with pytest.raises(ValueError, match="different MEP predecessor"):
        aiida_utils.validate_existing_mep_parents(None, current, [direct])
    assert current.parents == [direct, older]


def test_replica_chain_export_links_only_endpoints_and_preceding_mep(
    monkeypatch, aiida_utils
):
    initial = _mep_structure("initial")
    middle = _mep_structure("middle")
    final = _mep_structure("final")
    details = SimpleNamespace(
        initial_scf=FakeDict(
            {
                "output_parameters": {
                    "energy_scf": -8.0,
                    "energy_units": "a.u.",
                },
                "cvs_actual": [1.0],
            }
        ),
        step_0001=FakeDict(
            {
                "output_parameters": {
                    "energy_scf": -7.9,
                    "energy_units": "a.u.",
                },
                "cvs_actual": [1.1],
            }
        ),
        step_0002=FakeDict(
            {
                "output_parameters": {
                    "energy_scf": -7.8,
                    "energy_units": "a.u.",
                },
                "cvs_actual": [1.2],
            }
        ),
    )
    workchain = SimpleNamespace(
        uuid="replica-export-uuid",
        process_label="Cp2kReplicaWorkChain",
        description="replica export",
        is_finished_ok=True,
        inputs=_mep_inputs(structure=initial),
        outputs=SimpleNamespace(
            details=details,
            structures=SimpleNamespace(
                initial_scf=initial,
                step_0001=middle,
                step_0002=final,
            ),
        ),
    )
    created, _previews, structures, session = configure_export_mocks(
        monkeypatch, aiida_utils, workchain
    )
    predecessor = FakeOpenbisObject("MINIMUM_ENERGY_PATH")
    monkeypatch.setattr(
        aiida_utils,
        "_preceding_mep_objects",
        lambda *_args: [predecessor],
    )

    exported = aiida_utils.Cp2kMepWorkChain_export(
        session,
        "/SPACE/PROJECT/COLLECTION",
        workchain.uuid,
        [],
        "archive-permid",
        executable_ids=["cp2k-executable"],
    )

    assert exported is created[0]
    assert exported.parents == [structures["initial"], structures["final"], predecessor]
    assert "aiida_result_role" not in exported.props
    assert exported._aiidalab_result_role == "minimum_energy_path"


def test_spm_series_summary_preserves_all_modes_and_values(aiida_utils):
    general_info = {
        "energies": [-1.0, -0.5, 2.0e-15],
        "cell_vectors": [[2.0, 0.0, 0.0], [0.0, 3.0, 0.0], [0.0, 0.0, 4.0]],
    }
    series = [
        {"type": "const-height sts", "height": 4.0, "p_tip_ratio": 0.0},
        {"type": "const-height stm", "height": 6.0, "p_tip_ratio": 0.0},
        {"type": "const-isovalue stm", "isovalue": 1.0e-7},
    ]

    properties = aiida_utils._series_summary(
        [general_info], series, include_bias_voltages=True
    )

    assert properties["spm_mode"] == ["STM", "STS"]
    assert properties["image_modes"] == [
        "CONSTANT_HEIGHT",
        "CONSTANT_ISOVALUE",
    ]
    assert properties["bias_voltages_v"] == [-1.0, -0.5, 0.0]
    assert properties["heights_angstrom"] == [4.0, 6.0]
    assert properties["isovalues_au"] == [1.0e-7]
    assert properties["p_tip_ratios"] == [0.0]
    assert properties["tip_model"] == "100% s"
    assert properties["scan_area_angstrom2"] == pytest.approx(6.0 * aiida_utils.Bohr**2)


def test_tip_model_summary_reports_each_exact_s_p_mixture(aiida_utils):
    assert aiida_utils._tip_model_summary([0.0]) == "100% s"
    assert aiida_utils._tip_model_summary([1.0]) == "100% p"
    assert aiida_utils._tip_model_summary([0.8]) == "20% s + 80% p"
    assert aiida_utils._tip_model_summary([0.0, 0.8, 1.0]) == (
        "100% s; 20% s + 80% p; 100% p"
    )


def test_orbital_spm_metadata_keeps_orbital_energies_separate(aiida_utils):
    general = np.array(
        {
            "energies": [-5.0, 1.5],
            "cell_vectors": np.eye(3),
        },
        dtype=object,
    )
    series = np.array(
        [
            {"type": "const-height orbital", "height": 3.0},
            {"type": "const-height sts", "height": 3.0},
            {"type": "const-isovalue stm", "isovalue": 1.0e-7},
        ],
        dtype=object,
    )
    descendant = SimpleNamespace(
        outputs=SimpleNamespace(
            retrieved=SimpleNamespace(
                base=SimpleNamespace(
                    repository=FakeRepository(
                        {
                            "orb.npz": make_npz_bytes(
                                s0_orb_general_info=general,
                                s0_orb_series_info=series,
                                s0_orb_series_data=np.zeros((3, 2, 2, 2)),
                            )
                        }
                    )
                )
            )
        )
    )
    workchain = SimpleNamespace(
        process_label="Cp2kOrbitalsWorkChain",
        called_descendants=[descendant],
    )

    properties = aiida_utils._cp2k_spm_result_metadata(workchain)

    assert properties["spm_mode"] == ["ORBITALS", "STM", "STS"]
    assert properties["orbital_energies_ev"] == [-5.0, 1.5]
    assert "bias_voltages_v" not in properties


def test_afm_spm_metadata_uses_absolute_grid_coordinates(aiida_utils):
    workchain = SimpleNamespace(
        process_label="Cp2kAfmWorkChain",
        inputs=SimpleNamespace(
            ppafm_params=FakeDict(
                {
                    "gridA": [8.0, 0.0, 0.0],
                    "gridB": [1.0, 10.0, 0.0],
                    "scanMin": [0.0, 0.0, 13.0],
                    "scanMax": [8.0, 10.0, 18.0],
                    "scanStep": [0.1, 0.1, 0.2],
                    "Amplitude": 1.4,
                    "probeType": "O",
                    "charge": -0.03,
                    "tip": "s",
                }
            )
        ),
    )

    properties = aiida_utils._cp2k_spm_result_metadata(workchain)

    assert properties["spm_mode"] == ["AFM"]
    assert properties["image_modes"] == ["THREE_DIMENSIONAL_GRID"]
    assert properties["scan_area_angstrom2"] == pytest.approx(80.0)
    assert properties["afm_scan_z_min_angstrom"] == pytest.approx(13.0)
    assert properties["afm_scan_z_max_angstrom"] == pytest.approx(18.0)
    assert properties["afm_scan_z_step_angstrom"] == pytest.approx(0.2)
    assert "heights_angstrom" not in properties
    assert properties["tip_model"] == "Probe-particle AFM; s tip; O probe"


def test_stm_preview_selects_available_maps_near_plus_and_minus_half_volt(
    monkeypatch, aiida_utils
):
    energies = np.asarray([-1.0, -0.48, 0.0, 0.52, 1.0])
    data = np.arange(20, dtype=float).reshape((1, 5, 2, 2))
    monkeypatch.setattr(
        aiida_utils,
        "_stm_archive_metadata",
        lambda _workchain: (
            {"energies": energies},
            [{"type": "const-height stm", "height": 4.0}],
            data,
        ),
    )

    panels = aiida_utils._spm_preview_panels(
        SimpleNamespace(process_label="Cp2kStmWorkChain")
    )

    assert len(panels) == 2
    assert "-0.48 V" in panels[0]["title"]
    assert "+0.52 V" in panels[1]["title"]
    assert all(panel["cmap"] == "gist_heat" for panel in panels)


def test_orbital_preview_selects_homo_and_lumo_for_every_spin(monkeypatch, aiida_utils):
    blocks = []
    for spin in (0, 1):
        blocks.append(
            (
                {
                    "energies": [-1.0, 1.0],
                    "orb_indexes": [4, 5],
                    "homo": 4,
                    "spin": spin,
                },
                [{"type": "const-height orbital", "height": 3.0}],
                np.arange(8, dtype=float).reshape((1, 2, 2, 2)) + spin,
            )
        )
    monkeypatch.setattr(
        aiida_utils,
        "_orbital_archive_metadata",
        lambda _workchain: blocks,
    )

    panels = aiida_utils._spm_preview_panels(
        SimpleNamespace(process_label="Cp2kOrbitalsWorkChain")
    )

    assert [panel["title"].split(",", 1)[0] for panel in panels] == [
        "alpha HOMO",
        "alpha LUMO",
        "beta HOMO",
        "beta LUMO",
    ]
    assert all(panel["center_zero"] for panel in panels)


def test_afm_preview_selects_plane_nearest_fifteen_angstrom(monkeypatch, aiida_utils):
    planes = np.arange(31 * 4, dtype=float).reshape((31, 2, 2))
    monkeypatch.setattr(
        aiida_utils,
        "_retrieved_npz_data",
        lambda _workchain, _filename: {"data": planes},
    )
    workchain = SimpleNamespace(
        process_label="Cp2kAfmWorkChain",
        inputs=SimpleNamespace(
            ppafm_params=FakeDict(
                {
                    "scanMin": [0.0, 0.0, 13.0],
                    "scanMax": [8.0, 10.0, 18.0],
                    "scanStep": [0.1, 0.1, 0.1],
                    "Amplitude": 1.4,
                }
            )
        ),
    )

    panel = aiida_utils._spm_preview_panels(workchain)[0]

    assert "15.00 Å" in panel["title"]
    assert np.array_equal(panel["image"], planes[13])
    assert panel["cmap"] == "gray"


def test_all_cp2k_spm_workchains_use_one_exporter(aiida_utils):
    for process_label in (
        "Cp2kStmWorkChain",
        "Cp2kOrbitalsWorkChain",
        "Cp2kAfmWorkChain",
    ):
        assert (
            aiida_utils.workchain_exporters[process_label]
            is aiida_utils.Cp2kSpmWorkChain_export
        )


def _configure_atomistic_model_export(monkeypatch, aiida_utils, structure, session):
    created = []
    updated = []
    # This fixture isolates provenance behavior; attachment recovery has its own
    # stateful tests, including an actual ASE JSON round-trip.
    monkeypatch.setattr(aiida_utils, "_ensure_structure_datasets", lambda *_args: None)

    monkeypatch.setattr(aiida_utils.orm, "load_node", lambda _uuid: structure)
    monkeypatch.setattr(
        aiida_utils,
        "geo_to_png",
        lambda _atoms: "/tmp/openbis-origin-preview.png",
    )
    monkeypatch.setattr(aiida_utils, "encode", lambda _atoms: "{}")
    monkeypatch.setattr(aiida_utils.os, "remove", lambda _path: None)
    monkeypatch.setattr(aiida_utils.utils, "write_json", lambda *_args: None)
    monkeypatch.setattr(
        aiida_utils.utils, "create_openbis_dataset", lambda *_args, **_kwargs: None
    )

    def create_openbis_object(_session, **kwargs):
        obj = FakeOpenbisObject(kwargs["type"], kwargs["props"])
        obj.parents = list(kwargs.get("parents") or [])
        obj.create_kwargs = kwargs
        created.append(obj)
        session.objects.setdefault(kwargs["type"], []).append(obj)
        return obj

    monkeypatch.setattr(
        aiida_utils.utils, "create_openbis_object", create_openbis_object
    )
    monkeypatch.setattr(
        aiida_utils.utils,
        "update_openbis_object",
        lambda obj: updated.append(obj),
    )
    return created, updated


@pytest.mark.usefixtures("aiida_profile_clean")
def test_new_atomistic_model_omits_empty_parents_argument(monkeypatch, aiida_utils):
    session = FakeSession()
    structure = aiida_utils.orm.StructureData(
        ase=aiida_utils.Atoms("CH4", cell=[10, 10, 10], pbc=False)
    )
    created, _updated = _configure_atomistic_model_export(
        monkeypatch, aiida_utils, structure, session
    )

    result = aiida_utils.structure_to_atomistic_model(
        session, structure.uuid, {"structure_uuids": []}
    )

    assert result is created[0]
    assert "parents" not in result.create_kwargs


@pytest.mark.usefixtures("aiida_profile_clean")
def test_atomistic_model_export_links_molecule_origin(monkeypatch, aiida_utils):
    molecule = FakeOpenbisObject("MOLECULE", {"name": "methane"})
    molecule.permId = "molecule-permid"
    session = FakeSession({"MOLECULE": [molecule]})
    structure = aiida_utils.orm.StructureData(
        ase=aiida_utils.Atoms("CH4", cell=[10, 10, 10], pbc=False)
    )
    structure.base.extras.set(
        "eln",
        {
            "eln_type": "openbis",
            "eln_instance": "https://openbis.example/",
            "sample_uuid": molecule.permId,
            "data_type": "MOLECULE",
            "representation": "smiles",
        },
    )
    created, _updated = _configure_atomistic_model_export(
        monkeypatch, aiida_utils, structure, session
    )

    result = aiida_utils.structure_to_atomistic_model(
        session, structure.uuid, {"structure_uuids": []}
    )

    assert result is created[0]
    assert result.parents == [molecule]
    assert result.props["wfms_uuid"] == structure.uuid


@pytest.mark.usefixtures("aiida_profile_clean")
def test_atomistic_model_origin_restores_serialized_molecule_parent(
    monkeypatch, aiida_utils
):
    molecule = FakeOpenbisObject("MOLECULE", {"name": "methane"})
    molecule.permId = "molecule-permid"
    source = FakeOpenbisObject("ATOMISTIC_MODEL", {"name": "CH4", "wfms_uuid": ""})
    source.permId = "atomistic-model-permid"
    session = FakeSession({"MOLECULE": [molecule], "ATOMISTIC_MODEL": [source]})
    atoms = aiida_utils.Atoms("CH4", cell=[10, 10, 10], pbc=False)
    structure = aiida_utils.orm.StructureData(ase=atoms)
    structure.base.extras.set(
        "eln",
        {
            "eln_type": "openbis",
            "eln_instance": "https://openbis.example",
            "sample_uuid": source.permId,
            "data_type": "ATOMISTIC_MODEL",
            "representation": "aiida",
            "structure_fingerprint": aiida_utils._structure_fingerprint(atoms),
            "relationships": {
                "parents": [
                    {
                        "sample_uuid": molecule.permId,
                        "data_type": "MOLECULE",
                    }
                ]
            },
        },
    )
    created, updated = _configure_atomistic_model_export(
        monkeypatch, aiida_utils, structure, session
    )

    assert aiida_utils.openbis_molecules_for_structure(session, structure) == (
        molecule,
    )
    result = aiida_utils.structure_to_atomistic_model(
        session, structure.uuid, {"structure_uuids": []}
    )

    assert result is source
    assert source.parents == [molecule]
    assert updated == [source, source]
    assert created == []


@pytest.mark.usefixtures("aiida_profile_clean")
def test_existing_atomistic_model_parent_recovers_legacy_structure_link(
    aiida_utils,
):
    molecule = FakeOpenbisObject("MOLECULE", {"name": "methane"})
    source = FakeOpenbisObject("ATOMISTIC_MODEL", {"name": "CH4"})
    source.parents = [molecule]
    structure = aiida_utils.orm.StructureData(ase=aiida_utils.Atoms("CH4"))
    source.props["wfms_uuid"] = str(structure.uuid)
    session = FakeSession({"MOLECULE": [molecule], "ATOMISTIC_MODEL": [source]})

    assert aiida_utils.openbis_molecules_for_structure(session, structure) == (
        molecule,
    )


@pytest.mark.usefixtures("aiida_profile_clean")
def test_manual_atomistic_model_is_reused_and_receives_first_aiida_uuid(
    monkeypatch, aiida_utils
):
    source = FakeOpenbisObject("ATOMISTIC_MODEL", {"name": "Au", "wfms_uuid": ""})
    source.permId = "atomistic-model-permid"
    session = FakeSession({"ATOMISTIC_MODEL": [source]})
    atoms = aiida_utils.Atoms("Au", cell=[5, 5, 5], pbc=True)
    structure = aiida_utils.orm.StructureData(ase=atoms)
    structure.base.extras.set(
        "eln",
        {
            "eln_type": "openbis",
            "eln_instance": "https://openbis.example",
            "sample_uuid": source.permId,
            "data_type": "ATOMISTIC_MODEL",
            "representation": "file",
            "structure_fingerprint": aiida_utils._structure_fingerprint(atoms),
        },
    )
    created, updated = _configure_atomistic_model_export(
        monkeypatch, aiida_utils, structure, session
    )

    result = aiida_utils.structure_to_atomistic_model(
        session, structure.uuid, {"structure_uuids": []}
    )

    assert result is source
    assert source.props["wfms_uuid"] == structure.uuid
    assert updated == [source]
    assert created == []


@pytest.mark.usefixtures("aiida_profile_clean")
def test_modified_manual_atomistic_model_creates_distinct_object(
    monkeypatch, aiida_utils
):
    source = FakeOpenbisObject("ATOMISTIC_MODEL", {"name": "Au", "wfms_uuid": ""})
    source.permId = "atomistic-model-permid"
    session = FakeSession({"ATOMISTIC_MODEL": [source]})
    atoms = aiida_utils.Atoms("Au", cell=[5, 5, 5], pbc=True)
    structure = aiida_utils.orm.StructureData(ase=atoms)
    structure.base.extras.set(
        "eln",
        {
            "eln_type": "openbis",
            "eln_instance": "https://openbis.example",
            "sample_uuid": source.permId,
            "data_type": "ATOMISTIC_MODEL",
            "representation": "file",
            "structure_fingerprint": "fingerprint-before-editing",
        },
    )
    created, updated = _configure_atomistic_model_export(
        monkeypatch, aiida_utils, structure, session
    )

    result = aiida_utils.structure_to_atomistic_model(
        session, structure.uuid, {"structure_uuids": []}
    )

    assert result is created[0]
    assert result is not source
    assert source.props["wfms_uuid"] == ""
    assert updated == []


@pytest.mark.usefixtures("aiida_profile_clean")
def test_atomistic_model_conflicting_uuid_is_never_overwritten(
    monkeypatch, aiida_utils
):
    source = FakeOpenbisObject(
        "ATOMISTIC_MODEL", {"name": "Au", "wfms_uuid": "different-uuid"}
    )
    source.permId = "atomistic-model-permid"
    session = FakeSession({"ATOMISTIC_MODEL": [source]})
    atoms = aiida_utils.Atoms("Au", cell=[5, 5, 5], pbc=True)
    structure = aiida_utils.orm.StructureData(ase=atoms)
    structure.base.extras.set(
        "eln",
        {
            "eln_type": "openbis",
            "eln_instance": "https://openbis.example",
            "sample_uuid": source.permId,
            "data_type": "ATOMISTIC_MODEL",
            "representation": "file",
            "structure_fingerprint": aiida_utils._structure_fingerprint(atoms),
        },
    )
    created, updated = _configure_atomistic_model_export(
        monkeypatch, aiida_utils, structure, session
    )

    with pytest.raises(ValueError, match="different AiiDA StructureData UUID"):
        aiida_utils.structure_to_atomistic_model(
            session, structure.uuid, {"structure_uuids": []}
        )

    assert source.props["wfms_uuid"] == "different-uuid"
    assert created == []
    assert updated == []


def test_orca_export_reuses_results_and_repairs_missing_preview(
    monkeypatch, aiida_utils
):
    from aiida.common import AttributeDict

    node = SimpleNamespace(
        uuid="orca-source",
        process_type="aiida.workflows:empa_orca.geometry",
        process_label="GeometryWorkChain",
        is_finished_ok=True,
        label="NO optimization",
        inputs=AttributeDict(
            {
                "structure": SimpleNamespace(uuid="input"),
                "optimize": SimpleNamespace(value=True),
                "settings": FakeDict(
                    {
                        "method": "PBE",
                        "basis": "def2-SVP",
                        "charge": 0,
                        "multiplicity": 2,
                    }
                ),
            }
        ),
        outputs=AttributeDict(
            {
                "structure": SimpleNamespace(uuid="final"),
                "optimization_summary": FakeDict(
                    {"converged": True, "energy_hartree": -129.1}
                ),
            }
        ),
    )
    models = {key: FakeOpenbisObject("ATOMISTIC_MODEL") for key in ("input", "final")}
    session = FakeSession()
    created = []
    monkeypatch.setattr(aiida_utils.orm, "load_node", lambda uid: node)
    monkeypatch.setattr(
        aiida_utils,
        "structure_to_atomistic_model",
        lambda session, uid, uuids: models[uid],
    )
    monkeypatch.setattr(aiida_utils.utils, "update_openbis_object", lambda obj: None)

    def create(_session, type, props, collection, parents):
        obj = FakeOpenbisObject(type, props)
        obj.collection, obj.parents = collection, list(parents)
        session.objects.setdefault(type, []).append(obj)
        created.append(obj)
        return obj

    monkeypatch.setattr(aiida_utils.utils, "create_openbis_object", create)
    monkeypatch.setattr(
        aiida_utils,
        "_upload_preview",
        lambda session, obj, renderer, stem: publish_dataset(
            type="ELN_PREVIEW", sample=obj, files=[stem + ".png"]
        ),
    )
    args = (session, "/SPACE/PROJECT/COLLECTION", node.uuid, [], "archive-id")
    first = aiida_utils.OrcaWorkChain_export(*args, executable_ids=["orca-executable"])
    first[0].datasets.clear()  # emulate an interrupted preview upload
    second = aiida_utils.OrcaWorkChain_export(*args, executable_ids=["orca-executable"])
    assert first == second and len(created) == 1
    assert first[0].parents == [models["input"]]
    assert models["final"].parents == [first[0]]
    assert len(first[0].datasets) == 1
    assert first[0].props["aiida_source_uuid"] == "orca-source"
    assert first[0].props["executables"] == ["orca-executable"]


def test_orca_dispatch_requires_entry_point_identity(aiida_utils):
    other = SimpleNamespace(
        process_label="ReferenceWorkChain",
        process_type="aiida.workflows:another.reference",
    )
    orca = SimpleNamespace(
        process_label="ReferenceWorkChain",
        process_type="aiida.workflows:empa_orca.reference",
    )
    assert not aiida_utils.is_exportable_process(other)
    assert aiida_utils.is_exportable_process(orca)


def test_orca_entry_scope_includes_siblings_but_stops_at_new_geometry(
    aiida_profile_clean, monkeypatch, aiida_utils
):
    from aiida import orm
    from aiida.common.links import LinkType

    def calculation(op, inputs, outputs):
        node = orm.WorkChainNode(process_type="aiida.workflows:empa_orca." + op)
        node.set_process_label(aiida_utils.orca_export.WORKFLOWS[op])
        for key, data in inputs.items():
            node.base.links.add_incoming(data, LinkType.INPUT_WORK, key)
        node.store()
        creator = orm.CalcJobNode()
        creator.base.links.add_incoming(node, LinkType.CALL_CALC, "run")
        creator.store()
        for key, data in outputs.items():
            data.base.links.add_incoming(creator, LinkType.CREATE, key)
            data.store()
            data.base.links.add_incoming(node, LinkType.RETURN, key)
        for process in (creator, node):
            process.set_process_state("finished")
            process.set_exit_status(0)
            process.seal()
        return node

    geometry = orm.StructureData(pbc=False)
    geometry.append_atom(position=(0, 0, 0), symbols="N")
    geometry.store()
    optimized = geometry.clone()
    entry = calculation("geometry", {"structure": geometry}, {"structure": optimized})
    reference = calculation(
        "common_orbitals",
        {"structure": optimized},
        {"orbital_reference": orm.Dict(dict={"structure_uuid": optimized.uuid})},
    )
    casci = calculation(
        "casci",
        {"orbital_reference": reference.outputs.orbital_reference},
        {},
    )
    cubes = calculation(
        "common_orbital_cubes",
        {"orbital_reference": reference.outputs.orbital_reference},
        {},
    )
    # Same chemical formula, different optimization: it is a new app entry.
    next_entry = calculation(
        "geometry", {"structure": optimized}, {"structure": optimized.clone()}
    )
    calculation("orbitals", {"structure": next_entry.outputs.structure}, {})
    monkeypatch.setattr(
        orm.Computer, "get_transport", lambda *_: pytest.fail("No transport")
    )
    expected = [entry.uuid, reference.uuid, casci.uuid, cubes.uuid]
    assert aiida_utils.get_export_main_workchains(entry.uuid) == expected
    assert [str(n.uuid) for n in aiida_utils._exportable_workchains(entry)] == expected
    # Selecting a single analysis programmatically retains the preceding-only scope.
    assert aiida_utils.get_export_main_workchains(casci.uuid) == [
        entry.uuid,
        reference.uuid,
        casci.uuid,
    ]


def test_export_rejects_changed_result_set_before_any_server_write(
    monkeypatch, aiida_utils
):
    source = SimpleNamespace(uuid="entry", is_finished_ok=True)
    sibling = SimpleNamespace(uuid="casci")
    monkeypatch.setattr(aiida_utils.orm, "load_node", lambda _: source)
    monkeypatch.setattr(
        aiida_utils, "get_export_main_workchains", lambda _: ["entry", "casci"]
    )
    monkeypatch.setattr(
        aiida_utils, "_exportable_workchains", lambda *a, **kw: [source, sibling]
    )
    monkeypatch.setattr(
        aiida_utils, "_result_property_definitions", lambda _: {"result": {}}
    )
    monkeypatch.setattr(
        aiida_utils,
        "get_uuids_from_oBIS",
        lambda *_: pytest.fail("No publication before review"),
    )
    monkeypatch.setattr(
        aiida_utils,
        "_ensure_executables_for_workchains",
        lambda *_: pytest.fail("No executable creation"),
    )
    with pytest.raises(ValueError, match="results changed since review"):
        aiida_utils.export_workchain(
            object(),
            "/SPACE/PROJECT/EXPERIMENT",
            "entry",
            reviewed_result_keys=["entry:result"],
        )


def test_stm_preview_avoids_flat_nominal_biases_and_labels_real_fallback(
    monkeypatch, aiida_utils
):
    energies = np.array([-5.0, -3.0, -0.5, 0.5, 1.0])
    values = np.zeros((2, 5, 2, 2))
    values[0, 0] = [[0, 2], [1, 4]]
    values[0, 1] = [[0, 1], [1, 2]]
    values[1, 0] = [
        [0, 100],
        [200, 300],
    ]  # A different unit family is not a contrast competitor.
    before = values.copy()
    monkeypatch.setattr(
        aiida_utils,
        "_stm_archive_metadata",
        lambda _: (
            {"energies": energies},
            [
                {"type": "const-height stm", "height": 4.0},
                {"type": "const-isovalue stm", "isovalue": 1e-6},
            ],
            values,
        ),
    )
    panels = aiida_utils._spm_preview_panels(
        SimpleNamespace(process_label="Cp2kStmWorkChain")
    )
    assert len(panels) == 1
    assert "-5.00 V" in panels[0]["title"] and "height 4.00" in panels[0]["title"]
    np.testing.assert_array_equal(panels[0]["image"], values[0, 0])
    np.testing.assert_array_equal(values, before)


def test_sts_only_preview_can_use_a_nonuniform_stored_map(monkeypatch, aiida_utils):
    values = np.zeros((1, 3, 2, 2))
    values[0, 1] = [[0, 1], [2, 3]]
    monkeypatch.setattr(
        aiida_utils,
        "_stm_archive_metadata",
        lambda _: (
            {"energies": [-1.0, 0.0, 1.0]},
            [{"type": "const-height sts", "height": 6.0}],
            values,
        ),
    )
    panels = aiida_utils._spm_preview_panels(
        SimpleNamespace(process_label="Cp2kStmWorkChain")
    )
    assert len(panels) == 1 and "STS dI/dV at +0.00 V" in panels[0]["title"]


def test_uniform_stm_archive_does_not_create_a_blank_suggested_png(
    monkeypatch, aiida_utils, tmp_path
):
    monkeypatch.setattr(
        aiida_utils,
        "_stm_archive_metadata",
        lambda _: (
            {"energies": [-1.0, -0.5, 0.5, 1.0]},
            [{"type": "const-height stm", "height": 4.0}],
            np.zeros((1, 4, 2, 2)),
        ),
    )
    output = tmp_path / "preview.png"
    with pytest.raises(ValueError, match="replacement ELN preview"):
        aiida_utils._render_spm_preview(
            SimpleNamespace(process_label="Cp2kStmWorkChain"), str(output)
        )
    assert not output.exists()
