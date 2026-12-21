"""The shared Documents."""

from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile

from jobs.applications import add_shared
from jobs.documents import list_shared
from jobs.records import Malformed
from jobs.web.answers import DocumentsPage, SharedDocumentAnswer
from jobs.web.service import Service


def router(service: Service) -> APIRouter:
    routes = APIRouter(tags=["documents"])

    @routes.get("/documents")
    def documents() -> DocumentsPage:
        try:
            shared, problem = list_shared(service.data_dir), None
        except Malformed as malformed:
            shared, problem = [], str(malformed)
        return DocumentsPage(
            documents=[SharedDocumentAnswer.model_validate(each) for each in shared],
            problem=problem,
        )

    @routes.post("/documents")
    def add_document(
        file: Annotated[UploadFile | None, File()] = None, name: Annotated[str, Form()] = ""
    ) -> DocumentsPage:
        content, filename = read_upload(file)
        add_shared(
            service.data_dir, service.committer, name=name.strip() or filename, content=content
        )
        return documents()

    return routes


def read_upload(file: UploadFile | None) -> tuple[bytes, str]:
    """What was uploaded and under which name, both empty when nothing was."""
    return (file.file.read(), file.filename or "") if file is not None else (b"", "")
