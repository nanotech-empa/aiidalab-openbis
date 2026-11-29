"""Provenance of file-backed native PythTB models across publication and retry."""
from types import SimpleNamespace

import numpy as np
import pytest
from aiida import orm

from src import aiida_utils as au
from src import pythtb_export
from test_pythtb_export import make_job


def test_file_input_keeps_exact_request_geometry_and_one_model(aiida_profile_clean, monkeypatch):
    node = make_job(periodic=True, hubbard=True, file_input=True)
    count = orm.QueryBuilder().append(orm.StructureData).count()
    records = []
    attachments = []

    def create(session, **kwargs):
        obj = SimpleNamespace(permId="model-1", props=kwargs["props"])
        records.append(obj)
        return obj

    monkeypatch.setattr(au, "_objects_by_property", lambda *args: list(records))
    monkeypatch.setattr(au.utils, "create_openbis_object", create)
    monkeypatch.setattr(au, "_ensure_structure_datasets",
                        lambda session, model, atoms: attachments.append((model, atoms.copy())))

    for role in ("bands", "charge"):
        request, atoms = pythtb_export.request_geometry(node, role)
        assert request.uuid == node.inputs.request.uuid
        assert atoms.pbc.tolist() == [True, False, False]
        np.testing.assert_array_equal(atoms.positions, request.get_dict()["atoms"]["positions"])
        if role == "bands":
            assert au.pythtb_request_model(None, (request, atoms)) is None
            assert not records
        obj = au.pythtb_request_model(None, (request, atoms), publish=True)
        assert obj is au.pythtb_request_model(None, (request, atoms))
    assert records == [obj]
    assert len(attachments) == 2
    assert str(request.uuid) in obj.props["comments"]
    assert "wfms_uuid" not in obj.props
    assert obj.props["periodic_boundary_conditions"] == [True, False, False]
    assert orm.QueryBuilder().append(orm.StructureData).count() == count
    records.append(obj)
    with pytest.raises(au.recovery.ExportVerificationError, match="Multiple atomistic models"):
        au.pythtb_request_model(None, (request, atoms))


def test_structure_parent_and_changed_model_boundary(aiida_profile_clean, monkeypatch):
    node = make_job(periodic=True, hubbard=True)
    assert pythtb_export.request_geometry(node, "bands") is None
    original = orm.StructureData.get_ase
    def changed_boundary(self):
        atoms = original(self)
        atoms.pbc = False
        return atoms
    monkeypatch.setattr(orm.StructureData, "get_ase", changed_boundary)
    assert pythtb_export.request_geometry(node, "charge")[1].pbc.tolist() == [True, False, False]


def test_existing_charge_parent_conflict_is_reported():
    old = SimpleNamespace(type="ATOMISTIC_MODEL", permId="old")
    new = SimpleNamespace(type="ATOMISTIC_MODEL", permId="new")
    existing = SimpleNamespace(identifier="/TEST/CHARGE1")
    session = SimpleNamespace(get_objects=lambda **kwargs: [old])
    au.validate_pythtb_charge_parent(session, existing, [old])
    with pytest.raises(ValueError, match="different atomistic model"):
        au.validate_pythtb_charge_parent(session, existing, [new])


def test_existing_parent_identifier_is_reused_without_resaving():
    parent = SimpleNamespace(permId="permanent-model-id", identifier="/TEST/ATMO1")
    result = SimpleNamespace(parents=[parent.identifier])
    au._ensure_openbis_parent(result, parent)


def test_optional_material_links_follow_persisted_models_only():
    model = SimpleNamespace(type="ATOMISTIC_MODEL", identifier="/M/A", permId="a")
    result = SimpleNamespace(type="BAND_STRUCTURE", identifier="/S/B", permId="b")
    graph = {result.identifier: [], model.identifier: []}
    session = SimpleNamespace(get_objects=lambda *, withChildren: graph[withChildren])
    assert au.utils.find_first_atomistic_model(session, result, "ATOMISTIC_MODEL") is None
    graph[result.identifier].append(model)
    assert au.utils.find_first_atomistic_model(session, result, "ATOMISTIC_MODEL") is model
