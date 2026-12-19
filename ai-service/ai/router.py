from typing import Callable

from fastapi import APIRouter, Depends, File, Form, UploadFile

from .config import MAX_PDF_BYTES
from .errors import AIError
from .llm import LLMProvider, get_provider
from .topics import TopicsResponse, extract_topics

router = APIRouter(prefix="/ai", tags=["ai"])


def provider_factory() -> Callable[[], LLMProvider]:
    """Returns a function that creates the provider; it is called only after the PDF has
    been checked. Tests override this dependency with a fake provider."""
    return get_provider


@router.post("/topics", response_model=TopicsResponse, response_model_by_alias=True)
def post_topics(
    file: UploadFile = File(...),
    subject_name: str | None = Form(default=None, alias="subjectName", max_length=100),
    make_provider: Callable[[], LLMProvider] = Depends(provider_factory),
) -> TopicsResponse:
    data = file.file.read(MAX_PDF_BYTES + 1)
    if len(data) > MAX_PDF_BYTES:
        raise AIError(413, "FILE_TOO_LARGE", "The PDF is larger than 10 MB.")
    if not data:
        raise AIError(400, "INVALID_FILE", "The uploaded file is empty.")
    return extract_topics(data, subject_name, make_provider)
