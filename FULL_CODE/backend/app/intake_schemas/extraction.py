from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from ..schemas import InputModel

Text = Annotated[str, StringConstraints(max_length=8000)]
Short = Annotated[str, StringConstraints(max_length=2000)]


class SourceInput(InputModel):
    source: Literal["voice", "ocr", "manual"]
    text: Text
    edited: bool = False
    document_date: Annotated[str, StringConstraints(max_length=10)] | None = None


class StructuredInput(InputModel):
    """Already-structured values, e.g. verified returning-patient history items."""
    field: Literal["conditions", "medications", "allergies", "history", "gender", "age", "date_of_birth"]
    value: Annotated[str, StringConstraints(min_length=1, max_length=500)]
    source: Literal["history", "device"]
    note: Annotated[str, StringConstraints(max_length=200)] = ""


class ExtractRequest(InputModel):
    sources: Annotated[list[SourceInput], Field(max_length=6)] = Field(default_factory=list)
    structured: Annotated[list[StructuredInput], Field(max_length=60)] = Field(default_factory=list)
    current: dict[str, Short | None] = Field(default_factory=dict)
    verified: Annotated[list[Annotated[str, StringConstraints(max_length=40)]], Field(max_length=40)] = Field(default_factory=list)


class QuestionRequest(InputModel):
    values: dict = Field(default_factory=dict)
    done: Annotated[list[Annotated[str, StringConstraints(max_length=40)]], Field(max_length=40)] = Field(default_factory=list)
    language: Literal["en", "hi", "te", "auto", "other"] = "en"
