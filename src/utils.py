import contextlib
import datetime
import io
import json
import logging
import os
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import ipywidgets as ipw
import yaml
from IPython.display import Javascript, display
from pybis import Openbis

from aiida_openbis.configuration import read_openbis_config

from . import upload_diagnostics


class _DiscardedStdout(io.TextIOBase):
    """A stdout sink that never retains pyBIS output, including credentials."""

    def writable(self):
        return True

    def write(self, text):
        return len(text)


_discarded_stdout = _DiscardedStdout()
ELN_CONFIG = Path.home() / ".aiidalab" / "aiidalab-eln-config.json"
APP_ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = APP_ROOT / "logs"
LOG_FILE_PATH = LOG_DIR / "aiidalab_openbis_interface.log"

# OpenBIS-AiiDAlab functions


@lru_cache(maxsize=5)
def get_interface_config_info():
    info = {
        "object_types": {},
        "object_types_codes": {},
        "actions_types": {},
        "actions_types_codes": {},
        "actions_types_icons": {},
        "actions_use_instrument": {},
        "slabs_types": {},
        "slabs_types_codes": {},
        "slabs_concepts_types": {},
        "slabs_concepts_codes": {},
        "instruments_types": {},
        "components_types": {},
    }

    openbis_session = connect_openbis_aiida()[0]
    if openbis_session is None:
        return info

    try:
        obj_types = openbis_session.get_object_types()
    except Exception as error:  # noqa: BLE001 - remote client failures vary
        logging.getLogger(__name__).info(
            "openBIS schema unavailable (%s)", type(error).__name__
        )
        return info

    object_type_frame = getattr(obj_types, "df", None)
    if object_type_frame is not None:
        object_type_records = object_type_frame.to_dict(orient="records")
    else:
        object_type_records = [
            {
                "description": obj.description,
                "code": obj.code,
                "generatedCodePrefix": obj.generatedCodePrefix,
                "metaData": obj.metaData,
            }
            for obj in obj_types
        ]

    for record in object_type_records:
        desc = record.get("description")
        if not desc:
            continue

        desc_str = str(desc)
        code_str = str(record.get("code"))
        prefix_str = str(record.get("generatedCodePrefix"))

        info["object_types"][desc_str] = code_str
        info["object_types_codes"][desc_str] = prefix_str

        meta = record.get("metaData")
        if isinstance(meta, dict):
            meta_collection_type = meta.get("collectionType", "unknown")
            meta_type = meta.get("type")
            meta_icon = meta.get("icon", "")
            if meta_type == "slab":
                info["slabs_types"][desc_str] = code_str
                info["slabs_types_codes"][desc_str] = prefix_str
            elif meta_type == "slab_concept":
                info["slabs_concepts_types"][desc_str] = code_str
                info["slabs_concepts_codes"][desc_str] = prefix_str
            elif meta_type == "action":
                info["actions_types"][desc_str] = code_str
                info["actions_types_codes"][desc_str] = prefix_str
                info["actions_types_icons"][code_str] = meta_icon
            elif meta_collection_type == "INSTRUMENT_COLLECTION":
                info["instruments_types"][desc_str] = code_str
            elif meta_collection_type == "COMPONENT_COLLECTION":
                info["components_types"][desc_str] = code_str

    return info


def get_openbis_collections(openbis_session, *args, **kwargs):
    return openbis_session.get_collections(*args, **kwargs)


def get_openbis_projects(openbis_session, *args, **kwargs):
    return openbis_session.get_projects(*args, **kwargs)


def get_openbis_datasets(openbis_session, *args, **kwargs):
    return openbis_session.get_datasets(*args, **kwargs)


def get_openbis_dataset(openbis_session, *args, **kwargs):
    return openbis_session.get_dataset(*args, **kwargs)


def get_openbis_objects(openbis_session, *args, **kwargs):
    return openbis_session.get_objects(*args, **kwargs)


def get_openbis_object(openbis_session, *args, **kwargs):
    return openbis_session.get_object(*args, **kwargs)


def get_openbis_collection(openbis_session, *args, **kwargs):
    return openbis_session.get_collection(*args, **kwargs)


def get_openbis_object_type(openbis_session, *args, **kwargs):
    return openbis_session.get_object_type(*args, **kwargs)


def get_openbis_dataset_type(openbis_session, *args, **kwargs):
    return openbis_session.get_dataset_type(*args, **kwargs)


