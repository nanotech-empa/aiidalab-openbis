import hashlib
import html
import json
import logging
import math
import re
import shutil
import subprocess
import tempfile
import threading
import time
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit
from uuid import UUID

import ipywidgets as ipw
import pandas as pd
from aiida import orm
from IPython.display import Javascript, display
from traitlets import TraitError

from . import (
    aiida_archives,
    aiida_utils,
    export_recovery,
    export_status,
    manual_simulations,
    simulation_schema,
    utils,
    widgets,
)
from .widget_lifecycle import close_owned_widgets

logger = logging.getLogger(__name__)

OPENBIS_CONFIG = utils.read_json(utils.APP_ROOT / "config/openbis_config.json")
MATERIALS_CONCEPTS_TYPES = OPENBIS_CONFIG["OpenBIS Materials Concepts Types"]
SIMULATION_TYPES = OPENBIS_CONFIG["Simulations"]["Types"]
SIMULATION_EXPORT_TYPES = OPENBIS_CONFIG["Simulation Export Types"]
OPENBIS_OBJECT_TYPES = OPENBIS_CONFIG["OpenBIS Types"]
OPENBIS_COLLECTIONS_PATHS = OPENBIS_CONFIG["Collections"]["Paths"]
WORKCHAIN_VIEWERS = OPENBIS_CONFIG["Workchain Viewers"]
WORKCHAIN_RESULT_VIEWERS = OPENBIS_CONFIG.get("Workchain Result Viewers", {})

_CREATE_NEW = "__create_new_openbis_object__"
_INFERRED_MOLECULE_ATTR = "_aiidalab_inferred_openbis_molecule"
_DOWNLOAD_ROOT = Path(__file__).resolve().parent.parent / "temp_dataset_download"
_DOWNLOAD_LIFETIME_SECONDS = 600
_FUZZY_MATCH_THRESHOLD = 65
_RESULT_ROLE_LABELS = {
    "geometry_optimization": "Geometry optimization",
    "energy_calculation": "Energy calculation",
    "charge_analysis": "Charge analysis",
    "bands": "Electronic band structure",
    "pdos": "Projected density of states",
    "band_unfolding": "Band unfolding",
    "minimum_energy_path": "Minimum energy path",
    "spm": "SPM simulation",
    "vibrational_spectroscopy": "Vibrational spectroscopy",
}
_FUZZY_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "the",
    "this",
    "to",
    "very",
    "with",
}


def _popup(message):
    """Show a compact notebook popup without interpolating JavaScript code."""
    display(Javascript(data=f"alert({json.dumps(str(message))})"))


def _first_uploaded_file(files_widget):
    """Return one uploaded file in a stable internal representation."""
    uploaded = utils.uploaded_files(files_widget)
    return uploaded[0] if uploaded else None


def _preview_image_widget(content, filename):
    """Display a proportionally resampled preview at its actual pixel size."""
    content, image_format, size = aiida_utils._resample_preview_content(
        content, filename
    )
    kwargs = {
        "value": content,
        "format": image_format,
    }
    if size is not None:
        kwargs.update(width=str(size[0]), height=str(size[1]))
    return ipw.Image(**kwargs)


def _selected_preview(entry):
    """Use the same precedence for the visible thumbnail and the exported bytes."""
    uploaded = _first_uploaded_file(entry["uploader"])
    suggestion = entry["suggestion"]
    selected = uploaded or entry.get("selected_preview")
    if selected is None and suggestion["content"] is not None:
        selected = {"name": suggestion["name"], "content": suggestion["content"]}
    return (
        {"name": selected["name"], "content": selected["content"]}
        if selected is not None
        else None
    )


def _preview_choice_controls(suggestion):
    """Shared preview controls for a new result or an incomplete saved export."""
    preview_box = ipw.VBox()
    uploader = ipw.FileUpload(
        accept=".jpg,.jpeg,.png", multiple=False, description="Replace preview"
    )
    status = ipw.HTML()
    entry = {"suggestion": suggestion, "uploader": uploader}

    def refresh(_change=None):
        selected = _selected_preview(entry)
        previous = preview_box.children
        preview_box.children = [
            _preview_image_widget(selected["content"], selected["name"])
            if selected is not None
            else ipw.HTML(
                "<p style='color:#b00020'>No suggestion could be generated: "
                f"{html.escape(str(suggestion['error']))}</p>"
            )
        ]
        close_owned_widgets(*previous)
        if _first_uploaded_file(uploader):
            label = f"Replacement file: {selected['name']}"
        elif entry.get("selected_preview"):
            label = entry["selected_preview"]["label"]
        elif selected is not None:
            label = "Suggested image will be used unless you choose another."
        else:
            label = "Choose a calculated map or upload a replacement before exporting."
        status.value = f"<p><b>Image in use:</b> {html.escape(label)}</p>"

    def use_map(preview):
        entry["selected_preview"] = preview
        # An explicit map choice replaces an earlier uploaded image, too.
        uploader.value = ()
        refresh()

    controls = []
    if (
        suggestion.get("process_label") == "Cp2kStmWorkChain"
        and suggestion.get("result_role") == "spm"
    ):
        from .stm_previews import StmPreviewPicker

        picker = StmPreviewPicker(suggestion["source_uuid"], use_map)
        entry["map_picker"] = picker
        controls.append(picker)
    controls.extend([uploader, status])
    uploader.observe(refresh, names="value")
    entry["upload_callback"] = refresh
    refresh()
    return [preview_box, *controls], entry


def _declared_archive_root_uuid(aiida_node_object):
    """The single main process declared by this archive object."""
    return aiida_archives.workflow_uuid(
        aiida_utils._openbis_property(aiida_node_object, "wfms_uuid")
    )


