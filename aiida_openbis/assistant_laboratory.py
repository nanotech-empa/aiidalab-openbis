"""Account-scoped laboratory inventory and records for the shared assistant."""

import re

from .assistant_queries import _fetch, _index, _lower, _references


def _inventory_types(client, records):
    offset = 0
    groups = {}
    while True:
        page = client.get_object_types(start_with=offset, count=100)
        rows = records(page)
        for row in rows:
            groups[row["code"]] = (row.get("metaData") or {}).get("collectionType")
        offset += len(rows)
        if offset >= page.totalCount:
            return groups
        if not rows:
            raise ValueError("Incomplete object type inventory.")


def inventory(client, records, types=()):
    """Use the server total for each visible type, without reading its entire inventory."""
    available = _inventory_types(client, records)
    families = {
        "instruments": "INSTRUMENT_COLLECTION",
        "components": "COMPONENT_COLLECTION",
    }
    requested = list(
        dict.fromkeys(
            types
            or [
                "SUBSTANCE",
                "MOLECULE",
                "CRYSTAL",
                "ROOM",
                "PREPARATION",
                "PROCESS",
                "MEASUREMENT_SESSION",
                "PUBLICATION",
                *(
                    code
                    for code, family in available.items()
                    if family in families.values()
                ),
            ]
        )
    )
    totals = {}
    for code in requested:
        if code in available:
            page = client.get_objects(type=code, count=1, raw_response=True)
            totals[code] = page["totalCount"]
    result = {
        "totals_by_type": totals,
        "unknown_types": [c for c in requested if c not in available],
    }
    if not types:
        result["projects"] = client.get_projects(count=1).totalCount
        result["totals_by_collection_type"] = {
            name: sum(
                value for code, value in totals.items() if available[code] == family
            )
            for name, family in families.items()
        }
    return result


COMPONENT_FIELDS = (
    "preparation_tools",
    "pumps",
    "gauges",
    "vacuum_chambers",
    "analysers",
    "mechanical_components",
    "stm_components",
    "control_data_acquisition",
    "temperature_environment_control",
    "auxiliary_components",
    "ports_valves",
)


def _step_number(row):
    name = str(_lower(row).get("name") or "")
    match = re.match(r"^(?:\[[^\]]*\]\s*)?(\d+)(?:\s*-|\s*$)", name.strip())
    return int(match[1]) if match else None


def _compact(row):
    identity = {
        key: row[key]
        for key in (
            "permId",
            "identifier",
            "type",
            "code",
            "registrator",
            "registrationDate",
        )
        if row.get(key) is not None
    }
    identity["name"] = _lower(row).get("name") or row.get("code")
    return identity


def _measurement_session(client, row):
    pid = row["permId"]
    return {
        "parents": _references(row.get("parents")),
        "datasets": client.get_datasets(sample=pid, count=1).totalCount,
        "imaging_datasets": client.get_datasets(
            sample=pid, type="IMAGING_DATA", count=1
        ).totalCount,
    }


def experiment_overview(client, records, identifier, offset=0, limit=25):
    """Resolve an exact experiment and inventory one page of its member objects."""
    if identifier.startswith("/"):
        project, _, code = identifier.rpartition("/")
        selector = {"project": project, "code": code}
    else:
        selector = {"permId": identifier}
    experiments = records(
        client.get_experiments(type="EXPERIMENT", props=["*"], count=2, **selector)
    )
    if len(experiments) != 1 or identifier not in (
        experiments[0].get("identifier"),
        experiments[0].get("permId"),
    ):
        return {
            "items": [],
            "message": "Select an exact visible EXPERIMENT identifier or permID from the project.",
        }
    experiment = experiments[0]
    page = client.get_objects(
        collection=experiment["identifier"],
        props=["NAME"],
        attrs=["parents", "registrator"],
        raw_response=True,
        start_with=offset,
        count=limit,
    )
    members = records(page)
    measurements = {}
    parent_ids = set()
    for row in members:
        if row["type"] == "MEASUREMENT_SESSION":
            pid = row["permId"]
            measurements[pid] = _measurement_session(client, row)
            parent_ids.update(measurements[pid]["parents"])
    linked = _fetch(client, records, parent_ids)
    end = offset + len(members)
    return {
        "experiment": _compact(experiment),
        "items": [_compact(item) for item in members],
        "measurement_sessions": measurements,
        "measurement_parents": [_compact(item) for item in linked],
        "unresolved_links": sorted(parent_ids - _index(linked).keys()),
        "total_members": page["totalCount"],
        "next_offset": end if members and end < page["totalCount"] else None,
    }


