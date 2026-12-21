"""Applications: the list with its Timeline, and one with its Posting, its Documents, its Packet,
its Submissions, its Letter and the Conversation about it."""

from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, File, UploadFile
from markdown_it import MarkdownIt
from starlette.responses import FileResponse, PlainTextResponse, Response

from jobs import guess, packets
from jobs.applications import (
    AlreadyBroughtIn,
    Application,
    Channel,
    change_status,
    create_application,
    documents_of,
    give_text,
    hold_own,
    hold_shared,
    holding,
    lacks_text,
    let_go,
    list_applications,
    move_document,
    posting_of,
    read_application,
    refuse_if_sent,
    submissions_of,
    write_down,
)
from jobs.documents import list_shared
from jobs.letters import ANSWER_UNDER_WAY, Author, Message, Standing
from jobs.printing import NotPrinted, letter_page
from jobs.records import Malformed, NotFound, Refused
from jobs.timeline import timeline
from jobs.web.answers import (
    ApplicationPage,
    ApplicationRow,
    Body,
    ChannelChoice,
    Created,
    Dashboard,
    Deleted,
    DeletionPage,
    DocumentMove,
    DocumentName,
    Dot,
    FilledIn,
    HeldDocument,
    HeldPosting,
    Holder,
    Label,
    LetterAnswer,
    MessageAnswer,
    Month,
    NewApplication,
    PacketShape,
    Said,
    Sending,
    SentFile,
    ShapeChoice,
    SpanAnswer,
    StatusChange,
    SubmissionAnswer,
    Text,
    TimelineAnswer,
    Unreadable,
    Written,
)
from jobs.web.documents import read_upload
from jobs.web.service import Service

# How what a model writes is set on a page: as the PDF of a Letter sets it, with no markup of its
# own let through and no image fetched.
_MARKDOWN = MarkdownIt("commonmark", {"html": False}).disable("image")

# What is said where a PDF of a Letter would be, by a service that was started without a printer.
NO_PRINTER = "No PDF can be built: this service was started without a printer."

# What a built file of a Packet is served as.
_MEDIA_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}

# An Application is addressed by its folder, which is its company's folder and its own in it.
_ONE = "/applications/{company}/{name}"

# A link checker or a download manager asks for a file's headers alone.
_FILE = ["GET", "HEAD"]