class ImportSimulationsWidget(ipw.VBox):
    def __init__(self, openbis_session):
        super().__init__()
        self.openbis_session = openbis_session

        self.select_molecules_title = ipw.HTML(
            value="<span style='font-weight: bold; font-size: 20px;'>Select molecules</span>"
        )

        self.select_reacprod_concepts_title = ipw.HTML(
            value="<span style='font-weight: bold; font-size: 20px;'>Select product molecules</span>"
        )

        self.select_slab_title = ipw.HTML(
            value=(
                "<span style='font-weight: bold; font-size: 20px;'>"
                "Select material or slab</span>"
            )
        )

        self.search_simulations_title = ipw.HTML(
            value=(
                "<span style='font-weight: bold; font-size: 20px;'>"
                "Search simulations in openBIS</span>"
            )
        )

        self.molecules_accordion = ipw.Accordion()
        self.add_molecule_button = ipw.Button(
            description="Add molecule",
            disabled=False,
            button_style="success",
            tooltip="Add molecule",
            layout=ipw.Layout(width="150px", height="25px"),
        )

        self.reacprod_concepts_accordion = ipw.Accordion()
        product_molecules_available = (
            "Molecule" in widgets.OPENBIS_OBJECT_TYPES
            and "Product Molecule" in widgets.OPENBIS_COLLECTIONS_PATHS
        )
        self.add_reacprod_concept_button = ipw.Button(
            description=(
                "Add product molecule"
                if product_molecules_available
                else "Product molecules unavailable"
            ),
            disabled=not product_molecules_available,
            button_style="success",
            tooltip=(
                "Add product molecule"
                if product_molecules_available
                else "The configured openBIS product molecule collection is unavailable"
            ),
            layout=ipw.Layout(width="230px", height="25px"),
        )

        self.select_material_title = ipw.HTML(
            value="<span style='font-weight: bold; font-size: 20px;'>Select material</span>"
        )

        material_type_options = [
            (key, value) for key, value in MATERIALS_CONCEPTS_TYPES.items()
        ]
        material_type_options.insert(0, ("Select material type...", "-1"))

        self.material_type_dropdown = ipw.Dropdown(
            options=material_type_options, value=material_type_options[0][1]
        )

        self.material_details_vbox = ipw.VBox()

        search_text_style = {"description_width": "140px"}
        search_text_layout = ipw.Layout(width="600px")
        self.name_search_text = ipw.Text(
            description="Name",
            placeholder="Optional name search",
            style=search_text_style,
            layout=search_text_layout,
        )
        self.comments_search_text = ipw.Text(
            description="Comments",
            placeholder="Optional comments search",
            style=search_text_style,
            layout=search_text_layout,
        )
        self.text_match_mode_dropdown = ipw.Dropdown(
            description="Text matching",
            options=[
                ("Fuzzy (typo tolerant)", "fuzzy"),
                ("Contains all words", "all_words"),
            ],
            value="fuzzy",
            style=search_text_style,
            layout=search_text_layout,
        )
        simulation_type_options = [("All simulation types", "")]
        simulation_type_options.extend(SIMULATION_TYPES.items())
        self.simulation_type_search_dropdown = ipw.Dropdown(
            description="Simulation type",
            options=simulation_type_options,
            value="",
            style=search_text_style,
            layout=search_text_layout,
        )
        self.archive_status_dropdown = ipw.Dropdown(
            description="Archive status",
            options=[
                ("All", "all"),
                ("AiiDA archive", "archive"),
                ("Data only", "data_only"),
            ],
            value="all",
            style=search_text_style,
            layout=search_text_layout,
        )
        self.search_filters_box = ipw.VBox(
            [
                self.name_search_text,
                self.comments_search_text,
                self.text_match_mode_dropdown,
                self.simulation_type_search_dropdown,
                self.archive_status_dropdown,
            ]
        )

        self.search_logical_operator_dropdown = ipw.Dropdown(
            description="Match materials",
            value="AND",
            options=[
                ("All selected materials", "AND"),
                ("Any selected material", "OR"),
            ],
            disabled=True,
            style=search_text_style,
            layout=search_text_layout,
        )
        self.search_button = ipw.Button(
            description="Search",
            disabled=False,
            icon="search",
            tooltip="Search simulations in openBIS",
            layout=ipw.Layout(width="110px", height="30px"),
        )
        self.search_logical_operator_hbox = ipw.HBox(
            children=[
                self.search_logical_operator_dropdown,
                self.search_button,
            ]
        )
        self.search_operator_help = ipw.HTML(
            value=(
                "<small>No material filters selected: all simulations are searched. "
                "All/Any applies only when two or more materials are selected.</small>"
            )
        )

        self.found_simulations_label = ipw.Label(value="Found simulations: 0")
        self.found_simulations_select_multiple = ipw.SelectMultiple(
            description="",
            disabled=False,
            layout=ipw.Layout(width="850px", height="180px"),
            style={"description_width": "110px"},
        )
        self.clear_simulations_button = ipw.Button(
            description="Clear all",
            icon="times",
            layout=ipw.Layout(width="120px"),
        )
        self.found_simulations_hbox = ipw.HBox(
            children=[
                self.found_simulations_label,
                self.found_simulations_select_multiple,
                self.clear_simulations_button,
            ]
        )

        self.import_simulations_button = ipw.Button(
            description="Import into AiiDA",
            tooltip="Import the AiiDA archives linked to the selected simulations",
            icon="download",
            disabled=True,
            layout=ipw.Layout(width="180px", height="50px"),
        )
        self.download_simulation_data_button = ipw.Button(
            description="Download data",
            tooltip="Download data files or linked .aiida archives in the browser",
            icon="download",
            disabled=True,
            layout=ipw.Layout(width="180px", height="50px"),
        )
        self._simulation_archive_by_permid = {}

        self.import_simulations_message_html = ipw.HTML()
        self.download_simulation_data_message_html = ipw.HTML()

        # Increase search button icon size
        increase_search_button = ipw.HTML(
            """<style>
            .fa-search {font-size: 1.5em !important;}
            .fa-download {font-size: 2em !important;}
            </style>
            """
        )

        # Add functionality to the widgets
        self.material_type_dropdown.observe(
            self.load_material_type_widgets, names="value"
        )
        self.material_type_dropdown.observe(
            self._update_material_match_controls, names="value"
        )
        self.molecules_accordion.observe(
            self._update_material_match_controls, names="children"
        )
        self.reacprod_concepts_accordion.observe(
            self._update_material_match_controls, names="children"
        )
        self.add_molecule_button.on_click(self.add_molecule)
        self.add_reacprod_concept_button.on_click(self.add_reacprod_concept)
        self.search_button.on_click(self.search_simulations)
        self.import_simulations_button.on_click(self.import_aiida_nodes)
        self.download_simulation_data_button.on_click(self.download_simulation_data)
        self.clear_simulations_button.on_click(self.clear_simulation_selection)
        self.found_simulations_select_multiple.observe(
            self._update_action_buttons, names="value"
        )

        self.children = [
            self.select_molecules_title,
            self.molecules_accordion,
            self.add_molecule_button,
            self.select_reacprod_concepts_title,
            self.reacprod_concepts_accordion,
            self.add_reacprod_concept_button,
            self.select_slab_title,
            self.material_type_dropdown,
            self.material_details_vbox,
            self.search_simulations_title,
            self.search_filters_box,
            self.search_logical_operator_hbox,
            self.search_operator_help,
            increase_search_button,
            self.found_simulations_hbox,
            ipw.HBox(
                [
                    self.import_simulations_button,
                    self.download_simulation_data_button,
                ]
            ),
            self.import_simulations_message_html,
            self.download_simulation_data_message_html,
        ]

    @staticmethod
    def _normalize_search_text(value):
        normalized = unicodedata.normalize("NFKD", str(value or ""))
        normalized = "".join(
            character
            for character in normalized
            if not unicodedata.combining(character)
        )
        return " ".join(normalized.casefold().split())

    @classmethod
    def _search_words(cls, value, remove_stopwords=False):
        words = re.findall(r"[a-z0-9]+", cls._normalize_search_text(value))
        if remove_stopwords:
            significant = [word for word in words if word not in _FUZZY_STOPWORDS]
            if significant:
                return significant
        return words

    @classmethod
    def _fuzzy_score(cls, query, candidate):
        query = cls._normalize_search_text(query)
        candidate = cls._normalize_search_text(candidate)
        if not query or not candidate:
            return 0
        if query == candidate:
            return 100

        character_score = 100 * SequenceMatcher(None, query, candidate).ratio()
        if query in candidate:
            character_score = max(character_score, 95)

        query_words = cls._search_words(query, remove_stopwords=True)
        candidate_words = cls._search_words(candidate, remove_stopwords=True)
        token_score = 0
        if query_words and candidate_words:
            token_score = (
                100
                * sum(
                    max(
                        SequenceMatcher(None, query_word, candidate_word).ratio()
                        for candidate_word in candidate_words
                    )
                    for query_word in query_words
                )
                / len(query_words)
            )

        sorted_word_score = (
            100
            * SequenceMatcher(
                None,
                " ".join(sorted(query_words)),
                " ".join(sorted(candidate_words)),
            ).ratio()
        )
        return round(max(character_score, token_score, sorted_word_score))

    @classmethod
    def _text_matches(cls, query, candidate, mode):
        if not cls._normalize_search_text(query):
            return True, 100
        if mode == "all_words":
            query_words = cls._search_words(query)
            candidate_words = set(cls._search_words(candidate))
            matches = bool(query_words) and all(
                word in candidate_words for word in query_words
            )
            return matches, 100 if matches else 0

        score = cls._fuzzy_score(query, candidate)
        return score >= _FUZZY_MATCH_THRESHOLD, score

    @staticmethod
    def _simulation_type_code(simulation):
        return str(getattr(simulation.type, "code", simulation.type))

    @staticmethod
    def _simulation_has_archive(simulation):
        return bool(aiida_utils._openbis_property(simulation, "aiida_node"))

    @classmethod
    def _filter_simulations(
        cls,
        simulations,
        name_query="",
        comments_query="",
        match_mode="fuzzy",
        simulation_type="",
        archive_status="all",
    ):
        filtered = []
        scores = {}
        fuzzy_search_active = match_mode == "fuzzy" and (
            cls._normalize_search_text(name_query)
            or cls._normalize_search_text(comments_query)
        )

        for simulation in simulations:
            if (
                simulation_type
                and cls._simulation_type_code(simulation) != simulation_type
            ):
                continue

            has_archive = cls._simulation_has_archive(simulation)
            if archive_status == "archive" and not has_archive:
                continue
            if archive_status == "data_only" and has_archive:
                continue

            name = aiida_utils._openbis_property(simulation, "name") or ""
            comments = aiida_utils._openbis_property(simulation, "comments") or ""
            name_matches, name_score = cls._text_matches(name_query, name, match_mode)
            comments_match, comments_score = cls._text_matches(
                comments_query, comments, match_mode
            )
            if not name_matches or not comments_match:
                continue

            filtered.append(simulation)
            if fuzzy_search_active:
                active_scores = []
                if cls._normalize_search_text(name_query):
                    active_scores.append(name_score)
                if cls._normalize_search_text(comments_query):
                    active_scores.append(comments_score)
                scores[str(simulation.permId)] = round(
                    sum(active_scores) / len(active_scores)
                )

        return filtered, scores

    def _selected_parent_permids(self):
        parent_permids = []
        for molecule_widget in self.molecules_accordion.children:
            value = molecule_widget.dropdown.value
            if value not in (None, "", "-1"):
                parent_permids.append(str(value))

        if (
            self.material_type_dropdown.value != "-1"
            and self.material_details_vbox.children
        ):
            select_material_box = self.material_details_vbox.children[0]
            if select_material_box.children:
                value = select_material_box.children[0].value
                if value not in (None, "", "-1"):
                    parent_permids.append(str(value))

        for concept_widget in self.reacprod_concepts_accordion.children:
            value = concept_widget.dropdown.value
            if value not in (None, "", "-1"):
                parent_permids.append(str(value))

        return parent_permids

    @staticmethod
    def _combine_simulation_permids(permid_sets, logical_operator):
        if not permid_sets:
            return set()
        combined = set(permid_sets[0])
        for permids in permid_sets[1:]:
            if logical_operator == "OR":
                combined.update(permids)
            else:
                combined.intersection_update(permids)
        return combined

    def _update_material_match_controls(self, _change=None):
        material_count = len(self._selected_parent_permids())
        self.search_logical_operator_dropdown.disabled = material_count < 2
        if material_count == 0:
            message = (
                "No material filters selected: all simulations are searched. "
                "All/Any applies only when two or more materials are selected."
            )
        elif material_count == 1:
            message = (
                "One material filter selected. Add another material to choose "
                "between matching all or any."
            )
        else:
            message = "All requires every selected material; Any requires at least one."
        self.search_operator_help.value = f"<small>{message}</small>"

    def _update_action_buttons(self, _change=None):
        selected = tuple(self.found_simulations_select_multiple.value)
        self.download_simulation_data_button.disabled = not selected
        self.import_simulations_button.disabled = not any(
            self._simulation_archive_by_permid.get(str(permid), False)
            for permid in selected
        )

    def _all_simulations(self, simulation_type=""):
        type_codes = (
            [simulation_type]
            if simulation_type
            else list(dict.fromkeys(SIMULATION_TYPES.values()))
        )
        simulations = {}
        for type_code in type_codes:
            objects = utils.get_openbis_objects(
                self.openbis_session,
                type=type_code,
            )
            if objects is None:
                continue
            for simulation in objects:
                simulations[str(simulation.permId)] = simulation
        return list(simulations.values())

    def _simulations_from_materials(self, parent_permids, logical_operator):
        simulations_by_permid = {}
        parent_result_sets = []
        for parent_permid in parent_permids:
            parent_object = utils.get_openbis_object(
                self.openbis_session,
                sample_ident=parent_permid,
            )
            simulations = utils.find_openbis_simulations(
                self.openbis_session,
                parent_object,
                SIMULATION_TYPES,
            )
            permids = set()
            for simulation in simulations:
                permid = str(simulation.permId)
                permids.add(permid)
                simulations_by_permid[permid] = simulation
            parent_result_sets.append(permids)

        selected_permids = self._combine_simulation_permids(
            parent_result_sets,
            logical_operator,
        )
        return [simulations_by_permid[permid] for permid in selected_permids]

    @staticmethod
    def _simulation_label(simulation, match_score=None):
        name = aiida_utils._openbis_property(simulation, "name") or simulation.permId
        type_code = getattr(simulation.type, "code", simulation.type)
        availability = (
            "AiiDA archive"
            if aiida_utils._openbis_property(simulation, "aiida_node")
            else "data only"
        )
        score_label = f" [{match_score}% match]" if match_score is not None else ""
        return (
            f"{name} - {type_code} ({simulation.permId}) [{availability}]{score_label}"
        )

    @classmethod
    def _simulation_options(cls, simulations, scores=None):
        scores = scores or {}
        ordered = sorted(
            simulations,
            key=lambda item: (
                cls._simulation_label(item).lower(),
                str(item.permId),
            ),
        )
        ordered.sort(
            key=lambda item: str(getattr(item, "registrationDate", "") or ""),
            reverse=True,
        )
        if scores:
            ordered.sort(
                key=lambda item: scores.get(str(item.permId), 0),
                reverse=True,
            )
        return [
            (
                cls._simulation_label(
                    simulation,
                    match_score=scores.get(str(simulation.permId)),
                ),
                str(simulation.permId),
            )
            for simulation in ordered
        ]

    @staticmethod
    def _partition_simulations_by_archive(simulations):
        archive_simulations = {}
        data_only_simulations = []
        for simulation in simulations:
            archive_id = aiida_utils._openbis_property(simulation, "aiida_node")
            if archive_id:
                archive_simulations.setdefault(str(archive_id), []).append(simulation)
            else:
                data_only_simulations.append(simulation)
        return archive_simulations, data_only_simulations

    @staticmethod
    def _simulation_names(simulations):
        return ", ".join(
            html.escape(
                str(
                    aiida_utils._openbis_property(simulation, "name")
                    or simulation.permId
                )
            )
            for simulation in simulations
        )

    def _selected_simulation_objects(self):
        return [
            utils.get_openbis_object(
                self.openbis_session,
                sample_ident=simulation_permid,
            )
            for simulation_permid in self.found_simulations_select_multiple.value
        ]

    def _simulation_dependencies(self, selected_simulations):
        """Return selected simulations plus archive-bearing scientific ancestors."""
        simulation_types = set(SIMULATION_TYPES.values())
        traversable_types = simulation_types | {OPENBIS_OBJECT_TYPES["Atomistic Model"]}
        ordered = []
        visited = set()

        def visit(openbis_object):
            permid = str(openbis_object.permId)
            if permid in visited:
                return
            visited.add(permid)
            type_code = ImportSimulationsWidget._simulation_type_code(openbis_object)
            if type_code not in traversable_types:
                return

            for parent in getattr(openbis_object, "parents", ()) or ():
                if hasattr(parent, "permId"):
                    parent_object = parent
                else:
                    parent_object = utils.get_openbis_object(
                        self.openbis_session,
                        sample_ident=str(parent),
                    )
                visit(parent_object)

            if type_code in simulation_types:
                ordered.append(openbis_object)

        for simulation in selected_simulations:
            visit(simulation)
        return ordered

    def select_simulation_from_url(self, notebook_url):
        """Preselect the exact search result on the connected openBIS instance."""
        query = parse_qs(urlsplit(notebook_url).query, keep_blank_values=True)
        if "simulation_permid" not in query:
            return
        identifiers = query["simulation_permid"]
        expected = query.get("openbis_instance", [])
        connected = str(self.openbis_session.url).rstrip("/")
        if expected != [connected]:
            self.import_simulations_message_html.value = (
                "The selected simulation belongs to another openBIS connection. "
                "Connect to that instance and reopen the import link."
            )
            return
        if len(identifiers) != 1 or not re.fullmatch(r"[0-9]+-[0-9]+", identifiers[0]):
            self.import_simulations_message_html.value = (
                "Invalid simulation permID in the import link."
            )
            return
        permid = identifiers[0]
        try:
            simulation = utils.get_openbis_object(
                self.openbis_session, sample_ident=permid
            )
            if (
                str(simulation.permId) != permid
                or self._simulation_type_code(simulation) not in SIMULATION_TYPES.values()
            ):
                raise ValueError("Not an importable simulation")
            options = self._simulation_options([simulation])
            has_archive = self._simulation_has_archive(simulation)
        except Exception as error:  # pyBIS exceptions may contain authenticated requests.
            logger.info("Import handoff selection unavailable (%s)", type(error).__name__)
            self.import_simulations_message_html.value = (
                "The selected simulation is unavailable in this openBIS connection."
            )
            return
        self._simulation_archive_by_permid = {permid: has_archive}
        self.found_simulations_select_multiple.options = options
        self.found_simulations_select_multiple.value = (permid,)
        self.found_simulations_label.value = "Found simulations: 1"
        self._update_action_buttons()
        self.import_simulations_message_html.value = (
            "Simulation selected. Click Import into AiiDA to import its archive."
            if has_archive else "This simulation has no linked AiiDA archive. Use Download data instead."
        )

    def search_simulations(self, _button=None):
        parent_permids = self._selected_parent_permids()
        logical_operator = self.search_logical_operator_dropdown.value
        simulation_type = self.simulation_type_search_dropdown.value

        if parent_permids:
            simulations = self._simulations_from_materials(
                parent_permids,
                logical_operator,
            )
        else:
            simulations = self._all_simulations(simulation_type)

        simulations, scores = self._filter_simulations(
            simulations,
            name_query=self.name_search_text.value,
            comments_query=self.comments_search_text.value,
            match_mode=self.text_match_mode_dropdown.value,
            simulation_type=simulation_type,
            archive_status=self.archive_status_dropdown.value,
        )
        self._simulation_archive_by_permid = {
            str(simulation.permId): self._simulation_has_archive(simulation)
            for simulation in simulations
        }
        self.found_simulations_select_multiple.options = self._simulation_options(
            simulations,
            scores=scores,
        )
        self.found_simulations_select_multiple.value = ()
        count = len(simulations)
        self.found_simulations_label.value = f"Found simulations: {count}"
        self.import_simulations_message_html.value = ""
        self.download_simulation_data_message_html.value = ""
        self._update_action_buttons()

    def clear_simulation_selection(self, _button=None):
        """Clear material filters, text filters, results and pending messages."""
        self.molecules_accordion.children = []
        self.reacprod_concepts_accordion.children = []
        self.material_type_dropdown.value = "-1"
        self.material_details_vbox.children = []
        self.name_search_text.value = ""
        self.comments_search_text.value = ""
        self.text_match_mode_dropdown.value = "fuzzy"
        self.simulation_type_search_dropdown.value = ""
        self.archive_status_dropdown.value = "all"
        self.search_logical_operator_dropdown.value = "AND"
        self.search_logical_operator_dropdown.disabled = True
        self.search_operator_help.value = (
            "<small>No material filters selected: all simulations are searched. "
            "All/Any applies only when two or more materials are selected.</small>"
        )
        self.found_simulations_select_multiple.value = ()
        self.found_simulations_select_multiple.options = ()
        self.found_simulations_label.value = "Found simulations: 0"
        self._simulation_archive_by_permid = {}
        self.import_simulations_message_html.value = ""
        self.download_simulation_data_message_html.value = ""
        self._update_action_buttons()

    @staticmethod
    def _find_aiida_archive_dataset(aiida_node_object):
        archive_files = []
        for dataset in aiida_node_object.get_datasets() or []:
            for filename in dataset.file_list or []:
                if str(filename).lower().endswith(".aiida"):
                    archive_files.append((dataset, str(filename)))

        if not archive_files:
            raise ValueError("The linked AIIDA_NODE has no .aiida archive dataset.")
        if len(archive_files) > 1:
            raise ValueError(
                "The linked AIIDA_NODE has more than one .aiida archive file."
            )
        return archive_files[0]

    @staticmethod
    def _downloaded_dataset_path(destination, dataset, filename):
        expected_path = Path(destination) / str(dataset.permId) / filename
        if expected_path.is_file():
            return expected_path

        candidates = [
            path
            for path in Path(destination).rglob(Path(filename).name)
            if path.is_file()
        ]
        if len(candidates) != 1:
            raise FileNotFoundError(
                f"Could not locate downloaded openBIS file {filename}."
            )
        return candidates[0]

    def _import_aiida_archive(self, aiida_node_permid):
        aiida_node_object = utils.get_openbis_object(
            self.openbis_session,
            sample_ident=aiida_node_permid,
        )
        root_uuid = _declared_archive_root_uuid(aiida_node_object)
        dataset, filename = self._find_aiida_archive_dataset(aiida_node_object)

        with tempfile.TemporaryDirectory(
            prefix="aiidalab-openbis-import-"
        ) as destination:
            dataset.download(files=[filename], destination=destination)
            archive_path = self._downloaded_dataset_path(
                destination,
                dataset,
                filename,
            )
            aiida_archives.validate_root(archive_path, root_uuid)
            result = subprocess.run(
                ["verdi", "archive", "import", str(archive_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            if result.returncode != 0:
                message = result.stderr.strip() or result.stdout.strip()
                raise RuntimeError(message or "AiiDA archive import failed.")

        return (orm.load_node(root_uuid),)

    @staticmethod
    def _viewer_link(simulations, workchain):
        viewer = WORKCHAIN_VIEWERS.get(workchain.process_label)
        if viewer:
            return viewer
        result_viewers = WORKCHAIN_RESULT_VIEWERS.get(
            getattr(workchain, "process_type", None),
            WORKCHAIN_RESULT_VIEWERS.get(workchain.process_label, {}),
        )
        for simulation in simulations:
            type_code = ImportSimulationsWidget._simulation_type_code(simulation)
            viewer = result_viewers.get(type_code)
            if viewer:
                return viewer
        return None

    @classmethod
    def _import_success_message(cls, simulations, workchains):
        simulation_names = cls._simulation_names(simulations)
        if workchains is None:
            workchains = ()
        elif not isinstance(workchains, (list, tuple)):
            workchains = (workchains,)
        else:
            workchains = tuple(workchains)
        if not workchains:
            return (
                f"Imported AiiDA archive for {simulation_names}. "
                "No root process was identified."
            )

        if len(workchains) == 1:
            workchain = workchains[0]
            viewer_link = cls._viewer_link(simulations, workchain)
            if viewer_link:
                notebook_link = f"{viewer_link}?pk={workchain.pk}"
                return (
                    f'<a href="{html.escape(notebook_link, quote=True)}" target="_blank">'
                    f"Imported AiiDA archive for {simulation_names}.</a>"
                )
            return (
                f"Imported AiiDA archive for {simulation_names}. "
                f"Root UUID: {html.escape(str(workchain.uuid))}. "
                f"No viewer is configured for "
                f"{html.escape(workchain.process_label)}."
            )

        root_items = []
        for workchain in workchains:
            label = html.escape(workchain.process_label)
            uuid = html.escape(str(workchain.uuid))
            viewer_link = cls._viewer_link(simulations, workchain)
            if viewer_link:
                notebook_link = html.escape(
                    f"{viewer_link}?pk={workchain.pk}",
                    quote=True,
                )
                root_items.append(
                    f'<li><a href="{notebook_link}" target="_blank">'
                    f"{label} - {uuid}</a></li>"
                )
            else:
                root_items.append(f"<li>{label} - {uuid}</li>")
        return (
            f"Imported AiiDA archive for {simulation_names}. "
            f"Root processes ({len(workchains)}):<ul>" + "".join(root_items) + "</ul>"
        )

    def import_aiida_nodes(self, b):
        selected_simulations = self._selected_simulation_objects()
        if not selected_simulations:
            _popup("Select at least one simulation.")
            self.import_simulations_message_html.value = ""
            return
        selected_simulations = ImportSimulationsWidget._simulation_dependencies(
            self, selected_simulations
        )

        archives, data_only = self._partition_simulations_by_archive(
            selected_simulations
        )
        links = []
        notices = []
        for archive_id, simulations in archives.items():
            try:
                workchain = self._import_aiida_archive(archive_id)
                aiida_utils.record_openbis_exports(self.openbis_session, simulations)
            except Exception as error:  # noqa: BLE001 - surface import errors in UI
                notices.append(
                    f"Could not import the AiiDA archive for "
                    f"{self._simulation_names(simulations)}: {error}"
                )
            else:
                links.append(self._import_success_message(simulations, workchain))

        if data_only:
            notices.append(
                f"{self._simulation_names(data_only)} has no linked AiiDA archive; "
                "use Download data instead."
            )

        self.import_simulations_message_html.value = (
            "<ul>" + "".join(f"<li>{link}</li>" for link in links) + "</ul>"
            if links
            else ""
        )
        if notices:
            _popup(" ".join(notices))

    @staticmethod
    def _dataset_type_code(dataset):
        return str(getattr(dataset.type, "code", dataset.type))

    @classmethod
    def _downloadable_datasets(cls, simulation):
        return [
            dataset
            for dataset in simulation.get_datasets() or []
            if cls._dataset_type_code(dataset) != "ELN_PREVIEW"
        ]

    @classmethod
    def _prepare_archive_download(
        cls, openbis_session, archive_ids, download_root=None
    ):
        root = Path(download_root or _DOWNLOAD_ROOT)
        root.mkdir(parents=True, exist_ok=True)
        destination = Path(
            tempfile.mkdtemp(
                prefix="openbis-aiida-archives-",
                dir=str(root),
            )
        )
        try:
            for archive_id in archive_ids:
                aiida_node = utils.get_openbis_object(
                    openbis_session, sample_ident=archive_id
                )
                dataset, filename = cls._find_aiida_archive_dataset(aiida_node)
                dataset.download(files=[filename], destination=str(destination))
            downloaded_files = sorted(
                path for path in destination.rglob("*.aiida") if path.is_file()
            )
            if not downloaded_files:
                raise ValueError("No linked .aiida archives could be downloaded.")
        except Exception:
            shutil.rmtree(destination, ignore_errors=True)
            raise
        return destination, downloaded_files

    @classmethod
    def _prepare_data_download(cls, simulations, download_root=None):
        root = Path(download_root or _DOWNLOAD_ROOT)
        root.mkdir(parents=True, exist_ok=True)
        destination = Path(
            tempfile.mkdtemp(
                prefix="openbis-simulation-data-",
                dir=str(root),
            )
        )

        try:
            downloaded_datasets = set()
            for simulation in simulations:
                for dataset in cls._downloadable_datasets(simulation):
                    dataset_id = str(dataset.permId)
                    if dataset_id in downloaded_datasets:
                        continue
                    dataset.download(destination=str(destination))
                    downloaded_datasets.add(dataset_id)

            downloaded_files = sorted(
                path for path in destination.rglob("*") if path.is_file()
            )
            if not downloaded_files:
                raise ValueError(
                    "The selected data-only simulations have no downloadable "
                    "non-preview datasets."
                )
        except Exception:
            shutil.rmtree(destination, ignore_errors=True)
            raise

        return destination, downloaded_files

    @staticmethod
    def _remove_download_after_delay(path, delay_seconds):
        time.sleep(delay_seconds)
        shutil.rmtree(path, ignore_errors=True)

    @classmethod
    def _schedule_download_cleanup(cls, path):
        threading.Thread(
            target=cls._remove_download_after_delay,
            args=(path, _DOWNLOAD_LIFETIME_SECONDS),
            daemon=True,
        ).start()

    def download_simulation_data(self, b):
        selected_simulations = self._selected_simulation_objects()
        if not selected_simulations:
            _popup("Select at least one simulation.")
            return

        archives, data_only = self._partition_simulations_by_archive(
            selected_simulations
        )
        prepared = []
        errors = []
        if archives:
            try:
                prepared.append(
                    self._prepare_archive_download(
                        self.openbis_session, tuple(archives)
                    )
                )
            except Exception as error:  # noqa: BLE001 - surface download errors in UI
                errors.append(f"AiiDA archives: {error}")
        if data_only:
            try:
                prepared.append(self._prepare_data_download(data_only))
            except Exception as error:  # noqa: BLE001 - surface download errors in UI
                errors.append(f"Data-only simulations: {error}")

        if not prepared:
            _popup("Could not prepare the download. " + " ".join(errors))
            self.download_simulation_data_message_html.value = ""
            return

        links = []
        for download_directory, downloaded_files in prepared:
            for downloaded_file in downloaded_files:
                relative_path = downloaded_file.relative_to(Path.home())
                href = f"/files/{quote(relative_path.as_posix(), safe='/')}"
                label = downloaded_file.relative_to(download_directory).as_posix()
                links.append(
                    f'<a href="{html.escape(href, quote=True)}" '
                    f'download="{html.escape(downloaded_file.name, quote=True)}" '
                    'target="_blank">'
                    f"{html.escape(label)}</a>"
                )
            self._schedule_download_cleanup(download_directory)

        self.download_simulation_data_message_html.value = (
            "Download: " + ", ".join(links) + ". "
            "These temporary links expire after 10 minutes."
        )
        if errors:
            _popup("Some selected data could not be prepared. " + " ".join(errors))

    def load_material_type_widgets(self, change):
        if self.material_type_dropdown.value == "-1":
            self.material_details_vbox.children = []
            self._update_material_match_controls()
            return
        else:
            material_options = [("Select material...", "-1")]

            material_dropdown = ipw.Dropdown(
                options=material_options, value=material_options[0][1]
            )

            sort_material_label = ipw.Label(
                value="Sort by:",
                layout=ipw.Layout(margin="0px", width="50px"),
                style={"description_width": "initial"},
            )

            name_checkbox = ipw.Checkbox(
                indent=False, layout=ipw.Layout(margin="2px", width="20px")
            )

            name_label = ipw.Label(
                value="Name",
                layout=ipw.Layout(margin="0px", width="50px"),
                style={"description_width": "initial"},
            )

            registration_date_checkbox = ipw.Checkbox(
                indent=False, layout=ipw.Layout(margin="2px", width="20px")
            )

            registration_date_label = ipw.Label(
                value="Registration date",
                layout=ipw.Layout(margin="0px", width="110px"),
                style={"description_width": "initial"},
            )

            select_material_box = ipw.HBox(
                children=[
                    material_dropdown,
                    sort_material_label,
                    name_checkbox,
                    name_label,
                    registration_date_checkbox,
                    registration_date_label,
                ]
            )

            material_details_html = ipw.HTML()

            self.material_details_vbox.children = [
                select_material_box,
                material_details_html,
            ]

            material_type = self.material_type_dropdown.value
            material_objects = utils.get_openbis_objects(
                self.openbis_session, type=material_type
            )
            materials_objects_names_permids = [
                (obj.props["name"], obj.permId) for obj in material_objects
            ]
            material_options += materials_objects_names_permids
            material_dropdown.options = material_options

            def sort_material_dropdown(change):
                options = material_options[1:]

                df = pd.DataFrame(options, columns=["name", "registration_date"])
                if name_checkbox.value and not registration_date_checkbox.value:
                    df = df.sort_values(by="name", ascending=True)
                elif not name_checkbox.value and registration_date_checkbox.value:
                    df = df.sort_values(by="registration_date", ascending=False)
                elif name_checkbox.value and registration_date_checkbox.value:
                    df = df.sort_values(
                        by=["name", "registration_date"], ascending=[True, False]
                    )

                options = list(df.itertuples(index=False, name=None))
                options.insert(0, material_options[0])
                material_dropdown.options = options

            def load_material_details(change):
                obj_permid = material_dropdown.value
                if obj_permid == "-1":
                    return
                else:
                    obj = utils.get_openbis_object(
                        self.openbis_session, sample_ident=obj_permid
                    )
                    obj_props = obj.props.all()
                    obj_details_string = "<div style='border: 1px solid grey; padding: 10px; margin: 10px;'>"
                    for key, value in obj_props.items():
                        if value:
                            prop_type = utils.get_openbis_property_type(
                                self.openbis_session, code=key
                            )
                            prop_label = prop_type.label
                            prop_datatype = prop_type.dataType
                            if prop_datatype == OPENBIS_OBJECT_TYPES["Sample"]:
                                if isinstance(value, list):
                                    prop_obj_names = []
                                    for id in value:
                                        prop_obj = utils.get_openbis_object(
                                            self.openbis_session, sample_ident=id
                                        )
                                        prop_obj_name = prop_obj.props["name"]
                                        prop_obj_names.append(prop_obj_name)
                                    value = ", ".join(prop_obj_names)
                                else:
                                    obj = utils.get_openbis_object(
                                        self.openbis_session, sample_ident=value
                                    )
                                    value = obj.props["name"]

                            elif prop_datatype == "JSON":
                                json_content = json.loads(value)
                                if utils.is_quantity_value(json_content):
                                    value = f"<p>{json_content['value']} {json_content['unit']}</p>"
                                else:
                                    value = "<ul>"
                                    for k, v in json_content.items():
                                        if isinstance(v, dict):
                                            if utils.is_quantity_value(v):
                                                value += f"<li><b>{k}:</b> {v['value']} {v['unit']}</li>"
                                            else:
                                                value += f"<li><b>{k}:</b> {v}</li>"
                                        else:
                                            value += f"<li><b>{k}:</b> {v}</li>"

                                    value += "</ul>"

                            elif (
                                prop_datatype == "XML"
                                and prop_type.metaData["custom_widget"] == "Spreadsheet"
                            ):
                                table_headers = value.headers
                                table_data = value.data

                                # Build table header
                                table_html = "<table style='width:100%; border-collapse:collapse;'>"
                                table_html += "<thead><tr>"
                                for h in table_headers:
                                    table_html += f"<th style='padding:0; text-align:left; font-weight:bold;'>{h}</th>"
                                table_html += "</tr></thead>"

                                # Build table body
                                table_html += "<tbody>"
                                for row in table_data:
                                    table_html += "<tr>"
                                    for cell in row:
                                        table_html += (
                                            f"<td style='padding:0;'>{cell}</td>"
                                        )
                                    table_html += "</tr>"
                                table_html += "</tbody></table>"
                                value = table_html

                            obj_details_string += f"<p><b>{prop_label}:</b> {value}</p>"

                    obj_details_string += "</div>"

                    material_details_html.value = obj_details_string

            name_checkbox.observe(sort_material_dropdown, names="value")
            registration_date_checkbox.observe(sort_material_dropdown, names="value")
            material_dropdown.observe(load_material_details, names="value")
            material_dropdown.observe(
                self._update_material_match_controls,
                names="value",
            )
            self._update_material_match_controls()

    def add_molecule(self, b):
        molecules_accordion_children = list(self.molecules_accordion.children)
        molecule_index = len(molecules_accordion_children)
        molecule_widget = widgets.MoleculeWidget(
            self.openbis_session, self.molecules_accordion, molecule_index
        )
        molecule_widget.dropdown.observe(
            self._update_material_match_controls,
            names="value",
        )
        molecules_accordion_children.append(molecule_widget)
        self.molecules_accordion.children = molecules_accordion_children

    def add_reacprod_concept(self, b):
        reacprod_concepts_accordion_children = list(
            self.reacprod_concepts_accordion.children
        )
        reacprod_concept_index = len(reacprod_concepts_accordion_children)
        reacprod_concept_widget = widgets.MoleculeWidget(
            self.openbis_session,
            self.reacprod_concepts_accordion,
            reacprod_concept_index,
            collection_key="Product Molecule",
            role="product molecule",
        )
        reacprod_concept_widget.dropdown.observe(
            self._update_material_match_controls,
            names="value",
        )
        reacprod_concepts_accordion_children.append(reacprod_concept_widget)
        self.reacprod_concepts_accordion.children = reacprod_concepts_accordion_children


class ExportSimulationsWidget(ipw.VBox):
    def __init__(self, openbis_session, *, source_uuid=None, microscopy_review=None):
        super().__init__()
        self.openbis_session = openbis_session
        self._microscopy_review = None
        self._microscopy_results = []
        self._microscopy_append_review = None
        self._initial_microscopy_attempt = None
        self.microscopy_summary = ipw.HTML()
        self.microscopy_append_status = ipw.HTML()
        self.microscopy_summary.add_class("stm-microscopy-summary")
        if microscopy_review is not None:
            from aiida_openbis.stm_imaging import review

            selections = [
                {key: item[key] for key in ("series_index", "energy_index")}
                for item in microscopy_review["entries"]
            ]
            checked = review(
                source_uuid,
                selections,
                sampling=microscopy_review["sampling"],
                image_area=microscopy_review["image_area"],
            )
            if checked != microscopy_review:
                raise ValueError(
                    "The STM review changed. Prepare it again in the viewer."
                )
            self._microscopy_review = checked
            rows = "".join(
                "<li>"
                + html.escape(
                    f"{item['quantity']['mode']}, bias={item['energy_ev']:.6g} V; "
                    + (
                        f"3D-field isovalue={item['series']['isovalue']:.6g}; "
                        if "isovalue" in item["series"]
                        else f"height={item['series']['height']:.6g} Å; "
                    )
                    + f"{item['quantity']['quantity']} [{item['quantity']['native_unit']}]; "
                    f"{item['interpolation']['method']}"
                )
                + "</li>"
                for item in checked["entries"]
            )
            map_count = len(checked["entries"])
            curve_count = len(checked["curve_groups"])
            extracted_count = sum(
                group["curve_count"] for group in checked["curve_groups"]
            )
            curve_rows = "".join(
                "<li>"
                + html.escape(
                    f"{group['request']['kind']}: {', '.join(group['labels'])}; "
                    f"{group['x_quantity']} [{group['x_unit']}] versus {group['quantity']['quantity']} [{group['quantity']['native_unit']}]; "
                    + str(group["request"])
                )
                + "</li>"
                for group in checked["curve_groups"]
            )
            self.microscopy_summary.value = (
                "<h3>Simulation microscopy data</h3>"
                f"<p><strong>{map_count} SXM map dataset(s), {curve_count} DAT dataset(s) ({extracted_count} curves)</strong>. "
                "The first export attaches one SXM per selected series/bias pair. "
                "For an existing SPM simulation, only new DAT files are added.</p><p>"
                "Original arrays/grid and conversion metadata are retained. "
                "No experimental current calibration is inferred.</p>"
                + "<p>SXM image area: "
                + html.escape(
                    f"{checked['image_area']['width_angstrom']:.6g} × {checked['image_area']['height_angstrom']:.6g} Å; centre {checked['image_area']['center_angstrom']}; periodic lattice axes {checked['simulation']['periodic_axes']} (native CP2K {checked['simulation']['periodic_setting']})."
                )
                + "</p>"
                + (
                    "<p>DAT datasets contain the selected point spectra or distance profiles; colours and exact coordinates are recorded.</p>"
                    if curve_rows
                    else ""
                )
                + '<details class="stm-microscopy-details" style="border:1px solid #ddd;padding:8px">'
                + '<summary style="cursor:pointer">Selected map and curve details</summary>'
                + ("<h4>Maps</h4><ul>" + rows + "</ul>" if rows else "")
                + (
                    "<h4>Point spectra and line profiles</h4><ul>"
                    + curve_rows
                    + "</ul>"
                    if curve_rows
                    else ""
                )
                + "</details>"
            )
        self._provenance_overrides = {
            "Code": {},
            "Computer": {},
            "Executable": {},
        }
        self._pending_reference_resolution = None
        self._executable_selection_widgets = {}
        self._manual_archive_review = None
        self.manual_archive_review_box = ipw.VBox()

        self.select_experiment_title = ipw.HTML(
            value="<span style='font-weight: bold; font-size: 20px;'>Select experiment</span>"
        )

        self.simulation_details_title = ipw.HTML(
            value="<span style='font-weight: bold; font-size: 20px;'>Select simulation</span>"
        )

        self.select_experiment_widget = widgets.SelectExperimentWidget(
            self.openbis_session
        )
        self.select_project_widget = widgets.SelectProjectWidget(self.openbis_session)
        project = self.select_project_widget.project_dropdown
        project.observe(self._selected_project_changed, names="value")
        selector = self.select_experiment_widget
        selector.create_experiment_button.description = "New experiment"
        selector.create_experiment_button.layout.width = "auto"
        selector.create_experiment_button.disabled = project.value == "-1"
        selector.create_experiment_button.on_click(
            lambda _button: selector.show_create_panel()
        )
        selector.cancel_btn.on_click(lambda _button: selector.hide_create_panel())
        selector.save_btn.on_click(self._create_destination_experiment)

        self.simulation_source_selector = ipw.RadioButtons(
            options=[
                ("Simulation in this AiiDAlab instance", True),
                ("External simulation or archive", False),
            ],
            value=True,
            description="Simulation source",
            style={"description_width": "initial"},
            layout=ipw.Layout(width="600px"),
        )
        # Compatibility alias used by the established export paths and tests.
        self.used_aiida_checkbox = self.simulation_source_selector

        self.simulation_details_vbox = SimulationDetailsWidget(
            self.openbis_session, True
        )
        self.simulation_details_vbox.allow_duplicate_existing = (
            microscopy_review is None
        )
        self.simulation_details_vbox.set_target_experiment(
            self.select_experiment_widget.experiment_dropdown.value
        )
        self.select_experiment_widget.experiment_dropdown.observe(
            self._selected_experiment_changed,
            names="value",
        )

        self.save_simulations_button = ipw.Button(
            description="Export to openBIS",
            tooltip="Export the reviewed simulation to openBIS",
            icon="upload",
            button_style="primary",
            layout=ipw.Layout(width="220px", height="50px"),
        )

        self.provenance_resolution_box = ipw.VBox()
        self.executable_resolution_box = ipw.VBox()
        self.executable_confirmation_message = ipw.HTML()
        self.export_message_html = ipw.HTML()
        self.export_status_html = ipw.HTML()
        self.retry_export_button = ipw.Button(
            description="Retry incomplete steps",
            icon="refresh",
            layout=ipw.Layout(display="none", width="240px"),
        )
        self.retry_export_button.on_click(self.export_simulation_to_openbis)
        self._exporting = False
        self.simulation_details_vbox.simulation_pk_input.observe(
            self._clear_previous_export_feedback,
            names="value",
        )
        self.simulation_details_vbox.check_simulation_button.on_click(
            self._clear_previous_export_feedback
        )

        # Increase search button icon size
        increase_search_button = ipw.HTML(
            """<style>
            .fa-search {font-size: 1.5em !important;}
            .fa-download {font-size: 2em !important;}
            .fa-save {font-size: 2em !important;}
            </style>
            """
        )

        # Add functionality to the widgets
        self.simulation_source_selector.observe(
            self.load_simulations_details_widgets, names="value"
        )
        self.save_simulations_button.on_click(self.export_simulation_to_openbis)
        self.simulation_details_vbox.load_widgets(True)

        self.children = [
            self.select_experiment_title,
            self.select_project_widget,
            self.select_experiment_widget,
            self.simulation_details_title,
            self.simulation_source_selector,
            self.simulation_details_vbox,
            increase_search_button,
            self.manual_archive_review_box,
            self.microscopy_summary,
            self.microscopy_append_status,
            self.save_simulations_button,
            self.export_status_html,
            self.provenance_resolution_box,
            self.executable_resolution_box,
            self.executable_confirmation_message,
            self.retry_export_button,
            self.export_message_html,
        ]
        if source_uuid is not None:
            self.set_source_uuid(source_uuid)

    def _export_reviewed_workchain(self, experiment, source, **kwargs):
        reviewed = getattr(self, "_microscopy_review", None)
        if reviewed is None:
            return aiida_utils.export_workchain(
                self.openbis_session, experiment, source, **kwargs
            )
        from aiida_openbis import stm_imaging

        if str(orm.load_node(source).uuid) != reviewed["source_uuid"]:
            raise ValueError(
                "The selected simulation differs from the microscopy review."
            )
        self._microscopy_results = []
        with tempfile.TemporaryDirectory(prefix="stm-microscopy-") as directory:
            previous_status = self.export_status_html.value
            self.export_status_html.value = (
                "<p role='status'>Preparing the selected microscopy files…</p>"
            )
            with utils.upload_diagnostics.phase("microscopy_file_preparation"):
                packages = stm_imaging.prepare_files(reviewed, directory)
            # All files validated before the existing exporter can write anything.
            self.export_status_html.value = previous_status
            exported = aiida_utils.export_workchain(
                self.openbis_session, experiment, source, **kwargs
            )
            matches = [
                obj
                for obj in aiida_utils.normalize_exported_objects(exported)
                if getattr(obj, "_aiidalab_source_uuid", None)
                == reviewed["source_uuid"]
                and getattr(obj, "_aiidalab_result_role", None) == "spm"
            ]
            if len(matches) != 1:
                raise ValueError(
                    "Cannot identify the exported SPM simulation for these maps."
                )
            self.export_status_html.value = (
                f"<p role='status'>Attaching {len(packages)} microscopy dataset(s) "
                "to the SPM simulation…</p>"
            )
            with utils.upload_diagnostics.phase("microscopy_dataset_publication"):
                self._microscopy_results = stm_imaging.publish(
                    self.openbis_session, experiment, str(matches[0].permId), packages
                )
        return exported

    def _microscopy_append_plan(self, experiment):
        from aiida_openbis import stm_imaging

        reviewed = self._microscopy_review
        matches = aiida_utils.find_accessible_simulation_results(
            self.openbis_session, "SPM_SIMULATION", reviewed["source_uuid"]
        )
        if not matches:
            return None
        space = aiida_utils._collection_space_code(self.openbis_session, experiment)
        candidates = [
            (str(obj.permId), aiida_utils._openbis_collection_id(obj))
            for obj in matches
        ]
        candidates = [
            (sample, collection)
            for sample, collection in candidates
            if collection.startswith(f"/{space}/")
        ]
        if not candidates:
            raise ValueError(
                "This SPM simulation already exists in another openBIS space. "
                "Select an experiment in the space containing that simulation."
            )
        if len(candidates) != 1:
            selected = (
                experiment
                if str(experiment).startswith("/")
                else self.openbis_session.get_collection(experiment).identifier
            )
            candidates = [item for item in candidates if item[1] == selected]
            if len(candidates) != 1:
                raise ValueError(
                    "Multiple SPM simulations match this source. Select the experiment "
                    "containing the intended simulation."
                )
        sample, collection = candidates[0]
        additions, pending_previews = stm_imaging.review_dat_additions(
            self.openbis_session, sample, reviewed
        )
        return {
            "sample": sample,
            "collection": collection,
            "additions": additions,
            "pending_previews": pending_previews,
        }

    def _show_microscopy_append_plan(self, plan):
        self._microscopy_append_review = plan
        self.save_simulations_button.description = (
            "Add DAT to openBIS" if plan else "Export to openBIS"
        )
        if plan is None:
            self.microscopy_append_status.value = ""
            return
        url = utils.generate_openbis_object_url(self.openbis_session, plan["sample"])
        collection = html.escape(plan["collection"])
        counts = self.microscopy_publication_plan()["dataset_counts"]
        curves = counts["extracted_curves"]
        message = (
            f"Add {curves} new DAT file(s) in {len(plan['additions'])} dataset(s)."
            if curves
            else "No new DAT files in this selection."
        )
        if plan["pending_previews"]:
            message += " Complete previews for selected DAT datasets already present."
        self.microscopy_append_status.value = (
            "<p><b>SPM simulation already exported.</b> "
            f'<a href="{html.escape(url, quote=True)}" target="_blank" '
            f'rel="noopener noreferrer">Open in openBIS</a> ({collection}). '
            f"{message}</p>"
        )

    def microscopy_publication_plan(self):
        """Describe the reviewed append action for callers such as the chat."""
        plan = self._microscopy_append_review
        if plan is None:
            return None
        return {
            "mode": "append_dat",
            "spm_permid": plan["sample"],
            "collection": plan["collection"],
            "dataset_counts": {
                "maps": 0,
                "curve_datasets": len(plan["additions"]),
                "extracted_curves": sum(
                    len(request.get("points", request.get("lines", [])))
                    for request in plan["additions"]
                ),
                "pending_previews": len(plan["pending_previews"]),
            },
        }

    def _refresh_microscopy_append(self, experiment):
        if self._microscopy_review is None or experiment in (None, "", "-1"):
            return
        try:
            self._show_microscopy_append_plan(self._microscopy_append_plan(experiment))
        except Exception as error:  # noqa: BLE001 - an unreadable inventory blocks export
            self._show_microscopy_append_plan(None)
            self.microscopy_append_status.value = (
                "<p role='status'>Could not check existing microscopy data. "
                f"{html.escape(utils.upload_diagnostics.error_summary(error))}</p>"
            )

    def _append_microscopy_data(self, plan):
        from aiida_openbis import stm_imaging

        self._microscopy_results = []
        requests = [*plan["additions"], *plan["pending_previews"]]
        if not requests:
            self.export_status_html.value = "<p role='status'>SPM simulation already exported. No new DAT files.</p>"
            return
        self.export_status_html.value = "<p role='status'>Attaching DAT datasets to the existing SPM simulation…</p>"
        reviewed = stm_imaging.review(
            self._microscopy_review["source_uuid"], [], sampling=requests
        )
        with tempfile.TemporaryDirectory(prefix="stm-dat-") as directory:
            packages = stm_imaging.prepare_files(reviewed, directory)
            with utils.upload_diagnostics.phase("microscopy_dat_append"):
                self._microscopy_results = stm_imaging.publish(
                    self.openbis_session, plan["collection"], plan["sample"], packages
                )
        added = sum(item["created"] for item in self._microscopy_results)
        self._show_microscopy_append_plan(
            {**plan, "additions": [], "pending_previews": []}
        )
        self.export_status_html.value = (
            f"<p role='status'>SPM simulation already exported. Added {added} DAT dataset(s). "
            "Selected DAT previews are ready.</p>"
        )

    def _selected_project_changed(self, change):
        """Load only the selected project's collections and clear old review state."""
        selector = self.select_experiment_widget
        selector.hide_create_panel()
        selector.create_experiment_button.disabled = change["new"] == "-1"
        selector.raw_experiments_df = None
        selector.experiment_dropdown.options = [("Select experiment...", "-1")]
        selector.experiment_dropdown.value = "-1"
        if change["new"] != "-1":
            selector.load_experiments(change["new"])

    def _create_destination_experiment(self, button):
        selector = self.select_experiment_widget
        project = self.select_project_widget.project_dropdown.value
        if button.disabled or not selector.create_new_experiment_widgets.children:
            return
        if project in (None, "", "-1"):
            _popup("Select a project first.")
            return
        name = selector.new_exp_name_textbox.value.strip()
        if not name:
            _popup("Experiment name cannot be empty.")
            return

        properties = {
            "name": name,
            "description": selector.new_exp_description_textbox.value.strip(),
        }
        if self._microscopy_review is not None or any(
            entry["suggestion"]["object_type"] == SIMULATION_TYPES["SPM Simulation"]
            for entry in self.simulation_details_vbox._preview_entries.values()
        ):
            properties["default_collection_view"] = "IMAGING_GALLERY_VIEW"

        button.disabled = True
        try:
            experiment = utils.create_openbis_collection(
                self.openbis_session,
                type="EXPERIMENT",
                project=project,
                props=properties,
            )
        except Exception as error:
            logger.warning("Experiment creation failed (%s)", type(error).__name__)
            _popup(
                "Could not confirm experiment creation. Check the project before retrying."
            )
            return
        finally:
            button.disabled = False

        selector.hide_create_panel()
        if not experiment.permId:
            _popup("Reselect the project to find the saved experiment.")
            return
        selector.select_created_experiment(str(experiment.permId), name)

    def select_destination_experiment(self, instance, permid):
        """Select an existing experiment through the ordinary project-scoped controls."""
        if self.openbis_session.url.rstrip("/") != instance.rstrip("/"):
            raise ValueError("The selected experiment belongs to another ELN.")
        experiment = self.openbis_session.get_experiment(permid, use_cache=False)
        identifier = str(experiment.identifier)
        project = self.openbis_session.get_project(identifier.rsplit("/", 1)[0])
        self.select_project_widget.project_dropdown.value = str(project.permId)
        dropdown = self.select_experiment_widget.experiment_dropdown
        try:
            dropdown.value = permid
        except TraitError as exc:
            raise ValueError("Select a visible EXPERIMENT in the destination project.") from exc

    def prepare_from_url(self, url):
        """Open a local result for review. Leave publication to the Export button."""
        query = parse_qs(urlsplit(url).query, keep_blank_values=True)
        if "export_uuid" not in query or "simulation_permid" in query:
            return False
        try:
            source, = query["export_uuid"]
            self.set_source_uuid(str(UUID(source)))
            if "experiment_permid" in query:
                permid, = query["experiment_permid"]
                instance, = query.get("openbis_instance", [])
                if not re.fullmatch(r"[0-9]+-[0-9]+", permid):
                    raise ValueError("Invalid experiment permID")
                self.select_destination_experiment(instance, permid)
        except Exception:
            self.export_status_html.value = (
                "<p role='alert'>Could not select the requested result or experiment. "
                "Review the source, project and experiment before exporting.</p>"
            )
        return True

    def set_source_uuid(self, source_uuid):
        """Open the common review for the app entry, with no second source picker."""
        if self._exporting:
            return
        self._source_root_uuid = str(source_uuid)
        self.simulation_details_title.value = "<h3>Review entry results</h3>"
        self.simulation_source_selector.value = True
        self.simulation_source_selector.layout.display = "none"
        details = self.simulation_details_vbox
        details.simulation_pk_input.disabled = True
        details.simulation_pk_input.layout.display = "none"
        details.set_process_uuid(self._source_root_uuid)
        details.check_simulation_button.description = "Refresh entry results"
        details.check_simulation_button.icon = "refresh"
        details.check_simulation_button.layout.width = "auto"
        details.check_simulation_button.layout.min_width = "190px"
        details.check_simulation_button.tooltip = (
            "Refresh the complete result review for this entry"
        )
        details.check_aiida_simulation()
        self._clear_previous_export_feedback()
        self._refresh_microscopy_append(
            self.select_experiment_widget.experiment_dropdown.value
        )

    def _clear_previous_export_feedback(self, _change=None):
        """Discard links and resolution prompts belonging to an earlier PK."""
        self.export_message_html.value = ""
        self._manual_archive_review = None
        if hasattr(self, "manual_archive_review_box"):
            self.manual_archive_review_box.children = []
        if hasattr(self, "export_status_html"):
            self.export_status_html.value = ""
            self.retry_export_button.layout.display = "none"
        if getattr(self, "_microscopy_review", None) is not None:
            self._initial_microscopy_attempt = None
            self._show_microscopy_append_plan(None)
        self._clear_resolution_controls()

    def _selected_experiment_changed(self, change):
        """Refresh result status when the target openBIS space changes."""
        self._clear_previous_export_feedback()
        self.simulation_details_vbox.set_target_experiment(change["new"])
        if getattr(self, "_microscopy_review", None) is not None:
            self._refresh_microscopy_append(change["new"])

    def load_simulations_details_widgets(self, change):
        self._clear_previous_export_feedback()
        used_aiida = self.used_aiida_checkbox.value
        self.simulation_details_vbox.load_widgets(used_aiida)

    @staticmethod
    def _resolution_options(openbis_options, create_label):
        options = [("Select an existing object...", "")]
        options.extend(
            (f"{name} ({permid})", permid)
            for permid, name in sorted(
                openbis_options, key=lambda item: (item[1].lower(), item[0])
            )
        )
        options.append((create_label, _CREATE_NEW))
        return options

    def _show_reference_resolution(self, error):
        kind = error.object_kind
        selector = ipw.Dropdown(
            options=self._resolution_options(
                error.openbis_options, f"Create a new {kind.upper()}..."
            ),
            description=f"{kind}:",
            layout=ipw.Layout(width="95%"),
        )
        name = ipw.Text(
            value=error.aiida_label,
            description="Name:",
            layout=ipw.Layout(width="95%"),
        )
        description = ipw.Textarea(
            value=error.aiida_description,
            description="Description:",
            layout=ipw.Layout(width="95%"),
        )
        status = ipw.HTML()

        fields = [name, description]
        collection = None
        url = None
        location = None
        if kind == "Code":
            url_match = re.search(r"https?://[^\s]+", error.aiida_description)
            suggested_url = url_match.group(0).rstrip(".,);") if url_match else ""
            url = ipw.Text(
                value=suggested_url,
                description="URL:",
                layout=ipw.Layout(width="95%"),
            )
            collection = ipw.Dropdown(
                options=[
                    ("Custom/open software", OPENBIS_COLLECTIONS_PATHS["Custom Code"]),
                    (
                        "Proprietary software",
                        OPENBIS_COLLECTIONS_PATHS["Proprietary Code"],
                    ),
                ],
                description="Collection:",
                layout=ipw.Layout(width="95%"),
            )
            fields.extend([url, collection])
        else:
            text = f"{error.aiida_label} {error.aiida_description}".lower()
            external = any(word in text for word in ("daint", "alps", "cluster", "hpc"))
            collection = ipw.Dropdown(
                options=[
                    (
                        "Local Empa computer",
                        OPENBIS_COLLECTIONS_PATHS["Computer Local"],
                    ),
                    (
                        "External/HPC resource",
                        OPENBIS_COLLECTIONS_PATHS["Computer External"],
                    ),
                ],
                value=(
                    OPENBIS_COLLECTIONS_PATHS["Computer External"]
                    if external
                    else OPENBIS_COLLECTIONS_PATHS["Computer Local"]
                ),
                description="Collection:",
                layout=ipw.Layout(width="95%"),
            )
            organisations = list(
                utils.get_openbis_objects(self.openbis_session, type="ORGANISATION")
                or []
            )
            organisation_options = [("Select a location...", "")]
            organisation_options.extend(
                (
                    (f"{aiida_utils._openbis_property(obj, 'name')} ({obj.permId})"),
                    obj.permId,
                )
                for obj in sorted(
                    organisations,
                    key=lambda obj: str(
                        aiida_utils._openbis_property(obj, "name") or ""
                    ).lower(),
                )
            )
            location = ipw.Dropdown(
                options=organisation_options,
                description="Location:",
                layout=ipw.Layout(width="95%"),
            )
            fields.extend([location, collection])

        new_fields = ipw.VBox(
            fields,
            layout=ipw.Layout(display="none"),
        )

        def toggle_new_fields(change):
            new_fields.layout.display = "" if change["new"] == _CREATE_NEW else "none"

        selector.observe(toggle_new_fields, names="value")
        self._pending_reference_resolution = {
            "kind": kind,
            "aiida_uuid": error.aiida_uuid,
            "selector": selector,
            "name": name,
            "description": description,
            "url": url,
            "collection": collection,
            "location": location,
            "new_fields": new_fields,
            "status": status,
        }
        available = "".join(
            f"<li>{html.escape(str(name))} ({html.escape(str(permid))})</li>"
            for permid, name in sorted(
                error.openbis_options, key=lambda item: (item[1].lower(), item[0])
            )
        )
        self.provenance_resolution_box.children = [
            ipw.HTML(
                "<p><b>Resolve AiiDA provenance before export</b></p>"
                "<p><b>AiiDAlab identifiers</b></p><ul>"
                f"<li>Name: {html.escape(error.aiida_label)}</li>"
                f"<li>Description: {html.escape(error.aiida_description or 'none')}</li>"
                "</ul>"
                f"<p><b>Available openBIS {html.escape(kind.upper())} objects</b></p>"
                f"<ul>{available or '<li>none</li>'}</ul>"
                "<p>Select the intended existing object, or create it below. "
                "Then click Export to openBIS again.</p>"
            ),
            selector,
            new_fields,
            status,
        ]
        self.executable_resolution_box.children = []
        self.executable_confirmation_message.value = ""

    def _apply_pending_reference_resolution(self):
        pending = self._pending_reference_resolution
        if pending is None:
            return True

        selected = pending["selector"].value
        if not selected:
            pending["status"].value = (
                "<p style='color:#b00020'>Select an existing object or "
                "choose Create new.</p>"
            )
            return False

        kind = pending["kind"]
        if selected == _CREATE_NEW:
            name = pending["name"].value.strip()
            if not name:
                pending[
                    "status"
                ].value = "<p style='color:#b00020'>Name is required.</p>"
                return False
            exact_name_matches = list(
                self.openbis_session.get_objects(
                    type=OPENBIS_OBJECT_TYPES[kind],
                    where={"NAME": name},
                )
                or []
            )
            duplicate = next(
                (
                    obj
                    for obj in exact_name_matches
                    if aiida_utils._normalize_object_name(
                        aiida_utils._openbis_property(obj, "name")
                    )
                    == aiida_utils._normalize_object_name(name)
                ),
                None,
            )
            if duplicate is not None:
                pending["status"].value = (
                    "<p style='color:#b00020'>An openBIS "
                    f"{kind.upper()} named {html.escape(name)} already exists "
                    f"({duplicate.permId}). Select it from the existing-object "
                    "list instead.</p>"
                )
                return False

            properties = {
                "name": name,
                "description": pending["description"].value.strip(),
            }
            if kind == "Code":
                url = pending["url"].value.strip()
                if url:
                    properties["url"] = url
                collection = pending["collection"].value
            else:
                location = pending["location"].value
                if not location:
                    pending[
                        "status"
                    ].value = (
                        "<p style='color:#b00020'>A computer location is required.</p>"
                    )
                    return False
                properties["location"] = location
                collection = pending["collection"].value

            try:
                selected_object = utils.create_openbis_object(
                    self.openbis_session,
                    type=OPENBIS_OBJECT_TYPES[kind],
                    props=properties,
                    collection=collection,
                )
            except Exception as error:  # noqa: BLE001 - surface pyBIS errors in UI
                pending["status"].value = (
                    "<p style='color:#b00020'>Could not create the openBIS "
                    f"{kind.upper()}: {html.escape(str(error))}</p>"
                )
                return False
            selected = selected_object.permId

        self._provenance_overrides[kind][pending["aiida_uuid"]] = selected
        self._pending_reference_resolution = None
        self.provenance_resolution_box.children = []
        return True

    def _show_missing_executables(self, error):
        rows = []
        selectors = {}
        for requirement in error.requirements:
            details = (
                "<ul>"
                f"<li><b>AiiDAlab code:</b> {html.escape(requirement['full_label'])}</li>"
                f"<li><b>openBIS code:</b> {html.escape(str(requirement['code_name']))}</li>"
                f"<li><b>openBIS computer:</b> {html.escape(str(requirement['computer_name']))}</li>"
                f"<li><b>Executable path:</b> {html.escape(str(requirement['executable_path']))}</li>"
                f"<li><b>Plugin:</b> {html.escape(str(requirement['plugin']))}</li>"
                "</ul>"
            )
            selector = ipw.Dropdown(
                options=[
                    ("Select an existing executable or create one...", ""),
                    *[
                        (f"{name} ({permid})", permid)
                        for permid, name in sorted(
                            requirement["executable_options"],
                            key=lambda item: (item[1].lower(), item[0]),
                        )
                    ],
                    ("Create a new EXECUTABLE", _CREATE_NEW),
                ],
                value="",
                description="Executable:",
                layout=ipw.Layout(width="95%"),
            )
            selectors[requirement["aiida_code_uuid"]] = selector
            rows.extend([ipw.HTML(details), selector])

        self._executable_selection_widgets = selectors
        self.executable_resolution_box.children = rows
        self.executable_confirmation_message.value = (
            "<p><b>Resolve missing executable records.</b></p>"
            "<p>Explicitly select an existing executable or choose Create new "
            "for every row, then click Export to openBIS again.</p>"
        )

    def _apply_executable_selections(self):
        create_missing = False
        for aiida_code_uuid, selector in self._executable_selection_widgets.items():
            if not selector.value:
                _popup("Resolve every missing executable before exporting.")
                return False, False
            if selector.value == _CREATE_NEW:
                create_missing = True
            else:
                self._provenance_overrides["Executable"][aiida_code_uuid] = (
                    selector.value
                )
        return True, create_missing

    def _clear_resolution_controls(self):
        self._pending_reference_resolution = None
        self._executable_selection_widgets = {}
        self.provenance_resolution_box.children = []
        self.executable_resolution_box.children = []
        self.executable_confirmation_message.value = ""

    @staticmethod
    def _uploaded_aiida_archive(files_widget):
        archives = [
            uploaded_file
            for uploaded_file in utils.uploaded_files(files_widget)
            if Path(uploaded_file["name"]).suffix.lower() == ".aiida"
        ]
        if len(archives) > 1:
            raise ValueError(
                "Upload at most one .aiida archive in the input/output data bundle."
            )
        return archives[0] if archives else None

    def _review_manual_archive(self, source, signature, simulation_type, properties):
        review = self._manual_archive_review
        if review is None or review["signature"] != signature:
            roots = aiida_archives.root_processes(source)
            if not roots:
                raise ValueError(
                    "No main process was found in the .aiida archive. "
                    "A structure-only archive cannot identify a simulation."
                )
            if (
                len(roots) > 1
                and simulation_type
                != SIMULATION_EXPORT_TYPES["Unclassified Simulation"]
            ):
                raise ValueError(
                    "This archive has multiple main processes. Select Unclassified "
                    "Simulation to review and export one object per process."
                )
            cards = [
                ipw.HTML(
                    f"<h4>Review {len(roots)} simulation record(s)</h4>"
                    "<p>One simulation and one single-root AiiDA archive will be created "
                    "for each main process below (existing records will be reused, keeping their saved properties). "
                    "The original .aiida file will not be uploaded. Other attachments, "
                    "preview, executables and selected parents are shared by these records. "
                    "Review and edit each record before confirming. Nothing has been exported yet.</p>"
                )
            ]
            editors = []
            for root in roots:
                editor = SimulationPropertiesWidget(self.openbis_session)
                editor.load_widgets(simulation_type)
                editor.set_values(
                    dict(
                        properties,
                        name=manual_simulations.simulation_name(
                            properties.get("name") or simulation_type,
                            root,
                        ),
                    )
                )
                editors.append(editor)
                cards.append(
                    ipw.VBox(
                        [
                            ipw.HTML(
                                f"<h4>{html.escape(root.get('label') or root['process_label'])}</h4>"
                                f"<p>WFMS_UUID: <code>{html.escape(root['uuid'])}</code></p>"
                            ),
                            editor,
                        ],
                        layout=ipw.Layout(
                            border="1px solid #ccc", padding="12px", margin="6px 0"
                        ),
                    )
                )
            confirmed = ipw.Checkbox(
                description="I have reviewed these records; export them on Save",
                indent=False,
                layout=ipw.Layout(width="auto"),
            )
            cards.append(confirmed)
            self.manual_archive_review_box.children = cards
            review = {
                "signature": signature,
                "roots": roots,
                "editors": editors,
                "confirmed": confirmed,
            }
            self._manual_archive_review = review
            self.export_status_html.value = ""
            self.export_message_html.value = ""
            self.retry_export_button.layout.display = "none"
            return None
        if not review["confirmed"].value:
            _popup(
                "Review the individual records and tick the confirmation checkbox before saving."
            )
            return None
        # Validate every editor before writing the first object.
        reviewed = []
        for editor in review["editors"]:
            props = editor.values()
            if properties.get("executables"):
                props["executables"] = list(properties["executables"])
            reviewed.append(props)
        return review["roots"], reviewed

    def _export_manual_archive(
        self,
        archive_file,
        collection,
        simulation_type,
        properties,
        parents,
        previews,
        raw_files,
    ):
        manual_simulations.attachment_names(previews)
        manual_simulations.attachment_names(raw_files)
        digest = hashlib.sha256(
            json.dumps(
                [collection, simulation_type, properties, parents],
                sort_keys=True,
            ).encode()
        )
        for item in (archive_file, *previews, *raw_files):
            # Fixed-size digests avoid concatenation ambiguities and additional
            # copies of large uploads; any changed input requires fresh review.
            digest.update(hashlib.sha256(item["name"].encode()).digest())
            digest.update(hashlib.sha256(item["content"]).digest())
        with tempfile.TemporaryDirectory(
            prefix="aiidalab-openbis-manual-"
        ) as directory:
            source = Path(directory) / "source.aiida"
            source.write_bytes(archive_file["content"])
            plan = self._review_manual_archive(
                source, digest.hexdigest(), simulation_type, properties
            )
            if plan is None:
                return
            roots, reviewed = plan
            error = None
            try:
                for root, props in zip(roots, reviewed):
                    manual_simulations.export_root(
                        self.openbis_session,
                        collection,
                        simulation_type,
                        props,
                        parents,
                        source,
                        root,
                        previews,
                        raw_files,
                    )
            except Exception as failure:  # noqa: BLE001 - report partial batch and allow verified retry
                error = failure
            report, results = manual_simulations.inspect_export(
                self.openbis_session,
                collection,
                simulation_type,
                roots,
                previews,
                raw_files,
                parents,
            )
            if error is not None and report.complete:
                report.checks.append(
                    export_recovery.ExportCheck(
                        "last-operation",
                        "Last export operation",
                        "unknown",
                        "The failed operation needs verification before completion.",
                    )
                )
            self.export_status_html.value = export_recovery.report_html(
                report,
                attempted=True,
                error=error,
            )
            self.retry_export_button.layout.display = "none" if report.complete else ""
            self.retry_export_button.description = "Retry incomplete steps"
            links = []
            for obj in results:
                name = aiida_utils._openbis_property(obj, "name") or obj.permId
                url = aiida_utils._openbis_eln_url(obj)
                label = html.escape(str(name))
                links.append(
                    f'<li><a href="{html.escape(url, quote=True)}" target="_blank">{label}</a></li>'
                    if url
                    else f"<li>{label}</li>"
                )
            self.export_message_html.value = (
                "<p>Simulation results in openBIS:</p><ul>" + "".join(links) + "</ul>"
                if links
                else ""
            )

    def export_simulation_to_openbis(self, b):
        """Keep controls locked until export and verification have both finished."""
        if getattr(self, "_exporting", False):
            return
        self._exporting = True
        controls = [
            getattr(self, name, None)
            for name in ("save_simulations_button", "retry_export_button")
        ]
        for control in controls:
            if control is not None:
                control.disabled = True
        trace = None
        try:
            with utils.upload_diagnostics.attempt() as trace:
                ExportSimulationsWidget._export_simulation_to_openbis(self, b)
        except KeyboardInterrupt:
            self.export_status_html.value = (
                "<p role='status'><b>Export interrupted.</b> Retry to check "
                "and reuse any records already created.</p>"
            )
            if getattr(self, "_initial_microscopy_attempt", None):
                self.retry_export_button.layout.display = ""
        finally:
            self._exporting = False
            for control in controls:
                if control is not None:
                    control.disabled = False
            if trace is not None and any(
                event["event"] == "phase_started" for event in trace.events
            ):
                status = getattr(self, "export_status_html", None)
                if status is not None:
                    status.value += trace.render()

    def _show_export_report(self, experiment_id, workchain_uuid, error=None):
        report = export_status.inspect_workchain_export(
            self.openbis_session, experiment_id, workchain_uuid
        )
        if (
            report.complete
            and error is not None
            and not isinstance(error, export_recovery.LocalExportMetadataError)
        ):
            report.checks.append(
                export_recovery.ExportCheck(
                    "last-operation",
                    "Last export operation",
                    "unknown",
                    "The files are present, but the failed operation still needs verification.",
                )
            )
        self.export_status_html.value = export_recovery.report_html(
            report, attempted=True, error=error
        )
        pending = not report.complete or isinstance(
            error, export_recovery.LocalExportMetadataError
        )
        self.retry_export_button.layout.display = "" if pending else "none"
        self.retry_export_button.description = (
            "Verify export and retry"
            if report.unknown
            else "Retry local metadata update"
            if isinstance(error, export_recovery.LocalExportMetadataError)
            else "Retry incomplete steps"
        )
        return report

    def _export_simulation_to_openbis(self, b):
        selected_experiment_id = self.select_experiment_widget.experiment_dropdown.value
        if selected_experiment_id in (None, "", "-1"):
            _popup("Select an experiment before exporting.")
            return
        else:
            selected_molecules_widgets = (
                self.simulation_details_vbox.molecules_accordion.children
            )
            selected_reac_prods_widgets = (
                self.simulation_details_vbox.reacprod_concepts_accordion.children
            )

            # Get material
            if self.simulation_details_vbox.material_type_dropdown.value == "-1":
                selected_slab = []
            else:
                selected_material_id = (
                    self.simulation_details_vbox.material_details_vbox.children[0]
                    .children[0]
                    .value
                )
                if selected_material_id == "-1":
                    selected_slab = []
                else:
                    selected_slab = [selected_material_id]

            # Get molecules
            selected_molecules_ids = []
            for mol_widget in selected_molecules_widgets:
                mol_id = mol_widget.dropdown.value
                if mol_id == "-1":
                    continue
                else:
                    selected_molecules_ids.append(mol_id)

            # Get product molecules
            selected_reac_prods_ids = []
            for reac_prod_widget in selected_reac_prods_widgets:
                reac_prod_id = reac_prod_widget.dropdown.value
                if reac_prod_id == "-1":
                    continue
                else:
                    selected_reac_prods_ids.append(reac_prod_id)

            if self.used_aiida_checkbox.value:
                selected_simulation_id = (
                    self.simulation_details_vbox.simulations_dropdown.value
                )
                if selected_simulation_id == "-1":
                    _popup("Select a simulation.")
                else:
                    microscopy = getattr(self, "_microscopy_review", None)
                    if microscopy is not None:
                        attempt = (selected_experiment_id, microscopy["source_uuid"])
                        resume = (
                            b is self.retry_export_button
                            and attempt == self._initial_microscopy_attempt
                        )
                        if not resume:
                            try:
                                plan = self._microscopy_append_plan(
                                    selected_experiment_id
                                )
                                if plan != self._microscopy_append_review:
                                    self._show_microscopy_append_plan(plan)
                                    self.export_status_html.value = (
                                        "<p role='status'>The openBIS inventory changed. "
                                        "Review the updated action before continuing.</p>"
                                    )
                                    return
                                if plan is not None:
                                    self._append_microscopy_data(plan)
                                    return
                            except Exception as error:  # noqa: BLE001 - no fallback writes
                                self.export_status_html.value = (
                                    "<p role='status'>Could not add DAT files: "
                                    f"{html.escape(utils.upload_diagnostics.error_summary(error))}</p>"
                                )
                                return
                        self._initial_microscopy_attempt = attempt
                    atom_model_parents = (
                        selected_slab + selected_molecules_ids + selected_reac_prods_ids
                    )
                    if not self._apply_pending_reference_resolution():
                        return
                    selections_valid, create_missing = (
                        self._apply_executable_selections()
                    )
                    if not selections_valid:
                        return
                    try:
                        confirmation = getattr(
                            self.simulation_details_vbox,
                            "existing_export_confirmed",
                            lambda: True,
                        )
                        if not confirmation():
                            _popup(
                                "Confirm the existing openBIS simulation results "
                                "before exporting."
                            )
                            return
                        duplicate_existing = (
                            getattr(
                                self.simulation_details_vbox,
                                "duplicate_existing_requested",
                                lambda: False,
                            )()
                            if microscopy is None
                            else False
                        )
                        preview_overrides = (
                            self.simulation_details_vbox.preview_overrides()
                        )
                        property_overrides = (
                            self.simulation_details_vbox.property_overrides()
                        )
                        action = (
                            "creating another simulation while reusing its "
                            "AIIDA_NODE archive"
                            if duplicate_existing
                            else "existing data will be reused"
                        )
                        self.export_status_html.value = (
                            f"<p role='status'>Export in progress — {action}.</p>"
                        )
                        exported = ExportSimulationsWidget._export_reviewed_workchain(
                            self,
                            selected_experiment_id,
                            selected_simulation_id,
                            create_missing_executables=create_missing,
                            provenance_overrides=self._provenance_overrides,
                            preview_overrides=preview_overrides,
                            property_overrides=property_overrides,
                            allow_duplicate_simulations=duplicate_existing,
                            reviewed_result_keys=tuple(
                                self.simulation_details_vbox._preview_entries
                            ),
                        )
                    except aiida_utils.MissingExecutablesError as error:
                        self.export_status_html.value = (
                            "<p role='status'><b>Export paused.</b> Resolve the "
                            "missing openBIS executable records below.</p>"
                        )
                        self._show_missing_executables(error)
                        return
                    except aiida_utils.OpenbisNameMatchError as error:
                        self.export_status_html.value = (
                            "<p role='status'><b>Export paused.</b> Resolve the "
                            f"openBIS {html.escape(error.object_kind)} for "
                            f"<b>{html.escape(error.aiida_label)}</b> below.</p>"
                        )
                        self._show_reference_resolution(error)
                        return
                    except aiida_utils.ExecutableResolutionError as error:
                        self.export_status_html.value = (
                            "<p role='status'><b>Export stopped.</b> "
                            f"{html.escape(str(error))}</p>"
                        )
                        _popup(f"Cannot map AiiDA provenance to openBIS: {error}")
                        return
                    except export_recovery.ExportVerificationError as error:
                        _popup(
                            "Export stopped because openBIS contains ambiguous "
                            "provenance records. " + str(error)
                        )
                        ExportSimulationsWidget._show_export_report(
                            self, selected_experiment_id, selected_simulation_id, error
                        )
                        return
                    except Exception as error:  # noqa: BLE001 - show export errors in UI
                        ExportSimulationsWidget._show_export_report(
                            self, selected_experiment_id, selected_simulation_id, error
                        )
                        return

                    self._clear_resolution_controls()
                    exported_objects = aiida_utils.normalize_exported_objects(exported)
                    try:
                        for exported_object in (exported_objects if atom_model_parents else ()):
                            first_atom_model = utils.find_first_atomistic_model(
                                self.openbis_session,
                                exported_object,
                                OPENBIS_OBJECT_TYPES["Atomistic Model"],
                            )
                            if first_atom_model is None:
                                continue
                            current_parents = list(first_atom_model.parents or [])
                            current_ids = {
                                str(getattr(parent, "permId", parent))
                                for parent in current_parents
                            }
                            missing_parents = [
                                parent
                                for parent in atom_model_parents
                                if str(getattr(parent, "permId", parent))
                                not in current_ids
                            ]
                            if missing_parents:
                                first_atom_model.parents = (
                                    current_parents + missing_parents
                                )
                                utils.update_openbis_object(first_atom_model)
                    except Exception as error:  # noqa: BLE001 - persist a failed relationship update
                        ExportSimulationsWidget._show_export_report(
                            self, selected_experiment_id, selected_simulation_id, error
                        )
                        return

                    report = ExportSimulationsWidget._show_export_report(
                        self, selected_experiment_id, selected_simulation_id
                    )
                    if not report.complete:
                        return

                    if microscopy is not None:
                        self._initial_microscopy_attempt = None
                    imaging_results = getattr(self, "_microscopy_results", ())
                    if imaging_results:
                        self.export_status_html.value += (
                            "<p>Microscopy datasets (preview ready): "
                            + ", ".join(
                                html.escape(item["perm_id"]) for item in imaging_results
                            )
                            + "</p>"
                        )
                    links = []
                    for exported_object in exported_objects:
                        name = aiida_utils._openbis_property(exported_object, "name")
                        label = html.escape(str(name or exported_object.permId))
                        url = aiida_utils._openbis_eln_url(exported_object)
                        if url:
                            links.append(
                                f'<li><a href="{html.escape(url, quote=True)}" '
                                f'target="_blank">{label}</a></li>'
                            )
                        else:
                            links.append(f"<li>{label} ({exported_object.permId})</li>")
                    self.export_message_html.value = (
                        "<p>Simulation results in openBIS:</p><ul>"
                        + "".join(links)
                        + "</ul>"
                        if links
                        else ""
                    )
                    created_count = sum(
                        bool(getattr(obj, "_aiidalab_created", True))
                        for obj in exported_objects
                    )
                    existing_count = len(exported_objects) - created_count
                    if created_count and existing_count:
                        _popup(
                            f"Exported {created_count} new result(s); reused "
                            f"{existing_count} result(s) already present in this openBIS space."
                        )
                    elif created_count:
                        _popup(
                            f"Exported {created_count} simulation result(s) successfully."
                        )
                    elif existing_count:
                        _popup(
                            "All simulation results were already present in this "
                            "openBIS space. The existing links are shown below."
                        )
                    else:
                        _popup(
                            "No supported finished simulation result was found to export."
                        )

            else:
                simulation_type = (
                    self.simulation_details_vbox.simulation_type_dropdown.value
                )
                if simulation_type == "-1":
                    _popup("Select a simulation type.")
                    return

                atom_model_widget = self.simulation_details_vbox.atom_model_widget
                selected_atom_model_id = atom_model_widget.atom_model_dropdown.value
                simulation_parents = (
                    [] if selected_atom_model_id == "-1" else [selected_atom_model_id]
                )
                if (
                    simulation_type
                    != SIMULATION_EXPORT_TYPES["Unclassified Simulation"]
                    and not simulation_parents
                ):
                    _popup("Select the input atomistic model.")
                    return
                if not self.simulation_details_vbox.upload_image_preview_uploader.value:
                    _popup("Upload the required simulation preview image.")
                    return
                if not self.simulation_details_vbox.upload_datasets_uploader.value:
                    _popup("Upload the required input/output data bundle.")
                    return

                try:
                    simulation_props = self.simulation_details_vbox.simulation_properties_widget.values()
                    selected_executables = list(
                        self.simulation_details_vbox.executables_multi_selector.value
                    )
                    if selected_executables:
                        simulation_props["executables"] = selected_executables

                    data_uploader = (
                        self.simulation_details_vbox.upload_datasets_uploader
                    )
                    archive_file = self._uploaded_aiida_archive(data_uploader)
                    if archive_file is not None:
                        self._export_manual_archive(
                            archive_file,
                            selected_experiment_id,
                            simulation_type,
                            simulation_props,
                            simulation_parents,
                            utils.uploaded_files(
                                self.simulation_details_vbox.upload_image_preview_uploader
                            ),
                            tuple(
                                item
                                for item in utils.uploaded_files(data_uploader)
                                if Path(item["name"]).suffix.lower() != ".aiida"
                            ),
                        )
                        return

                    simulation_obj = utils.create_openbis_object(
                        self.openbis_session,
                        type=simulation_type,
                        collection=selected_experiment_id,
                        parents=simulation_parents,
                        props=simulation_props,
                    )
                    utils.upload_datasets(
                        self.openbis_session,
                        simulation_obj,
                        self.simulation_details_vbox.upload_image_preview_uploader,
                        props={},
                        dataset_type="ELN_PREVIEW",
                    )
                    utils.upload_datasets(
                        self.openbis_session,
                        simulation_obj,
                        data_uploader,
                        props={},
                        dataset_type="RAW_DATA",
                        filename_filter=lambda filename: (
                            Path(filename).suffix.lower() != ".aiida"
                        ),
                    )
                except Exception as error:  # noqa: BLE001 - show openBIS errors in UI
                    _popup(f"Could not export the simulation: {error}")
                    return

                url = aiida_utils._openbis_eln_url(simulation_obj)
                name = aiida_utils._openbis_property(simulation_obj, "name")
                label = html.escape(str(name or simulation_obj.permId))
                self.export_message_html.value = (
                    f'<p>Simulation in openBIS: <a href="{html.escape(url, quote=True)}" '
                    f'target="_blank">{label}</a></p>'
                    if url
                    else f"<p>Simulation in openBIS: {label} ({simulation_obj.permId})</p>"
                )
                _popup("Simulation exported successfully.")


class SimulationDetailsWidget(ipw.VBox):
    def __init__(self, openbis_session, used_aiida):
        super().__init__()
        self._closed = False
        self.openbis_session = openbis_session
        self.used_aiida = used_aiida
        self.target_experiment_id = "-1"
        self._checked_workchain = None

        self.related_objects_title = ipw.HTML(
            value=(
                "<span style='font-weight: bold; font-size: 20px;'>"
                "Select related openBIS objects (optional)</span>"
            )
        )
        self.related_objects_help = ipw.HTML(
            value=(
                "<p>Link molecules, materials, crystals or slabs that provide "
                "context for this simulation. Leave this section empty when no "
                "related object applies.</p>"
            )
        )

        self.select_molecules_title = ipw.HTML(
            value="<span style='font-weight: bold; font-size: 18px;'>Molecules</span>"
        )

        self.select_reacprod_concepts_title = ipw.HTML(
            value="<span style='font-weight: bold; font-size: 18px;'>Select product molecules</span>"
        )

        self.select_slab_title = ipw.HTML(
            value="<span style='font-weight: bold; font-size: 18px;'>Select slab</span>"
        )

        self.select_simulation_title = ipw.HTML(
            value="<span style='font-weight: bold; font-size: 18px;'>Select simulation</span>"
        )

        self.molecules_accordion = ipw.Accordion()
        self.add_molecule_button = ipw.Button(
            description="Add molecule",
            disabled=False,
            button_style="success",
            tooltip="Add molecule",
            layout=ipw.Layout(width="150px", height="25px"),
        )

        self.reacprod_concepts_accordion = ipw.Accordion()
        self.product_molecules_available = (
            "Molecule" in widgets.OPENBIS_OBJECT_TYPES
            and "Product Molecule" in widgets.OPENBIS_COLLECTIONS_PATHS
        )
        self.add_reacprod_concept_button = ipw.Button(
            description=(
                "Add product molecule"
                if self.product_molecules_available
                else "Product molecules unavailable"
            ),
            disabled=not self.product_molecules_available,
            button_style="success",
            tooltip=(
                "Add product molecule"
                if self.product_molecules_available
                else "The configured openBIS product molecule collection is unavailable"
            ),
            layout=ipw.Layout(width="230px", height="25px"),
        )

        self.select_material_title = ipw.HTML(
            value=(
                "<span style='font-weight: bold; font-size: 18px;'>"
                "Material / crystal / slab</span>"
            )
        )

        material_type_options = [
            (key, value) for key, value in MATERIALS_CONCEPTS_TYPES.items()
        ]
        material_type_options.insert(0, ("Select material type...", "-1"))

        self.material_type_dropdown = ipw.Dropdown(
            options=material_type_options, value=material_type_options[0][1]
        )

        self.material_details_vbox = ipw.VBox()

        # The dropdown remains an internal selected-value carrier so the
        # export path stays unchanged; users identify the workflow directly.
        self.simulations_dropdown = ipw.Dropdown(
            options=[("No checked simulation", "-1")],
            value="-1",
        )
        self.simulation_pk_input = ipw.IntText(
            value=0,
            description="Workflow PK",
            style={"description_width": "100px"},
        )
        self.check_simulation_button = ipw.Button(
            description="Check",
            icon="check",
            tooltip="Validate this AiiDA workflow PK",
        )
        self.simulation_check_status = ipw.HTML()

        self.simulations_dropdown_hbox = ipw.HBox(
            children=[
                self.simulation_pk_input,
                self.check_simulation_button,
            ]
        )

        self.preview_suggestions_title = ipw.HTML(
            value=(
                "<span style='font-weight: bold; font-size: 20px;'>"
                "Review simulation results</span>"
            )
        )
        self.preview_suggestions_status = ipw.HTML()
        self.preview_suggestions_box = ipw.VBox()
        self._preview_entries = {}
        self.existing_exports_warning = ipw.HTML()
        self.existing_exports_confirmation = ipw.Checkbox(
            description=("Create another simulation and reuse the existing AIIDA_NODE"),
            value=False,
            indent=False,
            layout=ipw.Layout(display="none", width="600px"),
            style={"description_width": "initial"},
        )

        self.select_simulation_type_title = ipw.HTML(
            value="<span style='font-weight: bold; font-size: 18px;'>Select simulation type</span>"
        )

        self.simulation_type_label = ipw.Label(value="Simulation type")
        simulation_types = [(key, value) for key, value in SIMULATION_TYPES.items()]
        simulation_types.insert(0, ("Select simulation type...", "-1"))

        self.simulation_type_dropdown = ipw.Dropdown(
            options=simulation_types, value="-1"
        )

        self.simulation_type_hbox = ipw.HBox(
            children=[
                self.simulation_type_label,
                self.simulation_type_dropdown,
            ]
        )

        self.simulation_properties_widget = SimulationPropertiesWidget(
            self.openbis_session
        )

        self.select_atom_model_title = ipw.HTML(
            value="<span style='font-weight: bold; font-size: 18px;'>Select atomistic model</span>"
        )
        self.atom_model_widget = None

        self.select_executables_title = ipw.HTML(
            value="<span style='font-weight: bold; font-size: 18px;'>Select executables</span>"
        )

        self.executables_label = ipw.Label(value="Executables")
        self.executables_multi_selector = ipw.SelectMultiple(
            options=(), layout=ipw.Layout(width="850px", height="120px")
        )
        self._manual_reference_widgets_loaded = False
        self.executables_hbox = ipw.HBox(
            children=[self.executables_label, self.executables_multi_selector]
        )

        self.upload_image_preview_title = ipw.HTML(
            value="<span style='font-weight: bold; font-size: 18px;'>Upload image preview</span>"
        )

        self.upload_image_preview_uploader = ipw.FileUpload(
            multiple=False, accept=".jpg, .jpeg, .png,"
        )

        self.upload_datasets_title = ipw.HTML(
            value="<span style='font-weight: bold; font-size: 18px;'>Upload datasets</span>"
        )

        self.upload_datasets_uploader = ipw.FileUpload(multiple=True)

        self.check_simulation_button.on_click(self.check_aiida_simulation)
        self.simulations_dropdown.observe(
            self.load_aiida_preview_suggestions, names="value"
        )
        self.simulation_type_dropdown.observe(
            self.load_simulation_type_properties, names="value"
        )
        self.material_type_dropdown.observe(
            self.load_material_type_widgets, names="value"
        )
        self.add_molecule_button.on_click(self.add_molecule)
        self.add_reacprod_concept_button.on_click(self.add_reacprod_concept)

        # All widget-valued attributes above are created here, including forms
        # hidden in one of the two modes. Neither constructor argument is owned.
        self._owned_widgets = tuple(
            value for value in vars(self).values() if isinstance(value, ipw.Widget)
        )

    def _clear_preview_suggestions(self):
        for entry in self._preview_entries.values():
            uploader = entry.get("uploader")
            callback = entry.get("upload_callback")
            if uploader is not None and callback is not None:
                uploader.unobserve(callback, names="value")
        cards = self.preview_suggestions_box.children
        self.preview_suggestions_box.children = []
        self._preview_entries = {}
        close_owned_widgets(*cards)

    def close(self):
        if getattr(self, "_closed", False):
            return
        self._closed = True
        if hasattr(self, "_preview_entries"):
            self._clear_preview_suggestions()
        close_owned_widgets(
            *getattr(self, "_owned_widgets", ()),
            # The modern startup PR creates this form lazily.
            getattr(self, "atom_model_widget", None),
            self.layout,
        )
        self._owned_widgets = ()
        self.children = ()
        super().close()

    @staticmethod
    def _bulk_object_name_map(objects):
        frame = getattr(objects, "df", None)
        if frame is None:
            return None

        names = {}
        for record in frame.to_dict(orient="records"):
            permid = str(record["permId"])
            name = record.get("NAME")
            if name is None or pd.isna(name) or not str(name).strip():
                name = permid
            names[permid] = str(name)
        return names

    def _load_manual_reference_widgets(self):
        """Load external-export inventories only when that mode is selected."""
        if self._manual_reference_widgets_loaded:
            return

        atom_model_widget = widgets.AtomModelWidget(self.openbis_session)
        executable_objects = utils.get_openbis_objects(
            self.openbis_session,
            type=OPENBIS_OBJECT_TYPES["Executable"],
            props=["name", "code", "computer"],
        )
        executable_frame = getattr(executable_objects, "df", None)
        if executable_frame is None:
            executable_options = [
                (details, permid)
                for permid, details in aiida_utils._openbis_executable_options(
                    self.openbis_session, list(executable_objects or [])
                )
            ]
        else:
            code_objects = utils.get_openbis_objects(
                self.openbis_session,
                type=OPENBIS_OBJECT_TYPES["Code"],
                props=["name"],
            )
            computer_objects = utils.get_openbis_objects(
                self.openbis_session,
                type=OPENBIS_OBJECT_TYPES["Computer"],
                props=["name"],
            )
            code_names = self._bulk_object_name_map(code_objects) or {}
            computer_names = self._bulk_object_name_map(computer_objects) or {}
            executable_options = []
            for record in executable_frame.to_dict(orient="records"):
                permid = str(record["permId"])
                name = record.get("NAME")
                if name is None or pd.isna(name) or not str(name).strip():
                    name = permid

                code_reference = record.get("CODE")
                code_reference = (
                    ""
                    if code_reference is None or pd.isna(code_reference)
                    else str(code_reference)
                )
                computer_reference = record.get("COMPUTER")
                computer_reference = (
                    ""
                    if computer_reference is None or pd.isna(computer_reference)
                    else str(computer_reference)
                )
                code_name = code_names.get(code_reference, code_reference or "unlinked")
                computer_name = computer_names.get(
                    computer_reference, computer_reference or "unlinked"
                )
                executable_options.append(
                    (
                        f"{name}; code {code_name}; computer {computer_name}",
                        permid,
                    )
                )

        self.atom_model_widget = atom_model_widget
        self.executables_multi_selector.options = executable_options
        self._manual_reference_widgets_loaded = True

    @staticmethod
    def _exportable_ancestor(node):
        """Return the nearest directly or indirectly exportable WorkChain."""
        candidate = node
        if not getattr(candidate, "process_label", None):
            candidate = getattr(candidate, "creator", None)
        visited = set()
        while candidate is not None:
            uuid = str(getattr(candidate, "uuid", ""))
            if uuid in visited:
                break
            visited.add(uuid)
            if aiida_utils.is_exportable_process(candidate):
                return candidate
            # Container workflows such as QeAppWorkChain do not have a direct
            # exporter: one export action dispatches their supported child
            # WorkChains while keeping a single archive for the container.
            descendants = getattr(candidate, "called_descendants", ()) or ()
            if any(
                aiida_utils.is_exportable_process(descendant)
                for descendant in descendants
            ):
                return candidate
            candidate = getattr(candidate, "caller", None)
        return None

    def _clear_inferred_molecules(self):
        """Remove only molecule selectors inferred for the previously checked PK."""
        removed = [
            child
            for child in self.molecules_accordion.children
            if getattr(child, _INFERRED_MOLECULE_ATTR, False)
        ]
        retained = [
            child
            for child in self.molecules_accordion.children
            if not getattr(child, _INFERRED_MOLECULE_ATTR, False)
        ]
        self.molecules_accordion.children = retained
        close_owned_widgets(*removed)
        for index, molecule_widget in enumerate(retained):
            molecule_widget.object_index = index
            if molecule_widget.title:
                self.molecules_accordion.set_title(index, molecule_widget.title)

    def _populate_inferred_molecules(self, workchain):
        """Show explicit openBIS molecule relations carried by the input structure."""
        adapter = aiida_utils.result_adapter(workchain)
        if adapter is not None:
            roles = adapter.definitions(workchain)
            parents, children = adapter.structures(workchain, next(iter(roles)))
            identifiers = parents or children
            structure = orm.load_node(identifiers[0]) if identifiers else None
        else:
            structure = getattr(workchain.inputs, "structure", None)
        if structure is None:
            return
        inferred = aiida_utils.openbis_molecules_for_input_structure(
            self.openbis_session, structure
        )
        selected = {
            str(child.dropdown.value)
            for child in self.molecules_accordion.children
            if child.dropdown.value != "-1"
        }
        for molecule in inferred:
            permid = str(molecule.permId)
            if permid in selected:
                continue
            molecule_widget = widgets.MoleculeWidget(
                self.openbis_session,
                self.molecules_accordion,
                len(self.molecules_accordion.children),
            )
            object.__setattr__(molecule_widget, _INFERRED_MOLECULE_ATTR, True)
            options = list(molecule_widget.dropdown.options)
            option_values = {
                str(option[1] if isinstance(option, tuple) else option)
                for option in options
            }
            if permid not in option_values:
                name = aiida_utils._openbis_property(molecule, "name") or permid
                empa_number = aiida_utils._openbis_property(molecule, "empa_number")
                label = f"{empa_number} ({name})" if empa_number else str(name)
                options.append((label, permid))
                molecule_widget.dropdown.options = options
            self.molecules_accordion.children = [
                *self.molecules_accordion.children,
                molecule_widget,
            ]
            molecule_widget.dropdown.value = permid
            selected.add(permid)

    def clear_checked_simulation(self):
        """Invalidate the old review while retaining explicit destination/context choices."""
        self._clear_inferred_molecules()
        self._checked_workchain = None
        self.simulation_check_status.value = ""
        self._clear_preview_suggestions()
        self.preview_suggestions_status.value = ""
        self.simulations_dropdown.options = [("No checked simulation", "-1")]
        self.simulations_dropdown.value = "-1"

    def set_process_uuid(self, source_uuid):
        node = orm.load_node(source_uuid)
        pk = node.pk
        del node
        self.clear_checked_simulation()
        self.simulation_pk_input.value = pk

    def check_aiida_simulation(self, _button=None):
        """Validate a PK and prepare previews only for supported WorkChains."""
        self.clear_checked_simulation()
        pk = int(self.simulation_pk_input.value or 0)
        if pk <= 0:
            self.simulation_check_status.value = (
                "<p style='color:#b00020'>Enter a valid positive PK.</p>"
            )
            return
        try:
            node = orm.load_node(pk)
        except Exception:  # noqa: BLE001 - AiiDA backend-specific not-found errors
            self.simulation_check_status.value = (
                f"<p style='color:#b00020'>No AiiDA node exists with PK {pk}.</p>"
            )
            return

        workchain = self._exportable_ancestor(node)
        if workchain is None:
            self.simulation_check_status.value = (
                f"<p style='color:#b00020'>PK {pk} is an intermediate step or "
                "belongs to an unsupported workflow, and no supported parent "
                "WorkChain was found.</p>"
            )
            return
        if not aiida_utils.export_ready(workchain):
            self.simulation_check_status.value = (
                f"<p style='color:#b00020'>Workflow PK {workchain.pk} is not "
                "finished successfully and cannot be exported.</p>"
            )
            return

        self._checked_workchain = str(workchain.uuid)
        description = aiida_utils._workchain_description(workchain)
        suffix = f": {html.escape(description)}" if description else ""
        if workchain.pk != pk:
            prefix = (
                f"PK {pk} is an intermediate step. Use supported parent "
                f"WorkChain PK {workchain.pk}"
            )
        else:
            prefix = f"Supported {html.escape(workchain.process_label)} PK {pk}"
        self.simulation_check_status.value = (
            f"<p style='color:#237804'>{prefix}{suffix}</p>"
        )
        try:
            self._populate_inferred_molecules(workchain)
        except Exception as error:
            logger.warning(
                "Could not resolve molecule links for workflow %s.",
                workchain.uuid,
                exc_info=True,
            )
            self.simulation_check_status.value += (
                "<p style='color:#8a6d3b'>Could not inspect the input "
                f"structure's openBIS molecule links: {html.escape(str(error))}</p>"
            )
        label = f"{workchain.process_label} (PK: {workchain.pk})"
        self.simulations_dropdown.options = [(label, workchain.pk)]
        self.simulations_dropdown.value = workchain.pk

    def set_target_experiment(self, experiment_id):
        """Set the collection used for pre-export duplicate detection."""
        self.target_experiment_id = experiment_id
        if self.simulations_dropdown.value != "-1":
            self.load_aiida_preview_suggestions()

    def load_aiida_preview_suggestions(self, change=None):
        self._clear_preview_suggestions()
        self.existing_exports_warning.value = ""
        self.existing_exports_confirmation.value = False
        self.existing_exports_confirmation.layout.display = "none"
        self._requires_duplicate_confirmation = True
        selected_simulation = self.simulations_dropdown.value
        if selected_simulation == "-1":
            self.preview_suggestions_status.value = ""
            return
        if self.target_experiment_id in (None, "", "-1"):
            self.preview_suggestions_status.value = (
                "<p>Select an experiment to check which simulation results are "
                "already present in openBIS.</p>"
            )
            return

        self.preview_suggestions_status.value = "<p>Checking simulation results…</p>"
        try:
            suggestions = aiida_utils.render_workchain_preview_suggestions(
                selected_simulation,
                openbis_session=self.openbis_session,
                experiment_id=self.target_experiment_id,
            )
        except Exception as error:  # noqa: BLE001 - surface preview errors in UI
            self.preview_suggestions_status.value = (
                "<p style='color:#b00020'>Could not prepare simulation results: "
                f"{html.escape(str(error))}</p>"
            )
            return

        cards = []
        existing_count = 0
        incomplete_count = 0
        new_count = 0
        accessible_existing = {}
        for suggestion in suggestions:
            for record in suggestion.get("accessible_existing", []):
                accessible_existing[record["permid"]] = record
            existing = suggestion.get("existing")
            if existing is not None:
                checks = suggestion.get("export_checks", [])
                complete = bool(checks) and all(
                    check.state == "complete" for check in checks
                )
                if complete:
                    existing_count += 1
                else:
                    incomplete_count += 1
                self._preview_entries[suggestion["key"]] = {
                    "suggestion": suggestion,
                    "existing": True,
                }
                role_label = _RESULT_ROLE_LABELS.get(
                    suggestion["result_role"],
                    suggestion["result_role"].replace("_", " ").capitalize(),
                )
                url = existing.get("url")
                escaped_url = html.escape(str(url), quote=True)
                link = (
                    f" — <a href='{escaped_url}' target='_blank'>open in openBIS</a>"
                    if url
                    else f" — {html.escape(str(existing['permid']))}"
                )
                escaped_label = html.escape(role_label)
                state = (
                    "already present — complete"
                    if complete
                    else (
                        "status could not be verified"
                        if any(check.state == "unknown" for check in checks)
                        else "incomplete export — needs completion"
                    )
                )
                color = "#237804" if complete else "#8a6d3b"
                cards.append(
                    ipw.HTML(
                        f"<p style='color:{color}'><b>{escaped_label}</b> — "
                        f"{state}{link}</p>"
                    )
                )
                if not complete:
                    cards.append(
                        ipw.HTML(
                            export_recovery.report_html(
                                export_recovery.ExportReport(checks)
                            )
                        )
                    )
                if suggestion.get("needs_preview"):
                    controls, entry = _preview_choice_controls(suggestion)
                    entry["existing"] = True
                    self._preview_entries[suggestion["key"]] = entry
                    cards.extend(controls)
                    cards.append(
                        ipw.HTML(
                            "<p>The saved properties will be kept. Save again to complete missing components.</p>"
                        )
                    )
                continue

            new_count += 1
            property_widget = SimulationPropertiesWidget(self.openbis_session)
            property_widget.load_widgets(suggestion["object_type"])
            property_widget.set_values(suggestion["properties"])
            controls, entry = _preview_choice_controls(suggestion)
            entry.update(property_widget=property_widget, existing=False)
            self._preview_entries[suggestion["key"]] = entry
            cards.append(
                ipw.VBox(
                    [
                        ipw.HTML(f"<b>{html.escape(suggestion['title'])}</b>"),
                        ipw.HTML(
                            "<p>Review or edit the automatically derived openBIS "
                            "fields below.</p>"
                        ),
                        property_widget,
                        ipw.HTML("<b>ELN preview</b>"),
                        *controls,
                    ],
                    layout=ipw.Layout(
                        border="1px solid #cccccc", padding="10px", margin="4px 0"
                    ),
                )
            )

        self.preview_suggestions_box.children = cards
        if accessible_existing:
            links = []
            for record in accessible_existing.values():
                label = html.escape(str(record.get("name") or record["permid"]))
                url = html.escape(str(record.get("url") or ""), quote=True)
                collection = html.escape(str(record.get("collection") or ""))
                linked = (
                    f'<a href="{url}" target="_blank">{label}</a>' if url else label
                )
                links.append(f"<li>{linked} — {collection}</li>")
            allow_duplicate = getattr(self, "allow_duplicate_existing", True)
            self._requires_duplicate_confirmation = any(
                item.get("accessible_existing") and not item.get("existing")
                for item in suggestions
            )
            if not allow_duplicate:
                message = "The microscopy export reuses existing simulation records."
            elif self._requires_duplicate_confirmation:
                message = "Confirm below to create another simulation using the existing archive."
            else:
                message = (
                    "Export reuses results in the selected experiment and completes missing links or files. "
                    "Select the checkbox only to create another simulation."
                )
            self.existing_exports_warning.value = (
                "<p style='color:#8a6d3b'><b>This workflow already has simulation "
                "results in openBIS.</b> "
                + message
                + "</p><ul>"
                + "".join(links)
                + "</ul>"
            )
            if allow_duplicate:
                self.existing_exports_confirmation.layout.display = ""
        if suggestions:
            messages = []
            if existing_count:
                messages.append(f"{existing_count} already present")
            if incomplete_count:
                messages.append(
                    f"{incomplete_count} incomplete or unverified — save again to retry"
                )
            if new_count:
                messages.append(f"{new_count} new result(s) to review")
            self.preview_suggestions_status.value = (
                f"<p>Simulation results: {', '.join(messages)}.</p>"
            )
        else:
            self.preview_suggestions_status.value = (
                "<p>No supported simulation results were found.</p>"
            )

    def existing_export_confirmed(self):
        return (
            self.existing_exports_confirmation.layout.display == "none"
            or not getattr(self, "_requires_duplicate_confirmation", True)
            or self.existing_exports_confirmation.value
        )

    def duplicate_existing_requested(self):
        return (
            self.existing_exports_confirmation.layout.display != "none"
            and self.existing_exports_confirmation.value
        )

    def preview_overrides(self):
        if not self._preview_entries:
            raise ValueError(
                "No ELN preview suggestions are ready. Reselect the simulation "
                "to prepare them."
            )

        previews = {}
        for key, entry in self._preview_entries.items():
            if entry.get("existing") and not entry["suggestion"].get("needs_preview"):
                continue
            suggestion = entry["suggestion"]
            selected = _selected_preview(entry)
            if selected is None:
                raise ValueError(
                    f"A replacement preview is required for {suggestion['title']}."
                )
            previews[key] = selected
        return previews

    def property_overrides(self):
        if not self._preview_entries:
            raise ValueError(
                "No simulation field suggestions are ready. Reselect the simulation "
                "to prepare them."
            )
        return {
            key: entry["property_widget"].values(include_empty=True)
            for key, entry in self._preview_entries.items()
            if not entry.get("existing")
        }

    def load_simulation_type_properties(self, change):
        simulation_type = self.simulation_type_dropdown.value
        self.simulation_properties_widget.load_widgets(simulation_type)

    def load_widgets(self, used_aiida):
        self.used_aiida = used_aiida
        if self.used_aiida:
            children = [
                self.simulations_dropdown_hbox,
                self.simulation_check_status,
                self.related_objects_title,
                self.related_objects_help,
                self.select_molecules_title,
                self.molecules_accordion,
                self.add_molecule_button,
                self.select_material_title,
                self.material_type_dropdown,
                self.material_details_vbox,
            ]
            if self.product_molecules_available:
                children.extend(
                    [
                        self.select_reacprod_concepts_title,
                        self.reacprod_concepts_accordion,
                        self.add_reacprod_concept_button,
                    ]
                )
            children.extend(
                [
                    self.preview_suggestions_title,
                    self.preview_suggestions_status,
                    self.existing_exports_warning,
                    self.existing_exports_confirmation,
                    self.preview_suggestions_box,
                ]
            )
            self.children = children

        else:
            self._load_manual_reference_widgets()
            self.children = [
                self.select_simulation_type_title,
                self.simulation_type_hbox,
                self.simulation_properties_widget,
                self.select_atom_model_title,
                self.atom_model_widget,
                self.select_executables_title,
                self.executables_hbox,
                self.upload_image_preview_title,
                self.upload_image_preview_uploader,
                self.upload_datasets_title,
                self.upload_datasets_uploader,
            ]

    def load_material_type_widgets(self, change):
        if self.material_type_dropdown.value == "-1":
            self.material_details_vbox.children = []
            return
        else:
            material_options = [("Select material...", "-1")]

            material_dropdown = ipw.Dropdown(
                options=material_options, value=material_options[0][1]
            )

            sort_material_label = ipw.Label(
                value="Sort by:",
                layout=ipw.Layout(margin="0px", width="50px"),
                style={"description_width": "initial"},
            )

            name_checkbox = ipw.Checkbox(
                indent=False, layout=ipw.Layout(margin="2px", width="20px")
            )

            name_label = ipw.Label(
                value="Name",
                layout=ipw.Layout(margin="0px", width="50px"),
                style={"description_width": "initial"},
            )

            registration_date_checkbox = ipw.Checkbox(
                indent=False, layout=ipw.Layout(margin="2px", width="20px")
            )

            registration_date_label = ipw.Label(
                value="Registration date",
                layout=ipw.Layout(margin="0px", width="110px"),
                style={"description_width": "initial"},
            )

            select_material_box = ipw.HBox(
                children=[
                    material_dropdown,
                    sort_material_label,
                    name_checkbox,
                    name_label,
                    registration_date_checkbox,
                    registration_date_label,
                ]
            )

            material_details_html = ipw.HTML()

            self.material_details_vbox.children = [
                select_material_box,
                material_details_html,
            ]

            material_type = self.material_type_dropdown.value
            material_objects = utils.get_openbis_objects(
                self.openbis_session, type=material_type
            )
            materials_objects_names_permids = [
                (obj.props["name"], obj.permId) for obj in material_objects
            ]
            material_options += materials_objects_names_permids
            material_dropdown.options = material_options

            def sort_material_dropdown(change):
                options = material_options[1:]

                df = pd.DataFrame(options, columns=["name", "registration_date"])
                if name_checkbox.value and not registration_date_checkbox.value:
                    df = df.sort_values(by="name", ascending=True)
                elif not name_checkbox.value and registration_date_checkbox.value:
                    df = df.sort_values(by="registration_date", ascending=False)
                elif name_checkbox.value and registration_date_checkbox.value:
                    df = df.sort_values(
                        by=["name", "registration_date"], ascending=[True, False]
                    )

                options = list(df.itertuples(index=False, name=None))
                options.insert(0, material_options[0])
                material_dropdown.options = options

            def load_material_details(change):
                obj_permid = material_dropdown.value
                if obj_permid == "-1":
                    return
                else:
                    obj = utils.get_openbis_object(
                        self.openbis_session, sample_ident=obj_permid
                    )
                    obj_props = obj.props.all()
                    obj_details_string = "<div style='border: 1px solid grey; padding: 10px; margin: 10px;'>"
                    for key, value in obj_props.items():
                        if value:
                            prop_type = utils.get_openbis_property_type(
                                self.openbis_session, code=key
                            )
                            prop_label = prop_type.label
                            obj_details_string += f"<p><b>{prop_label}:</b> {value}</p>"

                    obj_details_string += "</div>"

                    material_details_html.value = obj_details_string

            name_checkbox.observe(sort_material_dropdown, names="value")
            registration_date_checkbox.observe(sort_material_dropdown, names="value")
            material_dropdown.observe(load_material_details, names="value")

    def _checked_structure(self):
        uuid = getattr(self, "_checked_workchain", None)
        if uuid is None:
            return None
        workchain = orm.load_node(uuid)
        if (adapter := aiida_utils.result_adapter(workchain)) is not None:
            roles = adapter.definitions(workchain)
            parents, children = adapter.structures(workchain, next(iter(roles)))
            identifiers = parents or children
            return orm.load_node(identifiers[0]) if identifiers else None
        inputs = getattr(workchain, "inputs", None)
        return getattr(inputs, "structure", None)

    def add_molecule(self, b):
        molecules_accordion_children = list(self.molecules_accordion.children)
        molecule_index = len(molecules_accordion_children)
        kwargs = {}
        structure = SimulationDetailsWidget._checked_structure(self)
        if structure is not None:
            kwargs["structure"] = structure
        molecule_widget = widgets.MoleculeWidget(
            self.openbis_session,
            self.molecules_accordion,
            molecule_index,
            **kwargs,
        )
        molecules_accordion_children.append(molecule_widget)
        self.molecules_accordion.children = molecules_accordion_children

    def add_reacprod_concept(self, b):
        reacprod_concepts_accordion_children = list(
            self.reacprod_concepts_accordion.children
        )
        reacprod_concept_index = len(reacprod_concepts_accordion_children)
        kwargs = {
            "collection_key": "Product Molecule",
            "role": "product molecule",
        }
        structure = SimulationDetailsWidget._checked_structure(self)
        if structure is not None:
            kwargs["structure"] = structure
        reacprod_concept_widget = widgets.MoleculeWidget(
            self.openbis_session,
            self.reacprod_concepts_accordion,
            reacprod_concept_index,
            **kwargs,
        )
        reacprod_concepts_accordion_children.append(reacprod_concept_widget)
        self.reacprod_concepts_accordion.children = reacprod_concepts_accordion_children


class MultiCheckboxWidget(ipw.HBox):
    """Explicit multi-value controlled-vocabulary editor."""

    def __init__(self, options, description):
        self.description = description
        self.options = tuple(options)
        self._checkboxes = {
            code: ipw.Checkbox(
                value=False,
                description=label,
                indent=False,
                layout=ipw.Layout(width="195px"),
            )
            for label, code in self.options
        }
        label_widget = ipw.Label(value=description, layout=ipw.Layout(width="220px"))
        options_widget = ipw.Box(
            children=tuple(self._checkboxes.values()),
            layout=ipw.Layout(display="flex", flex_flow="row wrap", width="630px"),
        )
        super().__init__(
            children=(label_widget, options_widget),
            layout=ipw.Layout(width="850px", align_items="flex-start"),
        )

    @property
    def value(self):
        return tuple(
            code for code, checkbox in self._checkboxes.items() if checkbox.value
        )

    @value.setter
    def value(self, selected):
        selected = set(selected or ())
        unknown = selected.difference(self._checkboxes)
        if unknown:
            raise ValueError(
                "Unknown controlled-vocabulary values: " + ", ".join(sorted(unknown))
            )
        for code, checkbox in self._checkboxes.items():
            checkbox.value = code in selected


class SimulationPropertiesWidget(ipw.VBox):
    """Schema-driven editor for manual, non-AiiDA simulation records."""

    _EXCLUDED_PROPERTIES = frozenset(
        {
            "EXECUTABLES",
            "AIIDA_NODE",
            "AIIDA_SOURCE_UUID",
            "DEFAULT_OBJECT_VIEW",
        }
    )

    def __init__(self, openbis_session):
        super().__init__()
        self._closed = False
        self.openbis_session = openbis_session
        self.simulation_type = ""
        self.fields = {}
        self.assignments = []
        self.title = ipw.HTML(
            value="<span style='font-weight: bold; font-size: 18px;'>"
            "Simulation properties</span>"
        )

    @staticmethod
    def _vocabulary_options(property_definition):
        vocabulary = property_definition.get("vocabulary")
        return [
            (label, code)
            for code, label in simulation_schema.VOCABULARIES.get(vocabulary, [])
        ]

    @classmethod
    def _field_widget(cls, property_definition, mandatory):
        data_type = property_definition["dataType"]
        label = property_definition["label"] + (" *" if mandatory else "")
        style = {"description_width": "220px"}
        layout = {"width": "850px"}
        if data_type == "BOOLEAN":
            return ipw.Checkbox(description=label, indent=False)
        if data_type == "MULTILINE_VARCHAR":
            return ipw.Textarea(description=label, style=style, layout=layout)
        if data_type == "CONTROLLEDVOCABULARY":
            options = cls._vocabulary_options(property_definition)
            if property_definition.get("multiValue"):
                return MultiCheckboxWidget(options=options, description=label)
            return ipw.Dropdown(
                options=[("Select...", "")] + options,
                description=label,
                style=style,
                layout=layout,
            )
        placeholder = ""
        if data_type == "ARRAY_REAL":
            placeholder = "Comma-separated numeric values"
        elif data_type in {"REAL", "INTEGER"}:
            placeholder = "Numeric value"
        return ipw.Text(
            description=label,
            placeholder=placeholder,
            style=style,
            layout=layout,
        )

    def load_widgets(self, simulation_type):
        self.simulation_type = simulation_type
        close_owned_widgets(*self.children, shared=(self.title,))
        self.children = ()
        self.fields = {}
        self.assignments = []
        if simulation_type not in simulation_schema.OBJECT_TYPES:
            self.children = []
            return

        sections = {}
        for assignment in simulation_schema.OBJECT_TYPES[simulation_type][
            "assignments"
        ]:
            code = assignment["code"]
            if code in self._EXCLUDED_PROPERTIES:
                continue
            definition = simulation_schema.PROPERTY_TYPES[code]
            widget = self._field_widget(definition, assignment["mandatory"])
            self.fields[code] = widget
            self.assignments.append(assignment)
            sections.setdefault(assignment["section"], []).append(widget)

        children = [self.title]
        for section, section_fields in sections.items():
            children.append(ipw.HTML(f"<h4>{html.escape(section)}</h4>"))
            children.extend(section_fields)
        self.children = children

    def close(self):
        if getattr(self, "_closed", False):
            return
        self._closed = True
        close_owned_widgets(*self.children, getattr(self, "title", None), self.layout)
        self.children = ()
        self.fields = {}
        super().close()

    def set_values(self, properties):
        """Populate assigned fields from lower-case pyBIS property values."""
        for code, widget in self.fields.items():
            definition = simulation_schema.PROPERTY_TYPES[code]
            key = code.lower()
            if key not in properties or properties[key] is None:
                continue
            value = properties[key]
            if definition["dataType"] == "ARRAY_REAL":
                widget.value = (
                    ", ".join(str(item) for item in value)
                    if isinstance(value, (list, tuple))
                    else str(value)
                )
            elif definition.get("multiValue"):
                widget.value = tuple(value)
            elif definition["dataType"] == "BOOLEAN":
                widget.value = bool(value)
            else:
                widget.value = str(value)

    def values(self, include_empty=False):
        """Validate widgets and return lower-case pyBIS property values."""
        properties = {}
        missing = []
        for assignment in self.assignments:
            code = assignment["code"]
            definition = simulation_schema.PROPERTY_TYPES[code]
            widget = self.fields[code]
            value = widget.value
            data_type = definition["dataType"]

            if data_type == "BOOLEAN":
                if assignment["mandatory"] or value or include_empty:
                    properties[code.lower()] = bool(value)
                continue
            if data_type == "ARRAY_REAL":
                text = value.strip()
                try:
                    raw_values = (
                        json.loads(text)
                        if text.startswith("[")
                        else [item.strip() for item in text.split(",") if item.strip()]
                    )
                    if any(isinstance(item, bool) for item in raw_values):
                        raise ValueError("Boolean array element")
                    value = [float(item) for item in raw_values]
                    if not all(math.isfinite(item) for item in value):
                        raise ValueError("Non-finite array element")
                except (TypeError, ValueError) as error:
                    raise ValueError(
                        f"{definition['label']} must contain finite numbers."
                    ) from error
            elif definition.get("multiValue"):
                value = list(value)
            else:
                value = str(value).strip()
                if value and data_type == "REAL":
                    try:
                        value = float(value)
                    except ValueError as error:
                        raise ValueError(
                            f"{definition['label']} must be a number."
                        ) from error
                elif value and data_type == "INTEGER":
                    try:
                        value = int(value)
                    except ValueError as error:
                        raise ValueError(
                            f"{definition['label']} must be an integer."
                        ) from error

            if value in ("", [], ()):  # optional fields are omitted from pyBIS
                if assignment["mandatory"]:
                    missing.append(definition["label"])
                elif include_empty:
                    properties[code.lower()] = None
                continue
            properties[code.lower()] = value

        if missing:
            raise ValueError("Complete the required fields: " + ", ".join(missing))
        if self.simulation_type == "MINIMUM_ENERGY_PATH":
            method = properties.get("mep_method")
            conditional = {
                "NEB": ("neb_variant", "NEB variant"),
                "REPLICA_CHAIN": (
                    "collective_variables",
                    "Collective variables",
                ),
                "OTHER": (
                    "other_method_description",
                    "Other MEP method description",
                ),
            }
            required = conditional.get(method)
            if required and not properties.get(required[0]):
                raise ValueError(
                    f"{required[1]} is required when MEP method is {method}."
                )
        return properties
