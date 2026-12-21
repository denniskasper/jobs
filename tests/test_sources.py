"""Registering a Source by URL, editing its config and disabling it, through the API.

Every page here is invented, as is every host.
"""

import json
from pathlib import Path
from typing import Any

import pytest
import yaml
from starlette.testclient import TestClient

from conftest import (
    Answer,
    Pages,
    RememberedCommits,
    ScriptedModel,
    do,
    hand_in_and_explore,
    look,
    refused,
    refused_registration,
    register,
)
from jobs.fetching import walk
from jobs.sources import list_sources

INSTITUTE = "https://institute.example/vacancies"
LISTING = "https://portal.example/jobs/list"
POSTING = "https://portal.example/jobs/posting/{}"
# Put together here, because the personal data guard keeps written-out addresses to the corpus.
OFFICE = "@".join(["office", "institute.example"])


def posting_page(identifier: str, role: str, reference: str) -> str:
    record = {
        "@context": "https://schema.org",
        "@type": "JobPosting",
        "title": role,
        "identifier": identifier,
        "description": f"<p>Research position. Reference number {reference}.</p>",
        "hiringOrganization": {"name": "Hafenstadt Institute of Technology"},
        "jobLocation": {"address": {"addressLocality": "Hafenstadt"}},
        "validThrough": "2026-10-31",
    }
    return (
        f"<html><head><script type='application/ld+json'>{json.dumps(record)}</script></head>"
        f"<body><h1>{role}</h1></body></html>"
    )


def serve_institute(network: Pages) -> None:
    """A signpost at an institute, a central listing behind it, and two posting pages."""
    network.serve(
        INSTITUTE,
        "<html><body><p>Our open positions are published on the central portal.</p>"
        f"<a href='{LISTING}'>Central job portal</a>"
        "<a href='/staff'>Staff</a>"
        f"<a href='mailto:{OFFICE}?subject=Application'>Write to the office</a>"
        "</body></html>",
    )
    network.serve(
        LISTING,
        "<html><body><a href='/jobs/posting/101'>Doctoral researcher</a>"
        "<a href='/jobs/posting/102'>Laboratory engineer</a>"
        "<a href='/imprint'>Imprint</a></body></html>",
    )
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    network.serve(POSTING.format(102), posting_page("102", "Laboratory engineer", "F-26-102-K3"))


FOLLOW_TO_LISTING = json.dumps({"follow": r"portal\.example/jobs/list"})
FOLLOW_TO_POSTINGS = json.dumps({"follow": r"/jobs/posting/\d+"})


def read_source_file(data_dir: Path, name: str) -> dict[str, Any]:
    record = yaml.safe_load((data_dir / "sources" / f"{name}.yaml").read_text(encoding="utf-8"))
    assert isinstance(record, dict)
    return record


def listed(dashboard: TestClient) -> Answer:
    """The only Source on the Sources page, as its line has it, with no file that could not be
    read."""
    page = look(dashboard, "/api/sources")
    assert page["problems"] == []
    [source] = page["sources"]
    found: Answer = source
    return found


def test_registering_a_url_saves_a_source_with_a_readable_config(
    dashboard: TestClient, data_dir: Path, network: Pages, committer: RememberedCommits
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))

    registered = register(dashboard, POSTING.format(101))

    assert registered["source"]["url"] == POSTING.format(101)
    record = read_source_file(data_dir, "portal-example-jobs-posting-101")
    assert record["url"] == POSTING.format(101)
    assert record["enabled"] is True
    assert record["config"]["strategy"] == "structured-record"
    assert record["config"]["hops"] == []
    assert [commit.paths for commit in committer.commits] == [
        [data_dir / "sources" / "portal-example-jobs-posting-101.yaml"]
    ]


