"""Sources, what is kept for them, and the Registrations they come from."""

from fastapi import APIRouter

from jobs.polling import health_of, last_poll
from jobs.postings import list_postings
from jobs.registrations import Registration
from jobs.sources import (
    Problem,
    Source,
    list_sources,
    read_source,
    rederive,
    save_source,
    set_enabled,
)
from jobs.sources import accept as accept_rederivation
from jobs.web.answers import (
    AcceptedRederivation,
    Enabled,
    HealthAnswer,
    KeptPostingRow,
    NewSource,
    PollAnswer,
    ProvenanceAnswer,
    RederivationAnswer,
    RegistrationAnswer,
    Seen,
    SourceDetails,
    SourcePage,
    SourceRow,
    SourcesPage,
    Text,
    Unreadable,
)
from jobs.web.service import Service


def router(service: Service) -> APIRouter:
    routes = APIRouter(tags=["sources"])
    data_dir, committer = service.data_dir, service.committer
    registrations = service.registrations

    @routes.get("/sources")
    def sources() -> SourcesPage:
        listing = list_sources(data_dir)
        return SourcesPage(
            sources=[_row(each) for each in listing.sources],
            problems=[Unreadable.model_validate(each) for each in listing.problems],
            registrations=[_registration(each) for each in registrations.look()],
        )

    def _row(source: Source) -> SourceRow:
        poll = last_poll(data_dir, source.name)
        health = health_of(source, poll)
        return SourceRow(
            name=source.name,
            title=source.title,
            enabled=source.enabled,
            not_pollable=source.not_pollable,
            hops=len(source.config.hops),
            strategy=source.config.strategy,
            keeps=[
                each.rule or f"{each.field} matching {each.pattern}"
                for each in source.config.filters
            ],
            health=HealthAnswer.model_validate(health) if health else None,
            poll=PollAnswer.model_validate(poll) if poll else None,
        )

    @routes.post("/sources")
    def register_source(entered: NewSource) -> SourcesPage:
        """Only taken on here: the URL is explored in the background."""
        registrations.hand_in(url=entered.url, label=entered.label, rule=entered.rule)
        return sources()

    @routes.post("/poll")
    def poll_all() -> SourcesPage:
        service.poller.poll_all()
        return sources()

    @routes.post("/registrations/seen", status_code=204)
    def registrations_seen(seen: Seen) -> None:
        """The user has been shown how these stand, as they stood when they were asked for."""
        registrations.seen(
            [each for each in registrations.look() if each.identifier in seen.identifiers]
        )

    @routes.post("/registrations/{identifier}/clear")
    def clear_registration(identifier: int) -> SourcesPage:
        registrations.clear(identifier)
        return sources()

    @routes.get("/sources/{name}")
    def source(name: str) -> SourcePage:
        found, text = read_source(data_dir, name)
        poll, kept = last_poll(data_dir, name), list_postings(data_dir, name)
        readable = None if isinstance(found, Problem) else found
        health = health_of(readable, poll) if readable else None
        today = service.clock().date()
        return SourcePage(
            name=name,
            text=text,
            source=_details(readable) if readable else None,
            problem=found.reason if isinstance(found, Problem) else None,
            health=HealthAnswer.model_validate(health) if health else None,
            poll=PollAnswer.model_validate(poll) if poll else None,
            postings=[
                KeptPostingRow(
                    name=each.name,
                    company=each.company,
                    role=each.role,
                    location=each.location,
                    url=each.url,
                    deadline=each.deadline,
                    expired=each.expired(today),
                    first_seen=each.first_seen,
                    last_seen=each.last_seen,
                    rejected=each.rejected,
                )
                for each in kept.postings
            ],
            posting_problems=[
                Unreadable(name=f"postings/{name}/{each.name}.yaml", reason=each.reason)
                for each in kept.problems
            ],
        )

    @routes.post("/sources/{name}")
    def save_source_text(name: str, written: Text) -> SourcePage:
        save_source(data_dir, committer, name, written.text)
        return source(name)

    @routes.post("/sources/{name}/enabled")
    def set_source_enabled(name: str, wanted: Enabled) -> SourcePage:
        set_enabled(data_dir, committer, name, enabled=wanted.enabled)
        return source(name)

    @routes.post("/sources/{name}/poll")
    def poll_source(name: str) -> SourcePage:
        service.poller.poll(name)
        return source(name)

    @routes.post("/sources/{name}/rederive")
    def rederive_source(name: str) -> RederivationAnswer:
        """Shown and not kept: nothing is written until the difference is accepted."""
        return RederivationAnswer.model_validate(
            rederive(
                data_dir,
                service.network,
                service.model,
                name,
                now=service.clock(),
                sleep=service.sleep,
            )
        )

    @routes.post("/sources/{name}/rederive/accept")
    def accept_rederived(name: str, accepted: AcceptedRederivation) -> SourcePage:
        accept_rederivation(
            data_dir, committer, name, proposed=accepted.proposed, base=accepted.base
        )
        return source(name)

    return routes


def _details(source: Source) -> SourceDetails:
    return SourceDetails(
        title=source.title,
        url=source.url,
        enabled=source.enabled,
        not_pollable=source.not_pollable,
        contacts=list(source.contacts),
        provenance=ProvenanceAnswer(
            derived=source.provenance.derived,
            model=source.provenance.model,
            config_schema=source.provenance.schema,
        ),
    )


def _registration(registration: Registration) -> RegistrationAnswer:
    under_way = registration.under_way_for is not None
    return RegistrationAnswer(
        identifier=registration.identifier,
        title=registration.title,
        url=registration.url,
        label=registration.label,
        rule=registration.rule,
        state=registration.state,
        ended=registration.ended,
        ahead=registration.ahead,
        under_way_for=registration.under_way_for_in_words if under_way else None,
        source=registration.source,
        said=registration.reason or registration.note,
        to_be_cleared=registration.to_be_cleared,
    )