def get_openbis_property_type(openbis_session, *args, **kwargs):
    return openbis_session.get_property_type(*args, **kwargs)


def find_first_atomistic_model(openbis_session, openbis_object, openbis_type):
    """Find an actual input model using persisted relations from the export."""
    visited = set()

    def visit(obj):
        if obj.permId in visited:
            return None
        visited.add(obj.permId)
        model = obj if obj.type == openbis_type else None
        for parent in openbis_session.get_objects(withChildren=obj.identifier):
            if parent.type in (openbis_type, "GEOMETRY_OPTIMISATION"):
                ancestor = visit(parent)
                if ancestor is not None:
                    model = ancestor
        return model

    return visit(openbis_object)


def find_openbis_simulations(ob_session, root_obj, simulation_types):
    simulation_objects = set()
    visited = set()
    stack = [root_obj]

    while stack:
        current_obj = stack.pop()
        current_id = str(
            getattr(current_obj, "permId", None)
            or getattr(current_obj, "identifier", id(current_obj))
        )
        if current_id in visited:
            continue
        visited.add(current_id)

        for child_ident in current_obj.children or []:
            child_object = get_openbis_object(
                ob_session,
                sample_ident=child_ident,
            )
            child_type = str(getattr(child_object.type, "code", child_object.type))
            if child_type in simulation_types.values():
                simulation_objects.add(child_object)
            stack.append(child_object)

    return simulation_objects


def uploaded_files(files_widget):
    """Return uploaded files in one immutable ipywidgets-version-neutral form."""
    value = files_widget.value
    # ipywidgets 7 exposes a filename-keyed mapping, whereas ipywidgets 8
    # exposes a tuple of uploaded-file mappings. Supporting both shapes keeps
    # uploads working across widget versions without changing the upload contract.
    if isinstance(value, dict):
        items = value.items()
    else:
        items = (
            (file_info.get("name", "uploaded-file"), file_info) for file_info in value
        )
    return tuple(
        {"name": str(filename), "content": bytes(file_info["content"])}
        for filename, file_info in items
    )


def upload_datasets(
    ob_session,
    ob_object,
    files_widget,
    props,
    dataset_type,
    filename_filter=None,
):
    with contextlib.redirect_stdout(_discarded_stdout):
        for uploaded_file in uploaded_files(files_widget):
            filename = uploaded_file["name"]
            if filename_filter is not None and not filename_filter(filename):
                continue
            write_file(uploaded_file["content"], filename)
            try:
                create_openbis_dataset(
                    ob_session,
                    type=dataset_type,
                    sample=ob_object,
                    files=[filename],
                    props=props,
                )
            finally:
                os.remove(filename)


def normalize_openbis_eln_url(url):
    """Return an ELN-LIMS URL with exactly one openBIS context segment."""
    if not url:
        return ""
    parts = urlsplit(str(url))
    marker = "/webapp/eln-lims"
    path = parts.path or ""
    if marker in path:
        prefix, suffix = path.split(marker, 1)
        prefix = prefix.rstrip("/")
        while prefix.endswith("/openbis/openbis"):
            prefix = prefix[: -len("/openbis")]
        if not prefix.endswith("/openbis"):
            prefix = f"{prefix}/openbis"
        path = f"{prefix}{marker}{suffix}"
    elif path in {"", "/"} or path.rstrip("/").endswith("/openbis"):
        path = path.rstrip("/")
        while path.endswith("/openbis/openbis"):
            path = path[: -len("/openbis")]
        if not path.endswith("/openbis"):
            path = f"{path}/openbis"
        path = f"{path}{marker}/"
    else:
        return str(url)
    return urlunsplit(parts._replace(path=path))


def openbis_connection_status_widget(config, openbis_session):
    """Build the common connection status shown by every notebook interface."""
    key = "enable_status" if openbis_session is not None else "disable_status"
    return ipw.HTML(value=config["home_page"][key])


