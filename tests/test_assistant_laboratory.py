from types import SimpleNamespace
from unittest.mock import Mock

from aiida_openbis.assistant_laboratory import (
    detail,
    equipment,
    experiment_overview,
    inventory,
)


class CatalogClient:
    def get_object_types(self, **kwargs):
        types = [
            ("MOLECULE", "MOLECULE_COLLECTION"),
            ("INSTRUMENT.STM", "INSTRUMENT_COLLECTION"),
            ("ION_PUMP", "COMPONENT_COLLECTION"),
        ]
        return SimpleNamespace(
            totalCount=3,
            rows=[
                {"code": code, "metaData": {"collectionType": group}}
                for code, group in types
            ],
        )

    def get_projects(self, *, count):
        return SimpleNamespace(totalCount=9)

    def get_objects(self, **kw):
        assert kw["count"] == 1 and kw["raw_response"]
        return {
            "totalCount": {"MOLECULE": 15, "ION_PUMP": 3, "INSTRUMENT.STM": 2}[
                kw["type"]
            ]
        }


def test_totals_use_live_types_and_server_counts():
    report = inventory(CatalogClient(), lambda p: p.rows)
    assert report["totals_by_collection_type"] == {"instruments": 2, "components": 3}
    assert report["totals_by_type"]["MOLECULE"] == 15
    assert report["projects"] == 9 and "ROOM" in report["unknown_types"]
    assert inventory(CatalogClient(), lambda p: p.rows, ["ROOM"]) == {
        "totals_by_type": {},
        "unknown_types": ["ROOM"],
    }


class Records(CatalogClient):
    def __init__(self, rows):
        self.rows = rows

    def get_objects(self, **kw):
        if "where" in kw:
            ids = [
                k
                for k, v in self.rows.items()
                if v.get("LOCATION") == kw["where"]["LOCATION"]
            ]
            start = kw["start_with"]
            page = ids[start : start + kw["count"]]
        else:
            ids = kw["permId"]
            page = ids
        return {
            "totalCount": len(ids),
            "objects": [self.rows[k] for k in page if k in self.rows],
        }


def rows(page):
    return page["objects"] if isinstance(page, dict) else page.rows


def test_sequence_multi_action_missing_and_ambiguous_step_number():
    objects = {
        "p": {"type": "PREPARATION", "children": ["s2", "s1", "unseen"]},
        "s2": {"type": "PROCESS_STEP", "NAME": "[⚙] 02 - Anneal", "ACTIONS": ["b"]},
        "s1": {"type": "PROCESS_STEP", "NAME": "01 - Deposit", "ACTIONS": ["a", "c"]},
        "a": {"type": "DEPOSITION"},
        "b": {"type": "ANNEALING"},
        "c": {"type": "DEPOSITION"},
    }
    client = Records({k: dict(v, permId=k) for k, v in objects.items()})
    result = detail(client, rows, "p")
    assert [s["actions"] for s in result["steps"]] == [["a", "c"], ["b"]]
    assert result["order"] == "numbered step names" and result["unresolved_links"] == [
        "unseen"
    ]
    client.rows["s2"]["NAME"] = "01 - Anneal"
    assert detail(client, rows, "p")["order"] == "sequence not verified"


def test_room_equipment_pages_do_not_count_chemicals_as_equipment():
    client = Records(
        {
            "r": {"type": "ROOM", "permId": "r"},
            "s": {"type": "MOLECULE", "LOCATION": "r", "permId": "s"},
            "i": {"type": "INSTRUMENT.STM", "LOCATION": "r", "permId": "i"},
        }
    )
    page = equipment(client, rows, "r", limit=1)
    assert (
        page["items"] == []
        and page["next_offset"] == 1
        and page["candidate_total"] == 2
    )
    assert equipment(client, rows, "r", offset=1, limit=1)["items"] == [
        client.rows["i"]
    ]


