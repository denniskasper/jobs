"""Deriving a Source's config again, shown as a difference that a human accepts or rejects, through
the API.

Every page here is invented, as is every host.
"""

import json
from pathlib import Path

from starlette.testclient import TestClient

from conftest import (
    Answer,
    Pages,
    RememberedCommits,
    ScriptedModel,
    do,
    look,
    refused,
    register,
)
from test_sources import (
    FOLLOW_TO_LISTING,
    FOLLOW_TO_POSTINGS,
    INSTITUTE,
    LISTING,
    posting_page,
    read_source_file,
    serve_institute,
)

MOVED = "https://portal.example/careers/{}"
FOLLOW_TO_MOVED = json.dumps({"follow": r"/careers/\d+"})


def register_institute(dashboard: TestClient, network: Pages, model: ScriptedModel) -> Path:
    serve_institute(network)
    model.answers = [FOLLOW_TO_LISTING, FOLLOW_TO_POSTINGS]
    register(dashboard, INSTITUTE, label="Hafenstadt")
    return Path("sources") / "hafenstadt.yaml"


def redesign_the_portal(network: Pages) -> None:
    """The listing now links to its posting pages under another path."""
    network.serve(
        LISTING,
        "<html><body><a href='/careers/101'>Doctoral researcher</a>"
        "<a href='/careers/102'>Laboratory engineer</a></body></html>",
    )
    network.serve(MOVED.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    network.serve(MOVED.format(102), posting_page("102", "Laboratory engineer", "F-26-102-K3"))


def accept(dashboard: TestClient, name: str, derived: Answer) -> Answer:
    """Accept what deriving a Source's config again came to."""
    return do(
        dashboard,
        f"/api/sources/{name}/rederive/accept",
        proposed=derived["proposed"],
        base=derived["base"],
    )


def changed(derived: Answer) -> list[str]:
    """The lines of the difference that were removed or added."""
    return [line for line in derived["difference"] if line.startswith(("-", "+"))]


def test_deriving_again_shows_the_new_config_as_a_difference_and_writes_nothing(
    dashboard: TestClient,
    data_dir: Path,
    network: Pages,
    model: ScriptedModel,
    committer: RememberedCommits,
) -> None:
    file = data_dir / register_institute(dashboard, network, model)
    written = file.read_text(encoding="utf-8")
    commits = len(committer.commits)
    redesign_the_portal(network)
    model.answers = [FOLLOW_TO_LISTING, FOLLOW_TO_MOVED]

    derived = do(dashboard, "/api/sources/hafenstadt/rederive")

    lines = changed(derived)
    assert any(line.startswith("-") and r"/jobs/posting/\d+" in line for line in lines)
    assert any(line.startswith("+") and r"/careers/\d+" in line for line in lines)
    assert derived["same_way"] is False
    # The whole file is shown, and what stays of it as it is.
    assert " label: Hafenstadt" in derived["difference"]
    assert file.read_text(encoding="utf-8") == written
    assert len(committer.commits) == commits


def test_an_accepted_config_takes_effect_and_is_committed(
    dashboard: TestClient,
    data_dir: Path,
    network: Pages,
    model: ScriptedModel,
    committer: RememberedCommits,
) -> None:
    file = data_dir / register_institute(dashboard, network, model)
    redesign_the_portal(network)
    model.answers = [FOLLOW_TO_LISTING, FOLLOW_TO_MOVED]
    derived = do(dashboard, "/api/sources/hafenstadt/rederive")

    accepted = accept(dashboard, "hafenstadt", derived)

    assert accepted["text"] == derived["proposed"] == file.read_text(encoding="utf-8")
    config = read_source_file(data_dir, "hafenstadt")["config"]
    assert [hop["follow"] for hop in config["hops"]] == [
        r"portal\.example/jobs/list",
        r"/careers/\d+",
    ]
    assert committer.commits[-1].paths == [file]
    do(dashboard, "/api/sources/hafenstadt/poll")
    assert look(dashboard, "/api/sources/hafenstadt")["poll"]["postings"] == 2


def test_a_config_that_is_not_accepted_leaves_the_source_untouched(
    dashboard: TestClient,
    data_dir: Path,
    network: Pages,
    model: ScriptedModel,
    committer: RememberedCommits,
) -> None:
    file = data_dir / register_institute(dashboard, network, model)
    written = file.read_text(encoding="utf-8")
    commits = len(committer.commits)
    redesign_the_portal(network)
    model.answers = [FOLLOW_TO_LISTING, FOLLOW_TO_MOVED]
    do(dashboard, "/api/sources/hafenstadt/rederive")

    # Rejecting it is going back to the Source's page.
    rejected = look(dashboard, "/api/sources/hafenstadt")

    assert rejected["text"] == written
    assert file.read_text(encoding="utf-8") == written
    assert len(committer.commits) == commits


def test_a_config_is_never_derived_again_without_being_asked_for(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    file = data_dir / register_institute(dashboard, network, model)
    written = file.read_text(encoding="utf-8")
    asked = len(model.asked)
    redesign_the_portal(network)

    for _ in range(4):
        do(dashboard, "/api/poll")

    [source] = look(dashboard, "/api/sources")["sources"]
    assert source["health"]["condition"] == "unhealthy"
    assert len(model.asked) == asked
    assert file.read_text(encoding="utf-8") == written


def test_what_a_human_put_in_the_config_survives_deriving_it_again(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    serve_institute(network)
    model.answers = [
        FOLLOW_TO_LISTING,
        FOLLOW_TO_POSTINGS,
        json.dumps({"field": "description", "pattern": r"M8\b"}),
    ]
    register(dashboard, INSTITUTE, label="Hafenstadt", rule="only reference numbers in M8")
    file = data_dir / "sources" / "hafenstadt.yaml"
    file.write_text(
        file.read_text(encoding="utf-8").replace("interval: 1.0", "interval: 5.0"), "utf-8"
    )
    redesign_the_portal(network)
    model.answers = [FOLLOW_TO_LISTING, FOLLOW_TO_MOVED]

    derived = do(dashboard, "/api/sources/hafenstadt/rederive")
    accept(dashboard, "hafenstadt", derived)

    record = read_source_file(data_dir, "hafenstadt")
    assert record["label"] == "Hafenstadt"
    assert record["config"]["interval"] == 5.0
    assert record["config"]["filters"] == [
        {"field": "description", "pattern": r"M8\b", "rule": "only reference numbers in M8"}
    ]


def test_a_source_that_cannot_be_derived_again_is_left_as_it_is(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    file = data_dir / register_institute(dashboard, network, model)
    written = file.read_text(encoding="utf-8")
    network.serve(INSTITUTE, 404)

    why = refused(dashboard, "/api/sources/hafenstadt/rederive")

    assert "the Source was left as it is" in why
    assert "registered" not in why
    assert file.read_text(encoding="utf-8") == written


def test_a_config_derived_against_a_file_that_has_changed_since_is_not_accepted(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    file = data_dir / register_institute(dashboard, network, model)
    redesign_the_portal(network)
    model.answers = [FOLLOW_TO_LISTING, FOLLOW_TO_MOVED]
    derived = do(dashboard, "/api/sources/hafenstadt/rederive")
    edited = file.read_text(encoding="utf-8").replace("interval: 1.0", "interval: 5.0")
    file.write_text(edited, encoding="utf-8")

    why = refused(
        dashboard,
        "/api/sources/hafenstadt/rederive/accept",
        proposed=derived["proposed"],
        base=derived["base"],
    )

    assert "has changed since" in why
    assert file.read_text(encoding="utf-8") == edited


def test_a_source_that_cannot_be_read_is_not_derived_again(
    dashboard: TestClient, data_dir: Path, model: ScriptedModel
) -> None:
    file = data_dir / "sources" / "broken.yaml"
    file.parent.mkdir(parents=True)
    file.write_text("url: https://portal.example/jobs\n", encoding="utf-8")

    why = refused(dashboard, "/api/sources/broken/rederive")

    assert "fix it by hand first" in why
    assert model.asked == []


def test_a_source_whose_config_stopped_short_can_be_polled_once_derived_to_the_end(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    network.serve(LISTING, "<html><body><div id='app'></div></body></html>")
    model.answers = [json.dumps({"browser": True})]
    registered = register(dashboard, LISTING, label="Portal")
    assert registered["source"]["not_pollable"] is not None
    serve_institute(network)
    model.answers = [FOLLOW_TO_POSTINGS]

    derived = do(dashboard, "/api/sources/portal/rederive")
    accepted = accept(dashboard, "portal", derived)

    assert "unfinished" not in read_source_file(data_dir, "portal")["config"]
    assert accepted["source"]["not_pollable"] is None