def _preparation_outcomes(client, records, steps, result, missing):
    """Follow step → produced sample → measurement, including parallel outputs."""
    known = _index(result["items"])

    def resolve(refs):
        refs = set(refs)
        extra = _fetch(client, records, refs - known.keys())
        known.update(_index(extra))
        result["items"].extend(extra)
        missing.update(refs - known.keys())

    step_outputs = {step["permId"]: _references(step.get("children")) for step in steps}
    resolve(ref for refs in step_outputs.values() for ref in refs)
    outputs = {}
    for step_id, refs in step_outputs.items():
        for ref in refs:
            sample = known.get(ref, {})
            if sample.get("type") == "SAMPLE":
                outputs.setdefault(sample["permId"], []).append(step_id)
    descendants = {
        sample: _references(known[sample].get("children")) for sample in outputs
    }
    resolve(ref for refs in descendants.values() for ref in refs)
    sessions = {}
    outcomes = []
    for sample, refs in descendants.items():
        children = {known[ref]["permId"]: known[ref] for ref in refs if ref in known}
        measurements = [
            key for key, row in children.items() if row["type"] == "MEASUREMENT_SESSION"
        ]
        for key in measurements:
            if key not in sessions:
                sessions[key] = _measurement_session(client, children[key])
        outcomes.append(
            {
                "sample": sample,
                "produced_by": outputs[sample],
                "used_in_steps_of_this_preparation": sorted(
                    children.keys() & step_outputs.keys()
                ),
                "measurements": measurements,
            }
        )
    resolve(ref for session in sessions.values() for ref in session["parents"])
    result["sample_outcomes"] = outcomes
    result["measurement_sessions"] = sessions


def detail(client, records, identifier, include_outcomes=False):
    """Resolve stored references in bulk. Keep multi-action rows and missing edges."""
    roots = _fetch(client, records, [identifier])
    if len(roots) != 1:
        return {"items": [], "unresolved_links": [identifier]}
    root = roots[0]
    source = _lower(root)
    kind = root["type"]
    fields = {
        "PREPARATION": ("children",),
        "PROCESS": ("process_steps",),
        "PROCESS_STEP": ("actions",),
        "SUBSTANCE": ("molecules", "parents", "location"),
        "CRYSTAL": ("crystal_concept", "parents", "location"),
    }.get(kind, ())
    if kind in {"INSTRUMENT", "INSTRUMENT.STM"}:
        fields = (*COMPONENT_FIELDS, "location")
    refs = {key: _references(source.get(key)) for key in fields if source.get(key)}
    ids = {ref for values in refs.values() for ref in values}
    linked = _fetch(client, records, ids)
    index = _index(linked)
    missing = ids - index.keys()
    result = {"items": [root, *linked], "references": refs}
    if kind in {"PROCESS", "PREPARATION", "PROCESS_STEP"}:
        if kind == "PROCESS_STEP":
            steps = [root]
        else:
            field = "children" if kind == "PREPARATION" else "process_steps"
            steps = [
                index[ref]
                for ref in refs.get(field, ())
                if ref in index and index[ref]["type"] == "PROCESS_STEP"
            ]
        numbers = [_step_number(row) for row in steps]
        numbered = (
            bool(numbers) and None not in numbers and len(numbers) == len(set(numbers))
        )
        if numbered:
            steps.sort(key=_step_number)
        result["order"] = "numbered step names" if numbered else "sequence not verified"
        result["steps"] = [
            {
                "step": step["permId"],
                "number": _step_number(step),
                "actions": _references(_lower(step).get("actions")),
            }
            for step in steps
        ]
        actions = {ref for step in result["steps"] for ref in step["actions"]}
        if actions - index.keys():
            extra = _fetch(client, records, actions - index.keys())
            result["items"].extend(extra)
            index.update(_index(extra))
        missing.update(actions - index.keys())
        if kind == "PREPARATION" and include_outcomes:
            _preparation_outcomes(client, records, steps, result, missing)
    depositions = [row for row in result["items"] if row["type"] == "DEPOSITION"]
    if depositions:
        roles = (
            "substance",
            "by_hand",
            "by_hand_settings",
            "6_fold_evaporator",
            "6_fold_evaporator_settings",
            "dc_evaporator",
            "dc_evaporator_settings",
        )
        bindings = {}
        for row in depositions:
            values = _lower(row)
            bindings[row["permId"]] = {
                role: _references(values[role]) for role in roles if values.get(role)
            }
        ids = {
            ref
            for binding in bindings.values()
            for refs in binding.values()
            for ref in refs
        }
        known = _index(result["items"])
        extra = _fetch(client, records, ids - known.keys())
        result["items"].extend(extra)
        known.update(_index(extra))
        missing.update(ids - known.keys())
        settings_parents = {
            parent
            for binding in bindings.values()
            for role, refs in binding.items()
            if role.endswith("_settings")
            for ref in refs
            if ref in known
            for parent in _references(known[ref].get("parents"))
        }
        hardware = _fetch(client, records, settings_parents - known.keys())
        result["items"].extend(hardware)
        missing.update(settings_parents - (known.keys() | _index(hardware).keys()))
        result["deposition_links"] = bindings
    result["unresolved_links"] = sorted(missing)
    return result


