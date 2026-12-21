"""The engine as the web layer is handed it."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from jobs.clock import Clock
from jobs.commits import Committer
from jobs.fetching import Network
from jobs.letters import Letters
from jobs.models import Model
from jobs.polling import Poller
from jobs.printing import Printer
from jobs.proposals import Proposals
from jobs.registrations import Registrations


@dataclass(frozen=True)
class Service:
    data_dir: Path
    clock: Clock
    network: Network
    committer: Committer
    model: Model
    printer: Printer | None
    sleep: Callable[[float], None]
    poller: Poller
    proposals: Proposals
    registrations: Registrations
    letters: Letters