def connect_openbis_aiida(eln_url=None):
    try:
        ELN_CONFIG.parent.mkdir(
            parents=True, exist_ok=True
        )  # making sure that the folder exists.
        config = read_json(ELN_CONFIG)
        if not eln_url:
            eln_url = config["default"]
        eln_token = config[eln_url]["token"]
        openbis_session, session_data = connect_openbis(eln_url, eln_token)
    except KeyError:
        eln_token = ""
        openbis_session, session_data = None, None
    except FileNotFoundError:
        eln_token = ""
        openbis_session, session_data = None, None
    if openbis_session is not None:
        try:
            from .chemical_index_worker import prepare_index_in_background

            paths = read_openbis_config()["Collections"]["Paths"]
            collections = [
                paths[key]
                for key in ("Precursor Molecule", "Product Molecule")
                if paths.get(key)
            ]
            prepare_index_in_background(openbis_session, collections, uuid_lists=True)
        except (OSError, ValueError) as error:
            # Index availability never prevents using the connected ELN.
            logging.getLogger(__name__).info(
                "Local search index unavailable (%s)", type(error).__name__
            )
    return openbis_session, session_data


def connect_openbis(eln_url, eln_token):
    try:
        session_data = {"url": eln_url, "token": eln_token}
        openbis_session = Openbis(eln_url, verify_certificates=False)
        openbis_session.set_token(eln_token)
    except Exception as error:  # noqa: BLE001 - connection failures vary by client stack
        logging.getLogger(__name__).info(
            "openBIS connection unavailable (%s)", type(error).__name__
        )
        openbis_session = None
        session_data = {}

    return openbis_session, session_data


def get_next_collection_code(openbis_session, collection_type):
    prefix = f"{collection_type}_"
    codes = [
        collection.code
        for collection in openbis_session.get_experiments(type=collection_type)
    ]

    # Soft-deleted collections still occupy their identifiers. The pyBIS
    # get_deletions() DataFrame drops the identifier needed to recover the code.
    deletions = openbis_session._post_request(
        openbis_session.as_v3,
        {
            "method": "searchDeletions",
            "params": [
                openbis_session.token,
                {"@type": "as.dto.deletion.search.DeletionSearchCriteria"},
                {
                    "@type": "as.dto.deletion.fetchoptions.DeletionFetchOptions",
                    "deletedObjects": {
                        "@type": "as.dto.deletion.fetchoptions.DeletedObjectFetchOptions"
                    },
                },
            ],
        },
    )
    for deletion in deletions["objects"]:
        codes.extend(
            item["identifier"].rsplit("/", 1)[-1]
            for item in deletion["deletedObjects"]
            if item["entityKind"] == "EXPERIMENT"
        )

    numbers = (
        int(code[len(prefix) :])
        for code in codes
        if code.startswith(prefix) and code[len(prefix) :].isdecimal()
    )
    return f"{prefix}{max(numbers, default=0) + 1}"


def create_openbis_dataset(openbis_session, **kwargs):
    # pyBIS may print an authenticated request on error; discard library stdout.
    with contextlib.redirect_stdout(_discarded_stdout):
        upload_diagnostics.record_files(kwargs.get("files") or [])
        sample_id = upload_diagnostics.public_id(
            getattr(kwargs.get("sample"), "permId", None)
        )
        with upload_diagnostics.phase("dataset_preparation", sample_permid=sample_id):
            openbis_ds = openbis_session.new_dataset(**kwargs)
        with (
            upload_diagnostics.observe_dataset(openbis_ds),
            upload_diagnostics.phase("dataset_save", sample_permid=sample_id),
        ):
            openbis_ds.save()


def delete_openbis_object(openbis_object):
    with contextlib.redirect_stdout(_discarded_stdout):
        openbis_object.delete("Deleted by AiiDA Lab interface")


def update_openbis_object(openbis_object):
    with contextlib.redirect_stdout(_discarded_stdout):
        openbis_object.save()


def create_openbis_object(openbis_session, **kwargs):
    with contextlib.redirect_stdout(_discarded_stdout):
        openbis_object = openbis_session.new_object(**kwargs)
        openbis_object.save()
        return openbis_object


def create_openbis_collection(openbis_session, **kwargs):
    with contextlib.redirect_stdout(_discarded_stdout):
        collection_type = kwargs.get("type", "")
        collection_code = kwargs.get("code", "")
        if collection_code == "":
            collection_code = get_next_collection_code(openbis_session, collection_type)
            kwargs["code"] = collection_code

        collection = openbis_session.new_collection(**kwargs)
        collection.save()
        return collection


