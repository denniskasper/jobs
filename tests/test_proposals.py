"""The proposal list: the rule filter, its reasons, the daily cap and ageing out, through the HTTP
surface.

Every Posting here is invented, as is every host.
"""

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import yaml
from starlette.testclient import TestClient

from conftest import (
    NOW,
    Answer,
    Pages,
    RememberedCommits,
    SettableClock,
    do,
    look,
    refused,
)
from jobs.postings import KeptPosting, mark
from jobs.proposals import Proposals
from jobs.relevance import Verdict
from test_polling import LISTING, POSTING, kept, listing_of, page_of, record, write_source

DAY = timedelta(days=1)


def write_posting(data_dir: Path, name: str, source: str = "hafenstadt", **fields: Any) -> Path:
    """Place a Posting on disk the way a poll keeps it."""
    record = {
        "company": "Hafenstadt Institute of Technology",
        "role": name.replace("-", " ").capitalize(),
        "location": "Hafenstadt",
        "url": f"https://portal.example/jobs/posting/{name}",
        "first_seen": NOW - timedelta(hours=1),
        "last_seen": NOW - timedelta(hours=1),
        "description": "Research position in experimental fluid dynamics.",
        **fields,
    }
    path = data_dir / "postings" / source / f"{name}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(record, sort_keys=False), encoding="utf-8")
    return path


def write_settings(data_dir: Path, text: str) -> None:
    (data_dir / "proposals.yaml").write_text(text, encoding="utf-8")


def on_disk(path: Path) -> dict[str, Any]:
    record = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(record, dict)
    return record


def show(dashboard: TestClient) -> Answer:
    """Open the Proposals page, which marks what it shows for the first time."""
    return do(dashboard, "/api/proposals/show")


def roles(page: Answer) -> list[str]:
    """What is proposed, from the top of the list."""
    return [each["role"] for each in page["proposals"]]


def left_out(dashboard: TestClient) -> dict[str, tuple[str, str]]:
    """What is not proposed, by role: the word for why, and the reason."""
    page = look(dashboard, "/api/proposals")
    return {each["role"]: (each["why"], each["reason"]) for each in page["left_out"]}


def test_a_kept_posting_is_proposed_with_what_deciding_takes(
    dashboard: TestClient, data_dir: Path
) -> None:
    write_posting(
        data_dir,
        "doctoral-researcher",
        deadline=datetime(2026, 10, 31).date(),
        description="Research position in experimental fluid dynamics. " * 40,
    )

    [proposal] = show(dashboard)["proposals"]

    assert proposal["company"] == "Hafenstadt Institute of Technology"
    assert proposal["role"] == "Doctoral researcher"
    assert proposal["location"] == "Hafenstadt"
    assert proposal["deadline"] == "2026-10-31"
    assert proposal["url"] == "https://portal.example/jobs/posting/doctoral-researcher"
    assert (proposal["source"], proposal["name"]) == ("hafenstadt", "doctoral-researcher")
    assert proposal["reason"] == ("no rules are set for it to fail, so every Posting is proposed")


def test_a_proposal_gives_everything_kept_of_its_posting_beside_it(
    dashboard: TestClient, data_dir: Path
) -> None:
    write_posting(
        data_dir,
        "doctoral-researcher",
        identifier="F-26-101-M8",
        posted=datetime(2026, 9, 1).date(),
        deadline=datetime(2026, 10, 31).date(),
        remuneration={"currency": "EUR", "low": "52000", "high": "61000.50", "per": "YEAR"},
    )
    write_posting(data_dir, "laboratory-engineer", remuneration={"low": "4200", "high": "4200"})

    proposed = {each["name"]: each for each in show(dashboard)["proposals"]}

    researcher = proposed["doctoral-researcher"]
    assert researcher["identifier"] == "F-26-101-M8"
    assert researcher["posted"] == "2026-09-01"
    assert researcher["pay"] == "EUR 52000 to 61000.50 per year"
    assert researcher["source"] == "hafenstadt"
    # When it was first found, which is not when it was first shown.
    assert researcher["first_seen"] == "2026-09-18T08:30:00Z"
    assert proposed["laboratory-engineer"]["pay"] == "4200"


def test_the_whole_description_is_there_to_open_behind_a_short_extract(
    dashboard: TestClient, data_dir: Path
) -> None:
    sentences = [f"Sentence number {number} of the description." for number in range(60)]
    write_posting(data_dir, "doctoral-researcher", description="\n\n".join(sentences))

    [proposal] = show(dashboard)["proposals"]

    assert proposal["description"] == "\n\n".join(sentences)
    extract = proposal["extract"]
    assert extract.startswith("Sentence number 0 of the description. Sentence number 1 of")
    assert extract.endswith(" …")
    assert " ".join(sentences).startswith(extract.removesuffix(" …"))
    assert len(extract) < 300