def router(service: Service) -> APIRouter:
    routes = APIRouter(tags=["applications"])
    data_dir, committer = service.data_dir, service.committer
    letters, printer, clock = service.letters, service.printer, service.clock

    @routes.get("/applications")
    def applications() -> Dashboard:
        listing = list_applications(data_dir)
        drawn = timeline(listing.applications, clock().date())
        return Dashboard(
            applications=[ApplicationRow.model_validate(each) for each in listing.applications],
            problems=[
                Unreadable(name=each.folder, reason=each.reason) for each in listing.problems
            ],
            timeline=TimelineAnswer(
                headline=drawn.headline,
                summary=drawn.summary,
                dots=[
                    Dot(folder=dot.application.folder, at=dot.at, row=dot.row) for dot in drawn.dots
                ],
                labels=[Label.model_validate(each) for each in drawn.labels],
                months=[Month.model_validate(each) for each in drawn.months],
                tallest=drawn.tallest,
            ),
        )

    def holder_of(application: Application, text: str) -> Holder:
        """Its Posting, brought in without a text, may be given the one that came along; any
        other drops that text."""
        try:
            takes_text = lacks_text(posting_of(data_dir, application.folder))
        except Malformed:
            takes_text = False
        return Holder(folder=application.folder, text=text if takes_text and text.strip() else "")

    @routes.get("/applications/new")
    def fill_in_application(
        company: str = "",
        role: str = "",
        link: str = "",
        deadline: str = "",
        text: str = "",
        title: str = "",
    ) -> FilledIn:
        """The form as a share or a bookmark fills it in, or the Application its link is on record
        with. Nothing is created, saved or fetched."""
        entered = guess.filled_in(
            {"company": company, "role": role, "link": link, "deadline": deadline, "text": text},
            title=title,
        )
        held_by = holding(data_dir, entered["link"]) if entered["link"].strip() else None
        return FilledIn(
            company=entered["company"],
            role=entered["role"],
            link=entered["link"],
            deadline=entered["deadline"],
            text=entered["text"],
            holder=holder_of(held_by, entered["text"]) if held_by else None,
        )

    @routes.post("/applications")
    def create(new: NewApplication) -> Created:
        entered = guess.filled_in(new.model_dump())
        try:
            created = create_application(data_dir, committer, **entered, on=clock().date())
        except AlreadyBroughtIn as already:
            holder = holder_of(already.application, entered["text"])
            return Created(folder=holder.folder, created=False, text=holder.text)
        return Created(folder=created.folder, created=True, text="")

    @routes.get(_ONE)
    def application(company: str, name: str) -> ApplicationPage:
        return shown(f"{company}/{name}")

    def shown(folder: str) -> ApplicationPage:
        found = read_application(data_dir, folder)
        posting, posting_problem = _or_problem(lambda: posting_of(data_dir, folder))
        held, documents_problem = _or_problem(lambda: documents_of(data_dir, folder))
        # When they cannot be read the Documents page says why; here there is only nothing to add.
        shared, _ = _or_problem(lambda: list_shared(data_dir))
        submissions, submissions_problem = _or_problem(lambda: submissions_of(data_dir, folder))
        names = {each.name for each in held or []}
        return ApplicationPage(
            folder=found.folder,
            company=found.company,
            role=found.role,
            date=found.date,
            status=found.status,
            notes=found.notes,
            address=found.address,
            sent=found.sent,
            posting=HeldPosting.model_validate(posting) if posting else None,
            posting_problem=posting_problem,
            takes_text=lacks_text(posting),
            documents=[HeldDocument.model_validate(each) for each in held or []],
            documents_problem=documents_problem,
            to_add=[each.name for each in shared or [] if each.name not in names],
            packet=packets.built(data_dir, folder),
            shapes=[ShapeChoice(value=each, label=each.label) for each in packets.Shape],
            default_shape=packets.DEFAULT,
            channels=[ChannelChoice(value=each, label=each.label) for each in Channel],
            no_packet_printer=None if printer else packets.NO_PRINTER,
            no_letter_printer=None if printer else NO_PRINTER,
            submissions=[
                SubmissionAnswer(
                    at=each.at,
                    channel=each.channel,
                    channel_label=each.channel.label,
                    where=each.where,
                    files=[SentFile(name=file, sha256=sha) for file, sha in each.manifest.items()],
                )
                for each in submissions or []
            ],
            submissions_problem=submissions_problem,
            letter=_letter(letters.look(folder)),
        )

    @routes.post(_ONE)
    def save_application(company: str, name: str, written: Written) -> ApplicationPage:
        folder = f"{company}/{name}"
        write_down(data_dir, committer, folder, **written.model_dump(exclude_none=True))
        return shown(folder)

    @routes.post(_ONE + "/status")
    def set_status(company: str, name: str, change: StatusChange) -> Dashboard:
        change_status(data_dir, committer, f"{company}/{name}", to=change.status, on=clock().date())
        return applications()

    @routes.post(_ONE + "/posting/text")
    def give_posting_text(company: str, name: str, given: Text) -> ApplicationPage:
        folder = f"{company}/{name}"
        give_text(data_dir, committer, folder, given.text)
        return shown(folder)

    # ── its Documents ──

    @routes.post(_ONE + "/documents/add")
    def add_held_document(company: str, name: str, added: DocumentName) -> ApplicationPage:
        folder = f"{company}/{name}"
        hold_shared(data_dir, committer, folder, added.name)
        return shown(folder)

    @routes.post(_ONE + "/documents/upload")
    def upload_held_document(
        company: str, name: str, file: Annotated[UploadFile | None, File()] = None
    ) -> ApplicationPage:
        folder = f"{company}/{name}"
        content, filename = read_upload(file)
        hold_own(data_dir, committer, folder, filename, content)
        return shown(folder)

    @routes.post(_ONE + "/documents/remove")
    def remove_held_document(company: str, name: str, removed: DocumentName) -> ApplicationPage:
        folder = f"{company}/{name}"
        let_go(data_dir, committer, folder, removed.name)
        return shown(folder)

    @routes.post(_ONE + "/documents/move")
    def move_held_document(company: str, name: str, moved: DocumentMove) -> ApplicationPage:
        folder = f"{company}/{name}"
        move_document(data_dir, committer, folder, moved.name, up=moved.up)
        return shown(folder)

    # ── its Packet and its Submissions ──

    @routes.post(_ONE + "/packet")
    def build_packet(company: str, name: str, wanted: PacketShape) -> ApplicationPage:
        folder = f"{company}/{name}"
        if printer is None:
            raise Refused(packets.NO_PRINTER)
        packets.build(
            data_dir,
            committer,
            letters,
            printer,
            folder,
            shape=wanted.shape or packets.DEFAULT,
            on=clock().date(),
        )
        return shown(folder)

    @routes.post(_ONE + "/sent")
    def mark_sent(company: str, name: str, sending: Sending) -> ApplicationPage:
        folder = f"{company}/{name}"
        packets.mark_sent(
            data_dir,
            committer,
            letters,
            folder,
            channel=sending.channel,
            where=sending.where,
            at=clock(),
        )
        return shown(folder)

    # The files are links a browser follows, not answers the client reads, so what is wrong with
    # one is said in plain text and none of them is in the schema.

    @routes.api_route(_ONE + "/packet/{file}", methods=_FILE, include_in_schema=False)
    def packet_file(company: str, name: str, file: str) -> Response:
        try:
            path = packets.file_of(data_dir, f"{company}/{name}", file)
        except NotFound as not_found:
            return PlainTextResponse(str(not_found), status_code=404)
        # Built anew under the same name whenever the Packet is built again.
        return _served(path, file, {"Cache-Control": "no-store"})

    @routes.api_route(_ONE + "/sent/{number}/{file}", methods=_FILE, include_in_schema=False)
    def sent_file(company: str, name: str, number: int, file: str) -> Response:
        folder = f"{company}/{name}"
        try:
            submissions = submissions_of(data_dir, folder)
            if not 1 <= number <= len(submissions):
                raise NotFound(f"{folder} has no Submission {number}.")
            path = packets.sent_file(data_dir, submissions[number - 1], file)
        except (NotFound, Malformed) as not_found:
            return PlainTextResponse(str(not_found), status_code=404)
        return _served(path, file)

    # ── its Letter ──

    @routes.post(_ONE + "/letter/ask")
    def ask_for_letter(company: str, name: str) -> ApplicationPage:
        """Only taken on here, as is every message: the model is asked in the background."""
        folder = f"{company}/{name}"
        letters.ask_for_first(folder)
        return shown(folder)

    @routes.post(_ONE + "/letter/say")
    def say_about_letter(company: str, name: str, said: Said) -> ApplicationPage:
        folder = f"{company}/{name}"
        letters.say(folder, said.message)
        return shown(folder)

    @routes.post(_ONE + "/letter/again")
    def send_again(company: str, name: str) -> ApplicationPage:
        folder = f"{company}/{name}"
        letters.send_again(folder)
        return shown(folder)

    @routes.post(_ONE + "/letter/accept")
    def accept_revision(company: str, name: str) -> ApplicationPage:
        folder = f"{company}/{name}"
        letters.accept(folder)
        return shown(folder)

    @routes.post(_ONE + "/letter/reject")
    def reject_revision(company: str, name: str) -> ApplicationPage:
        folder = f"{company}/{name}"
        letters.reject(folder)
        return shown(folder)

    @routes.post(_ONE + "/letter/edit")
    def edit_letter(company: str, name: str, edited: Body) -> ApplicationPage:
        folder = f"{company}/{name}"
        letters.edit(folder, edited.body)
        return shown(folder)

    @routes.api_route(_ONE + "/letter.pdf", methods=_FILE, include_in_schema=False)
    def letter_pdf(company: str, name: str) -> Response:
        return pdf_of(f"{company}/{name}", of_revision=False)

    @routes.api_route(_ONE + "/letter/revision.pdf", methods=_FILE, include_in_schema=False)
    def revision_pdf(company: str, name: str) -> Response:
        return pdf_of(f"{company}/{name}", of_revision=True)

    def print_body(folder: str, of_revision: bool) -> bytes:
        """The PDF of the Letter in `folder` as it stands, or of the one the Revision that waits
        there would make: the same page but for the body."""
        found = read_application(data_dir, folder)
        standing = letters.look(folder)
        if standing.problem:
            raise Malformed(standing.problem)
        body = standing.waiting if of_revision else standing.letter
        if not body:
            raise NotFound(
                f"{folder} has no Revision waiting to preview."
                if of_revision
                else f"{folder} has no Letter to build a PDF of."
            )
        assert printer is not None
        return printer.print(letter_page(data_dir, found, body, clock().date()))

    def pdf_of(folder: str, of_revision: bool) -> Response:
        if printer is None:
            return PlainTextResponse(NO_PRINTER, status_code=503)
        try:
            pdf = print_body(folder, of_revision)
        except Refused as refusal:
            missing = isinstance(refusal, NotFound)
            return PlainTextResponse(str(refusal), status_code=404 if missing else 422)
        except Malformed as malformed:
            return PlainTextResponse(f"No PDF can be built: {malformed}.", status_code=422)
        except NotPrinted as not_printed:
            return PlainTextResponse(str(not_printed), status_code=503)
        name = "revision" if of_revision else "letter"
        return Response(
            pdf,
            media_type="application/pdf",
            headers={
                # Told apart by name once saved: a Revision is not the Letter yet.
                "Content-Disposition": f'inline; filename="{name}.pdf"',
                # Built anew whenever it is asked for: the body, the address and the day change,
                # and none of them shows in the address of the PDF.
                "Cache-Control": "no-store",
            },
        )

    # ── its Deletion ──

    @routes.get(_ONE + "/delete")
    def deletion(company: str, name: str) -> DeletionPage:
        """What a Deletion takes along. Deletes nothing."""
        folder = f"{company}/{name}"
        found = read_application(data_dir, folder)
        refuse_if_sent(found)
        standing = letters.look(folder)
        if standing.under_way:
            raise Refused(ANSWER_UNDER_WAY)
        try:
            has_posting = posting_of(data_dir, folder) is not None
        except Malformed:
            # It is there, if unreadable, and goes with the rest.
            has_posting = True
        held = (
            ("The Posting", has_posting),
            ("The Letter", bool(standing.letter) or standing.difference is not None),
            ("The Conversation", bool(standing.messages)),
            ("The notes", bool(found.notes)),
            ("The employer's address", bool(found.address)),
        )
        return DeletionPage(
            folder=folder,
            company=found.company,
            role=found.role,
            goes=[what for what, is_there in held if is_there],
        )

    @routes.post(_ONE + "/delete")
    def delete_application(company: str, name: str) -> Deleted:
        folder = f"{company}/{name}"
        try:
            # Nothing is asked about its Letter while it goes, and nothing goes while an answer
            # comes.
            with letters.held_back(folder):
                return Deleted.model_validate(service.proposals.delete(folder))
        except NotFound:
            # A second tab, or a second press: what was asked for is done already.
            raise NotFound(f"{folder} is gone already: nothing was deleted.") from None

    return routes


