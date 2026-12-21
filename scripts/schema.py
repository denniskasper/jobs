"""Print the API's schema, from which the browser's client is generated (`npm run client` in
`frontend/`). Nothing is served and no store is read: the schema is known from the code alone."""

import json
from datetime import UTC, datetime
from pathlib import Path

from jobs.fetching import HttpNetwork
from jobs.models import ClaudeCli
from jobs.web import create_app


class _NoCommits:
    def commit(self, message: str, paths: object) -> None:
        raise AssertionError("the schema commits nothing")

    def not_pushed(self) -> str | None:
        return None


def schema() -> str:
    app = create_app(
        data_dir=Path("nowhere"),
        clock=lambda: datetime.now(UTC),
        network=HttpNetwork(),
        committer=_NoCommits(),
        model=ClaudeCli("none"),
    )
    described = app.openapi()
    # The version is the service's, and a release changes nothing in the client.
    described["info"]["version"] = "0"
    return json.dumps(described, indent=2) + "\n"


if __name__ == "__main__":
    print(schema(), end="")