def find_instrument_components(openbis_session, instrument_permid, components_types):
    display(Javascript(data="alert('Loading instrument components...')"))

    obj = openbis_session.get_object(instrument_permid)
    obj_type = str(obj.type)

    assignments_df = (
        get_openbis_object_type(openbis_session, type=obj_type)
        .get_property_assignments()
        .df
    )
    component_ids_to_fetch = []

    for _, row in assignments_df.iterrows():
        prop_code = row["code"]
        prop_type = row.get("dataType")
        if not prop_type:
            prop_type = get_openbis_property_type(openbis_session, prop_code).dataType

        if prop_type == "SAMPLE":
            prop_value = obj.props[prop_code.lower()]
            if prop_value:
                if not isinstance(prop_value, list):
                    prop_value = [prop_value]

                component_ids_to_fetch.extend(prop_value)
    all_components = defaultdict(list)
    if component_ids_to_fetch:
        for comp_id in component_ids_to_fetch:
            comp_obj = get_openbis_object(openbis_session, sample_ident=comp_id)
            comp_obj_type = str(comp_obj.type)
            if comp_obj_type in components_types:
                all_components[comp_obj_type].append(comp_obj)
    return dict(all_components)


def generate_openbis_object_history_url(openbis_session, openbis_object):
    base_url = normalize_openbis_eln_url(openbis_session.url)
    obj_id = openbis_object.permId
    url = f"{base_url}?viewName=showSampleHierarchyPage&viewData={obj_id}"
    return url


def generate_openbis_object_url(openbis_session, openbis_object):
    """Build an ELN link from an openBIS object or a stored permId."""
    base_url = normalize_openbis_eln_url(openbis_session.url)
    permid = (
        openbis_object if isinstance(openbis_object, str) else openbis_object.permId
    )
    view_data = quote(
        json.dumps({"permIdOrIdentifier": permid}, separators=(",", ":")), safe=":"
    )
    return f"{base_url}?viewName=showViewSamplePageFromPermId&viewData={view_data}"


def generate_openbis_dataset_url(openbis_session, openbis_dataset):
    base_url = normalize_openbis_eln_url(openbis_session.url)
    obj_id = openbis_dataset.permId
    url = f"{base_url}?viewName=showViewDataSetPageFromPermId&viewData=%7B%22permIdOrIdentifier%22:%22{obj_id}%22%7D"
    return url


# General functions
def clone_widgets_empty(widgets):
    new_widgets = []
    for w in widgets:
        cls = w.__class__
        kwargs = {}

        kwargs["layout"] = w.layout

        if isinstance(w, ipw.Dropdown):
            kwargs["options"] = w.options

        new_widgets.append(cls(**kwargs))
    return new_widgets


def full_listdir(path):
    return [f"{path}{os.sep}{filepath}" for filepath in os.listdir(path)]


def is_quantity_value(d):
    d_keys = set(d.keys())
    if d_keys == {"value", "unit"}:
        return True
    else:
        return False


def is_valid_json(string):
    try:
        obj = json.loads(string)
        if isinstance(obj, dict):
            return True  # Accept JSON objects
        if isinstance(obj, list) and all(isinstance(item, dict) for item in obj):
            return True  # Accept lists of JSON objects
        return False  # Reject lists and other types
    except (ValueError, TypeError):
        return False


def read_json(filename):
    with open(filename, "r") as file:
        return json.load(file)


def read_yaml(filepath: str):
    return yaml.safe_load(open(filepath, "r"))


def write_json(json_content, filename):
    with open(filename, "w") as file:
        json.dump(json_content, file, indent=4)


def read_file(filename):
    return open(filename, "rb").read()


def write_file(file_content, filename):
    with open(filename, "wb") as f:  # Save file content
        f.write(file_content)


def get_current_datetime():
    return datetime.datetime.now()


def convert_datetime_to_string(dt):
    return dt.strftime("%Y%m%d%H%M%S")


def remove_digits_from_string(string):
    return "".join([i for i in string if not i.isdigit()])


def is_nan(var):
    """Function to verify whether it is a NaN."""
    return var != var


def is_numeric(s):
    try:
        float(s)  # Attempt conversion to float
        return True
    except ValueError:
        return False


def stringify_quantity_value(json_obj, unit_type):
    if isinstance(json_obj, str):
        json_obj = json.loads(json_obj)

    value = json_obj["value"]
    unit = json_obj[unit_type]
    quantity_value_str = ""
    if value:
        quantity_value_str = f"{value} {unit}"

    return quantity_value_str