def _or_problem[T](read: Callable[[], T]) -> tuple[T | None, str | None]:
    """What was read, or why it could not be."""
    try:
        return read(), None
    except Malformed as malformed:
        return None, str(malformed)


def _served(path: Path, name: str, headers: dict[str, str] | None = None) -> FileResponse:
    return FileResponse(
        path,
        media_type=_MEDIA_TYPES.get(Path(name).suffix.lower(), "application/octet-stream"),
        filename=name,
        headers=headers,
    )


def _letter(standing: Standing) -> LetterAnswer:
    waits: list[list[Any]] | None = standing.difference
    # Everything in a first version is new, so marking it would say nothing.
    first = waits is not None and not standing.letter
    return LetterAnswer(
        letter=standing.letter,
        difference=None
        if waits is None or first
        else [[SpanAnswer.model_validate(span) for span in paragraph] for paragraph in waits],
        first_version=[
            "".join(_MARKDOWN.renderInline(span.text) for span in paragraph) for paragraph in waits
        ]
        if waits is not None and first
        else None,
        revision_waits=waits is not None,
        messages=[_message(each) for each in standing.messages],
        under_way=standing.under_way,
        unanswered=standing.unanswered,
        reason=standing.reason,
        first_version_can_be_asked_for=standing.first_version_can_be_asked_for,
        missing=list(standing.missing),
        read_only=standing.read_only,
        problem=standing.problem,
    )


def _message(message: Message) -> MessageAnswer:
    by_model = message.author is Author.MODEL and not message.note
    return MessageAnswer(
        author=message.author,
        text=message.text,
        html=_MARKDOWN.render(message.text) if by_model else None,
        revision=message.revision,
        note=message.note,
    )