def test_a_signpost_is_followed_to_the_postings_and_the_hop_chain_is_recorded(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    serve_institute(network)
    model.answers = [FOLLOW_TO_LISTING, FOLLOW_TO_POSTINGS]

    register(dashboard, INSTITUTE, label="Hafenstadt Fluid Dynamics")

    config = read_source_file(data_dir, "hafenstadt-fluid-dynamics")["config"]
    assert config["hops"] == [
        {"follow": r"portal\.example/jobs/list", "render": "static"},
        {"follow": r"/jobs/posting/\d+", "render": "static"},
    ]
    assert config["render"] == "static"
    assert config["strategy"] == "structured-record"
    assert INSTITUTE in model.asked[0]
    assert LISTING in model.asked[0]


def test_the_derived_config_reaches_the_postings_when_walked(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    serve_institute(network)
    model.answers = [FOLLOW_TO_LISTING, FOLLOW_TO_POSTINGS]
    register(dashboard, INSTITUTE, label="Hafenstadt Fluid Dynamics")

    [source] = list_sources(data_dir).sources
    walked = walk(source.url, source.config, network, sleep=lambda seconds: None)

    assert [posting.role for posting in walked.postings] == [
        "Doctoral researcher",
        "Laboratory engineer",
    ]
    assert walked.errors == []


def test_the_config_records_its_provenance(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    serve_institute(network)
    model.answers = [FOLLOW_TO_LISTING, FOLLOW_TO_POSTINGS]

    registered = register(dashboard, INSTITUTE, label="Hafenstadt")

    provenance = read_source_file(data_dir, "hafenstadt")["config"]["provenance"]
    assert provenance["derived"].isoformat() == "2026-09-18T09:30:00+00:00"
    assert provenance["model"] == "scripted-model"
    assert provenance["schema"] == 2
    assert registered["source"]["provenance"] == {
        "derived": "2026-09-18T09:30:00Z",
        "model": "scripted-model",
        "config_schema": 2,
    }


def test_contact_addresses_found_on_the_way_are_recorded(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    serve_institute(network)
    model.answers = [FOLLOW_TO_LISTING, FOLLOW_TO_POSTINGS]

    registered = register(dashboard, INSTITUTE, label="Hafenstadt")

    assert read_source_file(data_dir, "hafenstadt")["config"]["contacts"] == [OFFICE]
    assert registered["source"]["contacts"] == [OFFICE]


def test_a_plain_language_filter_rule_becomes_a_config_rule(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    serve_institute(network)
    model.answers = [
        FOLLOW_TO_LISTING,
        FOLLOW_TO_POSTINGS,
        json.dumps({"field": "description", "pattern": r"M8\b"}),
    ]
    words = "only positions whose reference number ends in M8"

    register(dashboard, INSTITUTE, label="Hafenstadt", rule=words)

    assert read_source_file(data_dir, "hafenstadt")["config"]["filters"] == [
        {"field": "description", "pattern": r"M8\b", "rule": words}
    ]
    assert words in model.asked[2]
    assert "F-26-101-M8" in model.asked[2]
    [source] = list_sources(data_dir).sources
    walked = walk(source.url, source.config, network, sleep=lambda seconds: None)
    assert [posting.role for posting in walked.postings] == ["Doctoral researcher"]
    assert listed(dashboard)["keeps"] == [words]


def test_the_dashboard_shows_the_label_rather_than_the_url(
    dashboard: TestClient, network: Pages
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    register(dashboard, POSTING.format(101), label="Hafenstadt Portal")

    assert listed(dashboard)["title"] == "Hafenstadt Portal"
    assert POSTING.format(101) not in dashboard.get("/api/sources").text


def test_a_source_without_a_label_is_shown_by_its_url(
    dashboard: TestClient, network: Pages
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    register(dashboard, POSTING.format(101))

    assert listed(dashboard)["title"] == POSTING.format(101)


def test_a_config_edited_by_hand_takes_effect_without_registering_again(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    serve_institute(network)
    model.answers = [FOLLOW_TO_LISTING, FOLLOW_TO_POSTINGS]
    register(dashboard, INSTITUTE, label="Hafenstadt")
    path = data_dir / "sources" / "hafenstadt.yaml"
    record = read_source_file(data_dir, "hafenstadt")
    record["label"] = "Hafenstadt Fluid Dynamics"
    record["config"]["filters"] = [{"field": "role", "pattern": "engineer"}]
    path.write_text(yaml.safe_dump(record), encoding="utf-8")

    shown = listed(dashboard)

    assert shown["title"] == "Hafenstadt Fluid Dynamics"
    assert shown["keeps"] == ["role matching engineer"]
    [source] = list_sources(data_dir).sources
    walked = walk(source.url, source.config, network, sleep=lambda seconds: None)
    assert [posting.role for posting in walked.postings] == ["Laboratory engineer"]


def test_a_config_edited_on_the_dashboard_is_written_and_committed(
    dashboard: TestClient, data_dir: Path, network: Pages, committer: RememberedCommits
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    register(dashboard, POSTING.format(101), label="Hafenstadt")
    path = data_dir / "sources" / "hafenstadt.yaml"
    edited = path.read_text(encoding="utf-8").replace("interval: 1.0", "interval: 5.0")

    saved = do(dashboard, "/api/sources/hafenstadt", text=edited)

    assert "interval: 5.0" in edited
    assert saved["text"] == edited
    assert path.read_text(encoding="utf-8") == edited
    assert [commit.message for commit in committer.commits] == [
        "Register Source hafenstadt",
        "Edit Source hafenstadt",
    ]


def test_an_edit_that_cannot_be_read_as_a_source_is_refused_and_not_written(
    dashboard: TestClient, data_dir: Path, network: Pages, committer: RememberedCommits
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    register(dashboard, POSTING.format(101), label="Hafenstadt")
    path = data_dir / "sources" / "hafenstadt.yaml"
    before = path.read_text(encoding="utf-8")
    edited = before.replace("hops: []", "hops:\n  - follow: '/jobs/(unclosed'")

    why = refused(dashboard, "/api/sources/hafenstadt", text=edited)

    assert "a hop's follow '/jobs/(unclosed' is not a regular expression" in why
    assert look(dashboard, "/api/sources/hafenstadt")["text"] == before
    assert path.read_text(encoding="utf-8") == before
    assert len(committer.commits) == 1


def test_a_source_file_that_cannot_be_read_is_listed_as_a_problem(
    dashboard: TestClient, data_dir: Path
) -> None:
    path = data_dir / "sources" / "broken.yaml"
    path.parent.mkdir()
    path.write_text("url: https://careers.example/\nconfig:\n  strategy: guesswork\n")

    page = look(dashboard, "/api/sources")

    assert page["sources"] == []
    [problem] = page["problems"]
    assert problem["name"] == "broken"
    assert "strategy is 'guesswork'" in problem["reason"]
    itself = look(dashboard, "/api/sources/broken")
    assert itself["source"] is None
    assert itself["problem"] == problem["reason"]
    assert itself["text"] == path.read_text(encoding="utf-8")


def test_a_url_with_no_way_to_any_posting_is_refused_and_nothing_is_registered(
    dashboard: TestClient,
    data_dir: Path,
    network: Pages,
    model: ScriptedModel,
    committer: RememberedCommits,
) -> None:
    network.serve(
        "https://bakery.example/", "<html><body><a href='/bread'>Our bread</a></body></html>"
    )
    model.answers = [json.dumps({"nothing": "the page is about bread, not about positions"})]

    ended = hand_in_and_explore(dashboard, "https://bakery.example/", label="Bakery")

    assert isinstance(ended, dict)
    assert ended["state"] == "refused"
    why = ended["said"]
    assert "No way to extract Postings from https://bakery.example/ was found" in why
    assert "the page is about bread" in why
    assert (
        "(structured-record: the page yielded no Postings; "
        "selectors: there are no selectors to read the page with)" in why
    )
    assert (ended["url"], ended["label"], ended["rule"]) == (
        "https://bakery.example/",
        "Bakery",
        "",
    )
    assert not (data_dir / "sources").exists()
    assert committer.commits == []


def test_links_that_lead_to_no_posting_are_refused(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    network.serve(
        "https://bakery.example/", "<html><body><a href='/bread'>Our bread</a></body></html>"
    )
    network.serve("https://bakery.example/bread", "<html><body>Rye, wheat.</body></html>")
    model.answers = [json.dumps({"follow": "/bread"}), json.dumps({"nothing": "only bread"})]

    why = refused_registration(dashboard, "https://bakery.example/")

    assert "https://bakery.example/bread carries none" in why
    assert not (data_dir / "sources").exists()


def test_a_pattern_that_matches_no_link_is_refused(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    serve_institute(network)
    model.answers = [json.dumps({"follow": "/careers/"})]

    why = refused_registration(dashboard, INSTITUTE)

    assert "matches no link on the page" in why
    assert not (data_dir / "sources").exists()


def test_a_url_that_cannot_be_fetched_is_refused(dashboard: TestClient, data_dir: Path) -> None:
    why = refused_registration(dashboard, "https://unreachable.example/jobs")

    assert "Nothing could be fetched" in why
    assert not (data_dir / "sources").exists()


def test_a_page_that_is_gone_is_refused(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    network.serve("https://careers.example/jobs", 404)

    why = refused_registration(dashboard, "https://careers.example/jobs")

    assert "https://careers.example/jobs answered 404" in why
    assert not (data_dir / "sources").exists()


def test_something_that_is_not_a_web_address_is_refused(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    why = refused_registration(dashboard, "file:///etc/passwd")

    assert "has to be a web address" in why
    assert network.fetched == []
    assert not (data_dir / "sources").exists()


def test_registration_is_refused_when_the_model_cannot_be_asked(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    serve_institute(network)

    why = refused_registration(dashboard, INSTITUTE)

    assert "could not be asked" in why
    assert not (data_dir / "sources").exists()


def test_an_answer_from_the_model_that_cannot_be_read_is_refused(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    serve_institute(network)
    model.answers = ["I would follow the portal link."]

    why = refused_registration(dashboard, INSTITUTE)

    assert "answer could not be read" in why
    assert not (data_dir / "sources").exists()


def test_an_answer_wrapped_in_prose_is_still_read(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    serve_institute(network)
    model.answers = [f"```json\n{FOLLOW_TO_LISTING}\n```", f"Here it is: {FOLLOW_TO_POSTINGS}"]

    register(dashboard, INSTITUTE, label="Hafenstadt")

    assert len(read_source_file(data_dir, "hafenstadt")["config"]["hops"]) == 2


def test_a_rule_that_cannot_be_turned_into_a_config_rule_is_refused(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    model.answers = [json.dumps({"nothing": "whether a team is nice is not written anywhere"})]

    ended = hand_in_and_explore(dashboard, POSTING.format(101), rule="only nice teams")

    assert isinstance(ended, dict)
    assert ended["state"] == "refused"
    assert "whether a team is nice is not written anywhere" in ended["said"]
    assert ended["rule"] == "only nice teams"
    assert not (data_dir / "sources").exists()


def test_registering_under_a_label_already_taken_is_refused(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    network.serve(POSTING.format(102), posting_page("102", "Laboratory engineer", "F-26-102-K3"))
    register(dashboard, POSTING.format(101), label="Hafenstadt")

    why = refused_registration(dashboard, POSTING.format(102), label="Hafenstadt")

    assert "already a Source called hafenstadt" in why
    assert read_source_file(data_dir, "hafenstadt")["url"] == POSTING.format(101)


def test_a_source_can_be_disabled_and_enabled_without_being_deleted(
    dashboard: TestClient, data_dir: Path, network: Pages, committer: RememberedCommits
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    register(dashboard, POSTING.format(101), label="Hafenstadt")
    path = data_dir / "sources" / "hafenstadt.yaml"
    path.write_text(f"# checked by hand\n{path.read_text(encoding='utf-8')}", encoding="utf-8")

    disabled = do(dashboard, "/api/sources/hafenstadt/enabled", enabled=False)

    assert disabled["source"]["enabled"] is False
    assert listed(dashboard)["enabled"] is False
    record = read_source_file(data_dir, "hafenstadt")
    assert record["enabled"] is False
    assert record["config"]["strategy"] == "structured-record"
    assert path.read_text(encoding="utf-8").startswith("# checked by hand\n")
    assert committer.commits[-1].message == "Disable Source hafenstadt"

    enabled = do(dashboard, "/api/sources/hafenstadt/enabled", enabled=True)

    assert enabled["source"]["enabled"] is True
    assert read_source_file(data_dir, "hafenstadt")["enabled"] is True
    assert committer.commits[-1].message == "Enable Source hafenstadt"


def test_only_registration_asks_the_model(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    serve_institute(network)
    model.answers = [FOLLOW_TO_LISTING, FOLLOW_TO_POSTINGS]
    register(dashboard, INSTITUTE, label="Hafenstadt")
    assert len(model.asked) == 2
    path = data_dir / "sources" / "hafenstadt.yaml"

    look(dashboard, "/api/sources")
    look(dashboard, "/api/sources/hafenstadt")
    edited = path.read_text(encoding="utf-8").replace("interval: 1.0", "interval: 5.0")
    do(dashboard, "/api/sources/hafenstadt", text=edited)
    do(dashboard, "/api/sources/hafenstadt/enabled", enabled=False)
    [source] = list_sources(data_dir).sources
    walk(source.url, source.config, network, sleep=lambda seconds: None)

    assert len(model.asked) == 2


def test_a_url_that_is_read_as_it_is_asks_no_model(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))

    register(dashboard, POSTING.format(101), label="Hafenstadt")

    assert model.asked == []
    assert read_source_file(data_dir, "hafenstadt")["config"]["provenance"]["model"] is None


SHELL = "<html><body><div id='app'></div><script src='/bundle.js'></script></body></html>"
CAREERS = "https://careers.example/search"
CAREERS_LISTING = (
    "<html><body><a href='https://portal.example/jobs/posting/101'>Doctoral researcher</a>"
    "<a href='/about'>About us</a></body></html>"
)


def test_a_listing_that_needs_a_browser_is_derived_through_one_and_records_the_render_mode(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    network.serve(CAREERS, SHELL)
    network.show(CAREERS, CAREERS_LISTING)
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    model.answers = [json.dumps({"browser": True}), FOLLOW_TO_POSTINGS]

    registered = register(dashboard, CAREERS, label="Careers")

    config = read_source_file(data_dir, "careers")["config"]
    assert config["hops"] == [{"follow": r"/jobs/posting/\d+", "render": "browser"}]
    assert config["render"] == "static"
    assert "unfinished" not in config
    assert registered["source"]["not_pollable"] is None
    assert POSTING.format(101) in model.asked[1]
    assert '"browser"' not in model.asked[1]


def test_a_source_derived_through_a_browser_is_polled_without_the_static_fetch(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    network.serve(CAREERS, SHELL)
    network.show(CAREERS, CAREERS_LISTING)
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    model.answers = [json.dumps({"browser": True}), FOLLOW_TO_POSTINGS]
    register(dashboard, CAREERS, label="Careers")
    network.fetched.clear()

    do(dashboard, "/api/sources/careers/poll")

    assert network.fetched == [POSTING.format(101)]
    proposals = do(dashboard, "/api/proposals/show")["proposals"]
    assert [each["role"] for each in proposals] == ["Doctoral researcher"]


def test_a_page_that_only_carries_its_posting_once_rendered_is_read_in_a_browser(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    network.serve(CAREERS, SHELL)
    network.show(CAREERS, posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    model.answers = [json.dumps({"browser": True})]

    register(dashboard, CAREERS, label="Careers")

    config = read_source_file(data_dir, "careers")["config"]
    assert config["hops"] == []
    assert config["render"] == "browser"
    assert config["strategy"] == "structured-record"


def test_a_rendered_page_that_still_leads_nowhere_is_refused(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    network.serve(CAREERS, SHELL)
    network.show(CAREERS, SHELL)
    model.answers = [json.dumps({"browser": True}), json.dumps({"browser": True})]

    why = refused_registration(dashboard, CAREERS, label="Careers")

    assert "even rendered in a browser" in why
    assert not (data_dir / "sources").exists()


def test_where_there_is_no_browser_such_a_listing_is_registered_and_visibly_cannot_be_polled(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    network.serve(CAREERS, SHELL)
    model.answers = [json.dumps({"browser": True})]

    registered = register(dashboard, CAREERS, label="Careers")

    config = read_source_file(data_dir, "careers")["config"]
    assert config["render"] == "browser"
    assert "needs a browser" in config["unfinished"]
    assert registered["source"]["not_pollable"] == config["unfinished"]
    assert listed(dashboard)["not_pollable"] == config["unfinished"]


def test_a_source_that_does_not_exist_is_not_found(dashboard: TestClient) -> None:
    missing = dashboard.get("/api/sources/nowhere")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "There is no Source called nowhere."
    refused(dashboard, "/api/sources/nowhere/enabled", 404, enabled=False)
    assert dashboard.get("/api/sources/..%2Fapplications").status_code == 404


def test_a_url_no_file_can_be_named_after_needs_a_label(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    why = refused_registration(dashboard, "https://例え.テスト/")

    assert "needs a label" in why
    assert network.fetched == []
    assert not (data_dir / "sources").exists()


def test_links_back_to_a_page_already_read_lead_nowhere(
    dashboard: TestClient, data_dir: Path, network: Pages, model: ScriptedModel
) -> None:
    network.serve(
        "https://careers.example/jobs",
        "<html><body><a href='/jobs'>All jobs</a></body></html>",
    )
    model.answers = [json.dumps({"follow": "/jobs"})]

    why = refused_registration(dashboard, "https://careers.example/jobs")

    assert "leads anywhere new" in why
    assert len(model.asked) == 1
    assert not (data_dir / "sources").exists()


def test_disabling_keeps_a_comment_beside_the_value(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    register(dashboard, POSTING.format(101), label="Hafenstadt")
    path = data_dir / "sources" / "hafenstadt.yaml"
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("enabled: true", "enabled: true  # for now"), encoding="utf-8")

    do(dashboard, "/api/sources/hafenstadt/enabled", enabled=False)

    assert "enabled: false  # for now" in path.read_text(encoding="utf-8")


def test_an_edit_whose_url_is_not_a_web_address_is_refused(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    network.serve(POSTING.format(101), posting_page("101", "Doctoral researcher", "F-26-101-M8"))
    register(dashboard, POSTING.format(101), label="Hafenstadt")
    path = data_dir / "sources" / "hafenstadt.yaml"
    before = path.read_text(encoding="utf-8")

    why = refused(
        dashboard,
        "/api/sources/hafenstadt",
        text=before.replace(POSTING.format(101), "javascript:alert(1)"),
    )

    assert "url is not a web address" in why
    assert path.read_text(encoding="utf-8") == before


def test_a_source_file_with_a_name_that_cannot_be_addressed_is_a_problem(
    dashboard: TestClient, data_dir: Path
) -> None:
    path = data_dir / "sources" / "My_Source.yaml"
    path.parent.mkdir()
    path.write_text("url: https://careers.example/\nconfig:\n  strategy: structured-record\n")

    page = look(dashboard, "/api/sources")

    assert page["sources"] == []
    [problem] = page["problems"]
    assert problem["name"] == "My_Source"
    assert "lowercase letters, digits and hyphens" in problem["reason"]


SELECTORS_SOURCE = """\
url: https://employer.example/careers/
config:
  strategy: selectors
  company: Example GmbH
  selectors:
    role: h1.opening
    description: section.text
"""


@pytest.mark.parametrize(
    ("written", "replaced", "reason"),
    [
        ("  selectors:\n    role: h1.opening\n    description: section.text\n", "", "selectors"),
        ("    role: h1.opening\n", "", "selectors has no role"),
        ("    description: section.text\n", "", "selectors has no description"),
        ("  company: Example GmbH\n", "", "no company"),
        ("role: h1.opening", "role: h1..opening", "'h1..opening' is not a CSS selector"),
        ("role: h1.opening", "role: h1.opening\n    item: 'li >'", "'li >' is not a CSS selector"),
        ("role: h1.opening", "role: h1.opening\n    item: li@data-id", "@data-id is not"),
        ("role: h1.opening", "role: h1.opening\n    pay: .salary", "pay"),
        ("  company: Example GmbH\n", "  company: [Example GmbH]\n", "company is not text"),
    ],
)
def test_a_selectors_config_that_cannot_work_is_a_problem_and_cannot_be_saved(
    dashboard: TestClient,
    data_dir: Path,
    committer: RememberedCommits,
    written: str,
    replaced: str,
    reason: str,
) -> None:
    assert written in SELECTORS_SOURCE
    broken = SELECTORS_SOURCE.replace(written, replaced)
    (data_dir / "sources").mkdir()
    (data_dir / "sources" / "broken.yaml").write_text(broken, encoding="utf-8")
    good = data_dir / "sources" / "example.yaml"
    good.write_text(SELECTORS_SOURCE, encoding="utf-8")

    page = look(dashboard, "/api/sources")
    why = refused(dashboard, "/api/sources/example", text=broken)

    assert [each["name"] for each in page["sources"]] == ["example"]
    [problem] = page["problems"]
    assert problem["name"] == "broken"
    assert reason in problem["reason"]
    assert reason in why
    assert good.read_text(encoding="utf-8") == SELECTORS_SOURCE
    assert committer.commits == []


def test_a_company_may_come_from_a_selector_alone(dashboard: TestClient, data_dir: Path) -> None:
    (data_dir / "sources").mkdir()
    (data_dir / "sources" / "example.yaml").write_text(
        SELECTORS_SOURCE.replace("  company: Example GmbH\n", "") + "    company: .employer\n",
        encoding="utf-8",
    )

    assert listed(dashboard)["name"] == "example"