def equipment(client, records, location, offset=0, limit=20):
    """Locate equipment at a selected room or instrument through its LOCATION property."""
    places = _fetch(client, records, [location])
    if len(places) != 1 or places[0]["type"] not in {
        "ROOM",
        "INSTRUMENT",
        "INSTRUMENT.STM",
    }:
        raise ValueError("Select a visible room or instrument.")
    found = client.get_objects(
        where={"LOCATION": places[0]["permId"]},
        props=["*"],
        attrs=["parents", "children"],
        start_with=offset,
        count=limit,
        raw_response=True,
    )
    rows = records(found)
    families = _inventory_types(client, records)
    hits = [
        row
        for row in rows
        if families.get(row["type"])
        in {"COMPONENT_COLLECTION", "INSTRUMENT_COLLECTION"}
    ]
    end = offset + len(rows)
    return {
        "items": hits,
        "location": places[0]["permId"],
        "candidate_total": found["totalCount"],
        "next_offset": end if rows and end < found["totalCount"] else None,
    }


def register_laboratory(registry):
    from aiidalab_ai_assistant import openbis as bridge
    from aiidalab_ai_assistant.tools import object_schema

    text = {"type": "string", "minLength": 1, "maxLength": 255}

    def expose(name, description, schema, function):
        @bridge._guard
        def call(**arguments):
            client = bridge.connect()
            result = function(client, bridge._records, **arguments)
            if "items" in result:
                result["items"] = bridge._links(client, result["items"], "objects")
            if "experiment" in result:
                bridge._links(client, [result["experiment"]], "collections")
                bridge._links(client, result["measurement_parents"], "objects")
            return bridge._evidence(client, **result)

        registry.add(name, description, schema, call)

    expose(
        "openbis_inventory_totals",
        "Count visible inventory. Omit types for the laboratory overview, or request exact object type codes. Groups use deployed collection-type metadata.",
        object_schema({"types": {"type": "array", "maxItems": 50, "items": text}}),
        inventory,
    )
    expose(
        "openbis_experiment_overview",
        "Summarize an exact experiment from the selected project. List its preparations, measurement sessions with target/instrument links and dataset counts, and other records including simulations. Follow next_offset for further members.",
        object_schema(
            {
                "identifier": text,
                "offset": {"type": "integer", "minimum": 0},
                "limit": {"type": "integer", "minimum": 1, "maximum": 25},
            },
            ["identifier"],
        ),
        experiment_overview,
    )
    expose(
        "openbis_lab_detail",
        "Expand an exact record from search. For preparations and PROCESS templates get steps and actions. For a preparation summary set include_outcomes=true to trace each produced sample, its measurements, instruments and dataset counts. For depositions follow action-specific settings. For instruments get components and room. For substances and crystals get linked concepts and location.",
        object_schema(
            {"identifier": text, "include_outcomes": {"type": "boolean"}},
            ["identifier"],
        ),
        detail,
    )
    expose(
        "openbis_equipment_at",
        "List equipment located directly in a selected room or instrument. Follow next_offset, then inspect instruments to include equipment located in them.",
        object_schema(
            {
                "location": text,
                "offset": {"type": "integer", "minimum": 0},
                "limit": {"type": "integer", "minimum": 1, "maximum": 100},
            },
            ["location"],
        ),
        equipment,
    )