def test_a_short_description_is_given_whole_with_nothing_to_open(
    dashboard: TestClient, data_dir: Path
) -> None:
    write_posting(data_dir, "doctoral-researcher")

    [proposal] = show(dashboard)["proposals"]

    assert proposal["description"] == "Research position in experimental fluid dynamics."
    assert proposal["extract"] is None


def test_with_no_cap_set_every_posting_is_shown_at_once(
    dashboard: TestClient, data_dir: Path
) -> None:
    paths = [write_posting(data_dir, f"position-{number}") for number in range(12)]

    page = show(dashboard)

    assert len(page["proposals"]) == 12
    assert page["held_back"] == 0
    assert page["cap"] is None
    assert all("first_shown" in on_disk(path) for path in paths)


def test_the_first_time_a_posting_appears_is_written_on_it_and_committed(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    path = write_posting(data_dir, "doctoral-researcher")

    show(dashboard)

    assert on_disk(path)["first_shown"] == NOW
    [commit] = committer.commits
    assert commit.message == "Show 1 Posting"
    assert commit.paths == [path]


def test_first_shown_is_never_written_over(
    dashboard: TestClient, data_dir: Path, clock: SettableClock, committer: RememberedCommits
) -> None:
    path = write_posting(data_dir, "doctoral-researcher")
    show(dashboard)

    clock.now = NOW + timedelta(days=3)
    page = show(dashboard)

    assert roles(page) == ["Doctoral researcher"]
    assert on_disk(path)["first_shown"] == NOW
    assert len(committer.commits) == 1


def test_a_moment_already_written_is_not_written_over(data_dir: Path) -> None:
    path = write_posting(data_dir, "doctoral-researcher", first_shown=NOW)

    written = mark(data_dir, "hafenstadt", "doctoral-researcher", "first_shown", NOW + DAY)

    assert written is None
    assert on_disk(path)["first_shown"] == NOW


def test_what_was_shown_on_earlier_days_takes_no_room_under_todays_cap(
    dashboard: TestClient, data_dir: Path, clock: SettableClock
) -> None:
    write_settings(data_dir, "cap: 1\n")
    write_posting(data_dir, "position-a", first_seen=NOW - timedelta(hours=3))
    write_posting(data_dir, "position-b", first_seen=NOW - timedelta(hours=2))
    show(dashboard)

    clock.now = NOW + DAY
    page = show(dashboard)

    # Yesterday's is still undecided and stays, beside the one the cap lets through today.
    assert roles(page) == ["Position b", "Position a"]


def test_the_list_is_capped_per_day_and_the_rest_is_held_back_unshown(
    dashboard: TestClient, data_dir: Path
) -> None:
    write_settings(data_dir, "cap: 2\n")
    paths = [write_posting(data_dir, f"position-{number}") for number in range(5)]

    page = show(dashboard)

    assert len(page["proposals"]) == 2
    assert page["held_back"] == 3
    assert page["cap"] == 2
    assert sum("first_shown" in on_disk(path) for path in paths) == 2
    # Asking again the same day lets no more through.
    assert len(show(dashboard)["proposals"]) == 2
    assert sum("first_shown" in on_disk(path) for path in paths) == 2


def test_dismissing_todays_proposals_makes_no_room_under_the_cap(
    dashboard: TestClient, data_dir: Path
) -> None:
    write_settings(data_dir, "cap: 1\n")
    write_posting(data_dir, "position-a", first_seen=NOW - timedelta(hours=3))
    held_back = write_posting(data_dir, "position-b", first_seen=NOW - timedelta(hours=2))
    show(dashboard)

    page = do(dashboard, "/api/proposals/hafenstadt/position-a/dismiss")

    assert page["proposals"] == []
    assert page["held_back"] == 1
    assert "first_shown" not in on_disk(held_back)


def test_what_was_held_back_comes_before_what_was_found_since(
    dashboard: TestClient, data_dir: Path, clock: SettableClock
) -> None:
    write_settings(data_dir, "cap: 1\n")
    write_posting(data_dir, "position-b", first_seen=NOW - timedelta(hours=3))
    held_back = write_posting(
        data_dir, "position-c", source="zweistadt", first_seen=NOW - timedelta(hours=2)
    )
    show(dashboard)

    clock.now = NOW + timedelta(days=1)
    # Neither its name nor its Source puts what was found since behind what was held back.
    found_since = write_posting(data_dir, "position-a", first_seen=clock.now)
    page = show(dashboard)

    assert roles(page) == ["Position c", "Position b"]
    assert on_disk(held_back)["first_shown"] == clock.now
    assert "first_shown" not in on_disk(found_since)


def test_an_unticked_posting_ages_out_a_period_after_it_was_first_shown(
    dashboard: TestClient, data_dir: Path, clock: SettableClock
) -> None:
    write_settings(data_dir, "age_out_days: 7\n")
    # Found long ago, which starts no clock.
    path = write_posting(data_dir, "doctoral-researcher", first_seen=NOW - timedelta(days=60))
    [proposal] = show(dashboard)["proposals"]
    assert proposal["ages_out"] == "2026-09-25"

    clock.now = NOW + timedelta(days=6, hours=23)
    assert roles(show(dashboard)) == ["Doctoral researcher"]

    clock.now = NOW + timedelta(days=7)
    assert roles(show(dashboard)) == []
    # It stays in the record, and can be looked at.
    assert on_disk(path)["role"] == "Doctoral researcher"
    assert left_out(dashboard) == {
        "Doctoral researcher": (
            "Aged out",
            "Nobody decided on it within 7 days of 2026-09-18, when it was first shown",
        )
    }


def test_a_posting_held_back_for_longer_than_the_period_is_still_shown(
    dashboard: TestClient, data_dir: Path, clock: SettableClock
) -> None:
    write_settings(data_dir, "cap: 1\nage_out_days: 2\n")
    write_posting(data_dir, "position-a", first_seen=NOW - timedelta(hours=3))
    write_posting(data_dir, "position-b", first_seen=NOW - timedelta(hours=2))
    write_posting(data_dir, "position-c", first_seen=NOW - timedelta(hours=1))
    show(dashboard)
    clock.now = NOW + timedelta(days=1)
    show(dashboard)

    clock.now = NOW + timedelta(days=5)
    [proposal] = show(dashboard)["proposals"]

    assert proposal["role"] == "Position c"
    assert proposal["ages_out"] == "2026-09-25"


def test_a_dismissed_posting_leaves_the_list_and_the_decision_is_recorded(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    path = write_posting(data_dir, "doctoral-researcher")
    show(dashboard)

    dismissed = do(dashboard, "/api/proposals/hafenstadt/doctoral-researcher/dismiss")

    assert dismissed["proposals"] == []
    assert on_disk(path)["dismissed"] == NOW
    assert committer.commits[-1].message == (
        "Dismiss Doctoral researcher at Hafenstadt Institute of Technology"
    )
    assert committer.commits[-1].paths == [path]
    assert left_out(dashboard) == {"Doctoral researcher": ("Dismissed", "Dismissed on 2026-09-18")}


def test_dismissing_a_posting_that_is_not_proposed_is_refused(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    write_posting(data_dir, "doctoral-researcher")

    why = refused(dashboard, "/api/proposals/hafenstadt/no-such-posting/dismiss", status=404)

    assert why == "No Posting hafenstadt/no-such-posting is proposed."
    assert committer.commits == []


def test_the_global_rules_remove_postings_and_say_why(
    dashboard: TestClient, data_dir: Path
) -> None:
    write_settings(
        data_dir,
        "locations: [Hafenstadt, remote]\ninclude: [fluid dynamics]\nexclude: [sales]\n",
    )
    write_posting(data_dir, "doctoral-researcher")
    elsewhere = write_posting(data_dir, "laboratory-engineer", location="Bergdorf")
    write_posting(data_dir, "sales-engineer", description="Fluid dynamics sales.")
    write_posting(data_dir, "accountant", description="Bookkeeping for the institute.")

    [proposal] = show(dashboard)["proposals"]

    assert proposal["role"] == "Doctoral researcher"
    assert proposal["reason"] == ("it mentions fluid dynamics and its location matches Hafenstadt")
    # What the rules removed was never shown.
    assert "first_shown" not in on_disk(elsewhere)
    judged = "It was judged not worth proposing: "
    assert left_out(dashboard) == {
        "Laboratory engineer": (
            "Rejected",
            f"{judged}its location, Bergdorf, is none of Hafenstadt, remote",
        ),
        "Sales engineer": ("Rejected", f"{judged}it mentions sales, which is excluded"),
        "Accountant": ("Rejected", f"{judged}it mentions none of fluid dynamics"),
    }


def test_what_a_sources_filter_rules_removed_is_not_proposed_and_shows_their_reason(
    dashboard: TestClient, data_dir: Path
) -> None:
    write_posting(
        data_dir, "laboratory-engineer", rejected="its identifier, 102, does not match M8$"
    )

    assert roles(show(dashboard)) == []
    assert left_out(dashboard) == {
        "Laboratory engineer": (
            "Rejected",
            "Its Source's filter rules removed it: its identifier, 102, does not match M8$",
        )
    }


def test_relaxing_a_rule_brings_back_what_it_removed(dashboard: TestClient, data_dir: Path) -> None:
    write_settings(data_dir, "locations: [Hafenstadt]\n")
    write_posting(data_dir, "laboratory-engineer", location="Bergdorf")
    assert roles(show(dashboard)) == []

    write_settings(data_dir, "locations: [Hafenstadt, Bergdorf]\n")

    assert roles(show(dashboard)) == ["Laboratory engineer"]


def test_a_posting_past_its_deadline_is_not_proposed(dashboard: TestClient, data_dir: Path) -> None:
    path = write_posting(data_dir, "doctoral-researcher", deadline=(NOW - timedelta(days=1)).date())

    assert roles(show(dashboard)) == []
    assert "first_shown" not in on_disk(path)
    assert left_out(dashboard) == {
        "Doctoral researcher": ("Expired", "Its Deadline passed on 2026-09-17")
    }


def test_settings_that_cannot_be_read_are_reported_and_nothing_is_shown(
    dashboard: TestClient, data_dir: Path
) -> None:
    write_settings(data_dir, "cap: many\n")
    path = write_posting(data_dir, "doctoral-researcher")

    page = show(dashboard)

    assert page["proposals"] == []
    assert page["problems"] == [
        {"name": "proposals.yaml", "reason": "cap is not a whole number of at least 0"}
    ]
    assert "first_shown" not in on_disk(path)


def test_looking_at_what_is_not_proposed_shows_nothing_for_the_first_time(
    dashboard: TestClient, data_dir: Path, committer: RememberedCommits
) -> None:
    path = write_posting(data_dir, "doctoral-researcher")

    look(dashboard, "/api/proposals")

    assert "first_shown" not in on_disk(path)
    assert committer.commits == []


def test_a_poll_leaves_first_shown_where_it_is(
    dashboard: TestClient, data_dir: Path, network: Pages
) -> None:
    write_source(data_dir, "hafenstadt")
    network.serve(LISTING, listing_of(101))
    network.serve(POSTING.format(101), page_of(record("Doctoral researcher", "101")))
    do(dashboard, "/api/sources/hafenstadt/poll")
    show(dashboard)

    do(dashboard, "/api/sources/hafenstadt/poll")

    [posting] = kept(data_dir, "hafenstadt")
    assert posting["first_shown"] == NOW
    assert roles(show(dashboard)) == ["Doctoral researcher"]


# What every page but the one that shows the list asks for.
ELSEWHERE = ["/api/applications", "/api/proposals", "/api/documents", "/api/sources"]


def new_on(dashboard: TestClient) -> int:
    """How many Proposals the list would show for the first time, as every page counts them."""
    new: int = look(dashboard, "/api/shell")["proposals_new"]
    return new


def test_what_the_list_would_show_for_the_first_time_is_counted_on_its_tab(
    dashboard: TestClient, data_dir: Path
) -> None:
    first = write_posting(data_dir, "doctoral-researcher")
    write_posting(data_dir, "laboratory-engineer")

    for address in ELSEWHERE:
        look(dashboard, address)
        assert new_on(dashboard) == 2
    # Counting them shows none of them.
    assert "first_shown" not in on_disk(first)

    show(dashboard)
    assert new_on(dashboard) == 0


def test_what_the_cap_holds_back_is_not_new_until_the_day_it_would_be_shown(
    dashboard: TestClient, data_dir: Path, clock: SettableClock
) -> None:
    write_settings(data_dir, "cap: 1\n")
    write_posting(data_dir, "doctoral-researcher")
    write_posting(data_dir, "laboratory-engineer")

    assert new_on(dashboard) == 1
    show(dashboard)
    assert new_on(dashboard) == 0

    clock.now = NOW + DAY
    assert new_on(dashboard) == 1


def test_what_the_rules_remove_is_not_new(dashboard: TestClient, data_dir: Path) -> None:
    write_settings(data_dir, "exclude: [sales]\n")
    write_posting(data_dir, "sales-engineer", description="Fluid dynamics sales.")

    assert new_on(dashboard) == 0


class OnlyEngineers:
    """Stands for the scorer of a later spec: anything that judges a kept Posting."""

    def judge(self, posting: KeptPosting) -> Verdict:
        if "engineer" in posting.role:
            return Verdict(True, "it scored 0.9 against the profile")
        return Verdict(False, "it scored 0.1 against the profile")


def test_a_scorer_takes_the_place_of_the_rules_without_the_list_changing(
    data_dir: Path, clock: SettableClock, committer: RememberedCommits
) -> None:
    write_posting(data_dir, "laboratory-engineer")
    write_posting(data_dir, "accountant")

    listing = Proposals(data_dir, committer, clock, relevance=OnlyEngineers()).show()

    [proposal] = listing.proposals
    assert proposal.posting.role == "Laboratory engineer"
    assert proposal.reason == "it scored 0.9 against the profile"
    [left_out] = listing.left_out
    assert left_out.reason.endswith("it scored 0.1 against the profile")
