"""The proposal list and the Pursue Gate."""

from fastapi import APIRouter

from jobs.proposals import LeftOut, Listing, Proposal
from jobs.records import NotCommitted, Refused
from jobs.web.answers import LeftOutAnswer, ProposalAnswer, ProposalsPage, Ticked, Unreadable
from jobs.web.service import Service


def router(service: Service) -> APIRouter:
    routes = APIRouter(tags=["proposals"])
    proposing = service.proposals

    @routes.get("/proposals")
    def proposals() -> ProposalsPage:
        """The list as it stands, showing nothing new."""
        return _page(proposing.look())

    @routes.post("/proposals/show")
    def show_proposals() -> ProposalsPage:
        """The list for a human to read. What is in it for the first time is marked shown, and
        that is committed: its age-out clock runs from here."""
        return _page(proposing.show())

    @routes.post("/proposals")
    def pursue(ticked: Ticked) -> ProposalsPage:
        refusals: list[str] = []
        for each in ticked.postings:
            source, _, name = each.partition("/")
            try:
                proposing.pursue(source, name)
            except Refused as refusal:
                # The others that were ticked are still pursued.
                refusals.append(str(refusal))
            except NotCommitted as not_committed:
                # What comes after it is left proposed, since its commit would fail as well.
                raise NotCommitted(" ".join([*refusals, str(not_committed)])) from None
        if not ticked.postings:
            refusals.append("Nothing was ticked.")
        if refusals:
            raise Refused(" ".join(refusals))
        return show_proposals()

    @routes.post("/proposals/{source}/{name}/dismiss")
    def dismiss(source: str, name: str) -> ProposalsPage:
        proposing.dismiss(source, name)
        return show_proposals()

    return routes


def _page(listing: Listing) -> ProposalsPage:
    return ProposalsPage(
        proposals=[_proposal(each) for each in listing.proposals],
        left_out=[_left_out(each) for each in listing.left_out],
        held_back=listing.held_back,
        cap=listing.settings.cap,
        problems=[Unreadable(name=each.path, reason=each.reason) for each in listing.problems],
    )


def _proposal(proposal: Proposal) -> ProposalAnswer:
    posting = proposal.posting
    return ProposalAnswer(
        source=proposal.source,
        name=posting.name,
        company=posting.company,
        role=posting.role,
        url=posting.url,
        location=posting.location,
        deadline=posting.deadline,
        pay=posting.pay,
        identifier=posting.identifier,
        posted=posting.posted,
        first_seen=posting.first_seen,
        description=posting.description,
        extract=proposal.extract,
        reason=proposal.reason,
        ages_out=proposal.ages_out,
    )


def _left_out(each: LeftOut) -> LeftOutAnswer:
    return LeftOutAnswer(
        source=each.source,
        name=each.posting.name,
        company=each.posting.company,
        role=each.posting.role,
        url=each.posting.url,
        location=each.posting.location,
        why=each.why,
        reason=each.reason,
    )
