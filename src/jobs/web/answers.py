"""What the API answers with and is handed: a model for every body, from which the schema the
browser's client is generated from is made.

The answers are read off the engine's own values, so a field is named as the engine names it. Only
what a page shows is in them.
"""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from jobs.applications import Channel, Status
from jobs.extraction import Strategy
from jobs.letters import Author, Change, Outcome
from jobs.packets import Shape
from jobs.polling import Condition
from jobs.proposals import Why
from jobs.registrations import State

# The type, under a name a field called `date` does not shadow.
_Day = date


class Answer(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Refusal(Answer):
    """Why something was not done, in a sentence fit to show the user."""

    detail: str


class Unreadable(Answer):
    """A file that could not be read, and why."""

    name: str
    reason: str


# ── around every page ──


class SourcesMarker(Answer):
    """That there is something to know about a Registration."""

    to_be_read: bool
    """Whether one ended with something to read, which wins over one that is only to be known."""


class Shell(Answer):
    """What every page carries beside its own."""

    today: date
    version: str
    development: bool
    not_pushed: str | None
    """Why the data repository lacks what this server has committed, when it does."""
    proposals_new: int
    sources_marker: SourcesMarker | None


# ── Applications ──


class ApplicationRow(Answer):
    folder: str
    company: str
    role: str
    date: _Day
    status: Status
    sent_on: _Day | None


class Dot(Answer):
    folder: str
    at: float
    row: int


class Label(Answer):
    text: str
    at: float
    row: int


class Month(Answer):
    name: str
    at: float


class TimelineAnswer(Answer):
    headline: str
    summary: str
    dots: list[Dot]
    labels: list[Label]
    months: list[Month]
    tallest: int


class Dashboard(Answer):
    applications: list[ApplicationRow]
    problems: list[Unreadable]
    timeline: TimelineAnswer


class HeldPosting(Answer):
    company: str
    role: str
    location: str | None
    url: str | None
    deadline: date | None
    pay: str | None
    identifier: str | None
    posted: date | None
    description: str | None
    brought_in_by_hand: date | None


class HeldDocument(Answer):
    name: str
    shared: bool
    size: int | None


class SentFile(Answer):
    name: str
    sha256: str


class SubmissionAnswer(Answer):
    at: datetime
    channel: Channel
    channel_label: str
    where: str
    files: list[SentFile]


class SpanAnswer(Answer):
    change: Change
    text: str


class MessageAnswer(Answer):
    author: Author
    text: str
    html: str | None
    """What a model wrote, set as the Markdown it is. None for what the applicant wrote."""
    revision: Outcome | None
    note: bool


class LetterAnswer(Answer):
    """A Letter and its Conversation as they stand."""

    letter: str
    difference: list[list[SpanAnswer]] | None
    first_version: list[str] | None
    """Set in place of the difference while there is no Letter to differ from: the paragraphs of
    the waiting version, as HTML."""
    revision_waits: bool
    messages: list[MessageAnswer]
    under_way: bool
    unanswered: bool
    reason: str | None
    first_version_can_be_asked_for: bool
    missing: list[str]
    read_only: str | None
    problem: str | None


class ShapeChoice(Answer):
    value: Shape
    label: str


class ChannelChoice(Answer):
    value: Channel
    label: str


class ApplicationPage(Answer):
    folder: str
    company: str
    role: str
    date: _Day
    status: Status
    notes: str
    address: str
    sent: bool
    posting: HeldPosting | None
    posting_problem: str | None
    takes_text: bool
    documents: list[HeldDocument]
    documents_problem: str | None
    to_add: list[str]
    packet: list[str]
    shapes: list[ShapeChoice]
    default_shape: Shape
    channels: list[ChannelChoice]
    no_packet_printer: str | None
    no_letter_printer: str | None
    submissions: list[SubmissionAnswer]
    submissions_problem: str | None
    letter: LetterAnswer


class Holder(Answer):
    """The Application a link brought in again belongs to."""

    folder: str
    text: str
    """The text that came along, where its Posting has none and may be given it."""


class FilledIn(Answer):
    """The form that creates an Application, as it is to be shown."""

    company: str
    role: str
    link: str
    deadline: str
    text: str
    holder: Holder | None


class Created(Answer):
    folder: str
    created: bool
    """False when the link was on record already, and `folder` is where."""
    text: str


class DeletionPage(Answer):
    """What a Deletion would take along."""

    folder: str
    company: str
    role: str
    goes: list[str]


class Deleted(Answer):
    company: str
    role: str


class NewApplication(BaseModel):
    company: str = ""
    role: str = ""
    link: str = ""
    deadline: str = ""
    text: str = ""


class StatusChange(BaseModel):
    status: str = ""


class Written(BaseModel):
    """What the user wrote down. A field that is left out is left as it is."""

    notes: str | None = None
    address: str | None = None


class Text(BaseModel):
    text: str = ""


class DocumentName(BaseModel):
    name: str = ""


class DocumentMove(BaseModel):
    name: str = ""
    up: bool


class PacketShape(BaseModel):
    shape: str = ""


class Sending(BaseModel):
    channel: str = ""
    where: str = ""


class Said(BaseModel):
    message: str = ""


class Body(BaseModel):
    body: str = ""


# ── Proposals ──


class ProposalAnswer(Answer):
    source: str
    name: str
    company: str
    role: str
    url: str | None
    location: str | None
    deadline: date | None
    pay: str | None
    identifier: str | None
    posted: date | None
    first_seen: datetime | None
    description: str | None
    extract: str | None
    reason: str
    ages_out: date | None


class LeftOutAnswer(Answer):
    source: str
    name: str
    company: str
    role: str
    url: str | None
    location: str | None
    why: Why
    reason: str


class ProposalsPage(Answer):
    proposals: list[ProposalAnswer]
    left_out: list[LeftOutAnswer]
    held_back: int
    cap: int | None
    problems: list[Unreadable]


class Ticked(BaseModel):
    postings: list[str] = []
    """Each as `<source>/<name>`."""


# ── Sources ──


class HealthAnswer(Answer):
    condition: Condition
    reason: str | None


class PollErrorAnswer(Answer):
    reason: str
    url: str | None


class PollAnswer(Answer):
    polled: datetime
    postings: int
    rejected: int
    new: int
    changed: int
    errors: list[PollErrorAnswer]


class SourceRow(Answer):
    name: str
    title: str
    enabled: bool
    not_pollable: str | None
    hops: int
    strategy: Strategy
    keeps: list[str]
    """Its filter rules in words, none when it keeps everything."""
    health: HealthAnswer | None
    poll: PollAnswer | None


class RegistrationAnswer(Answer):
    identifier: int
    title: str
    url: str
    label: str
    rule: str
    state: State
    ended: bool
    ahead: int
    under_way_for: str | None
    source: str | None
    said: str | None
    """What is left to read about how it ended."""
    to_be_cleared: bool


class SourcesPage(Answer):
    sources: list[SourceRow]
    problems: list[Unreadable]
    registrations: list[RegistrationAnswer]


class ProvenanceAnswer(Answer):
    derived: datetime | None
    model: str | None
    # Named apart from `BaseModel.schema`.
    config_schema: int | None


class SourceDetails(Answer):
    title: str
    url: str
    enabled: bool
    not_pollable: str | None
    contacts: list[str]
    provenance: ProvenanceAnswer


class KeptPostingRow(Answer):
    name: str
    company: str
    role: str
    location: str | None
    url: str | None
    deadline: date | None
    expired: bool
    first_seen: datetime | None
    last_seen: datetime | None
    rejected: str | None


class SourcePage(Answer):
    name: str
    text: str
    """The Source's file as it is on disk."""
    source: SourceDetails | None
    problem: str | None
    """Why the file cannot be read as a Source, in place of `source`."""
    health: HealthAnswer | None
    poll: PollAnswer | None
    postings: list[KeptPostingRow]
    posting_problems: list[Unreadable]


class RederivationAnswer(Answer):
    proposed: str
    base: str
    difference: list[str]
    same_way: bool


class NewSource(BaseModel):
    url: str = ""
    label: str = ""
    rule: str = ""


class Seen(BaseModel):
    identifiers: list[int] = []


class Enabled(BaseModel):
    enabled: bool


class AcceptedRederivation(BaseModel):
    proposed: str = ""
    base: str = ""


# ── Documents ──


class SharedDocumentAnswer(Answer):
    name: str
    content_hash: str
    size: int


class DocumentsPage(Answer):
    documents: list[SharedDocumentAnswer]
    problem: str | None