def test_depositions_keep_snapshot_and_hardware_identity_separate():
    objects = {
        "step": {"type": "PROCESS_STEP", "actions": ["a", "b", "c"]},
        "a": {"type": "DEPOSITION", "6_fold_evaporator_settings": "sa"},
        "b": {"type": "DEPOSITION", "6_fold_evaporator_settings": "sb"},
        "c": {"type": "DEPOSITION", "6_fold_evaporator_settings": "absent"},
        "sa": {
            "type": "6_FOLD_EVAPORATOR_SETTINGS",
            "parents": ["hardware"],
            "P_VALUE": 0,
        },
        "sb": {
            "type": "6_FOLD_EVAPORATOR_SETTINGS",
            "parents": ["hardware"],
            "P_VALUE": 8,
        },
        "hardware": {"type": "6_FOLD_EVAPORATOR", "SLOT_NUMBER": 2, "P_VALUE": 123},
    }
    client = Records({k: dict(v, permId=k) for k, v in objects.items()})
    report = detail(client, rows, "step")
    assert report["unresolved_links"] == ["absent"]
    assert [
        report["deposition_links"][pid]["6_fold_evaporator_settings"]
        for pid in ("a", "b", "c")
    ] == [["sa"], ["sb"], ["absent"]]
    assert {
        r["permId"]: r.get("P_VALUE") for r in report["items"] if "P_VALUE" in r
    } == {"sa": 0, "sb": 8, "hardware": 123}
    assert sum(r["permId"] == "hardware" for r in report["items"]) == 1


def test_step_outputs_only_follow_measurements_of_the_produced_samples():
    objects = {
        "prep": {"type": "PREPARATION", "children": ["step1", "step2"]},
        "step1": {"type": "PROCESS_STEP", "children": ["intermediate"]},
        "step2": {"type": "PROCESS_STEP", "children": ["product", "missing"]},
        "intermediate": {"type": "SAMPLE", "children": ["step2"]},
        "product": {"type": "SAMPLE", "children": ["session"]},
        "session": {"type": "MEASUREMENT_SESSION", "parents": ["product", "stm"]},
        "stm": {"type": "INSTRUMENT.STM"},
        "unrelated": {"type": "MEASUREMENT_SESSION"},
    }
    client = Records({k: dict(v, permId=k) for k, v in objects.items()})
    client.get_datasets = Mock(
        side_effect=[SimpleNamespace(totalCount=17), SimpleNamespace(totalCount=15)]
    )
    assert "sample_outcomes" not in detail(client, rows, "prep")
    report = detail(client, rows, "prep", include_outcomes=True)
    outputs = {item["sample"]: item for item in report["sample_outcomes"]}
    assert outputs["intermediate"]["used_in_steps_of_this_preparation"] == ["step2"]
    assert outputs["product"] == {
        "sample": "product",
        "produced_by": ["step2"],
        "used_in_steps_of_this_preparation": [],
        "measurements": ["session"],
    }
    assert report["unresolved_links"] == ["missing"]
    assert set(report["measurement_sessions"]) == {"session"}
    assert report["measurement_sessions"]["session"]["imaging_datasets"] == 15
    assert "stm" in {r["permId"] for r in report["items"]}
    assert [c.kwargs for c in client.get_datasets.call_args_list] == [
        {"sample": "session", "count": 1},
        {"sample": "session", "type": "IMAGING_DATA", "count": 1},
    ]


def test_experiment_overview_limits_members_and_counts_all_session_datasets():
    search = Mock(
        return_value=SimpleNamespace(
            rows=[{"identifier": "/S/P/E", "permId": "exp", "type": "EXPERIMENT"}]
        )
    )
    client = SimpleNamespace(
        get_experiments=search,
        get_objects=Mock(
            side_effect=[
                {
                    "totalCount": 3,
                    "objects": [
                        {
                            "permId": "meas",
                            "type": "MEASUREMENT_SESSION",
                            "parents": ["target", "instrument"],
                        }
                    ],
                },
                {
                    "totalCount": 2,
                    "objects": [
                        {"permId": "target", "type": "SAMPLE"},
                        {"permId": "instrument", "type": "INSTRUMENT.STM"},
                    ],
                },
            ]
        ),
        get_datasets=Mock(
            side_effect=[SimpleNamespace(totalCount=50), SimpleNamespace(totalCount=49)]
        ),
    )
    report = experiment_overview(client, rows, "/S/P/E", limit=1)
    assert search.call_args.kwargs["type"] == "EXPERIMENT"
    assert search.call_args.kwargs["project"] == "/S/P"
    assert report["next_offset"] == 1 and report["total_members"] == 3
    assert report["measurement_sessions"]["meas"] == {
        "parents": ["target", "instrument"],
        "datasets": 50,
        "imaging_datasets": 49,
    }
    assert {r["type"] for r in report["measurement_parents"]} == {
        "SAMPLE",
        "INSTRUMENT.STM",
    }
    assert experiment_overview(client, rows, "/OTHER/P/E")["items"] == []
