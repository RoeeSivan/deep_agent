"""The structure of outline.json. Every slide type has its own fields."""

import ast
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
OutputKind = Literal["measured", "illustration"]
Role = Literal["cover", "goals", "architecture", "comparison", "choice", "skill", "process", "checks", "summary", "sources"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SlideBase(Strict):
    id: Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_-]*$")]
    title: Text
    level: int = Field(ge=0, le=4, description="1-4 for the abstraction levels, 0 for general slides")
    topic: Text = Field(description="Short Hebrew label shown above the title")
    role: Role | None = Field(default=None, description="Purpose of a general (level 0) slide")
    notes: Text = Field(description="Hebrew speaker notes, about 20-60 words")
    source_ids: list[Text] = Field(min_length=1)


class TitleSlide(SlideBase):
    type: Literal["title"]
    subtitle: Text


class ExplainSlide(SlideBase):
    type: Literal["explain"]
    bullets: list[Text] = Field(min_length=2, max_length=5)
    api: list[Text] = Field(default=[], max_length=6, description="API names, shown left to right")


class CodeSlide(SlideBase):
    type: Literal["code"]
    code: Annotated[str, StringConstraints(min_length=1)]
    code_origin: Literal["course_adapted", "new_example"]
    depends_on: list[Text] = Field(description="Ids of earlier slides whose code this code needs; may be empty")
    given: list[Text] = Field(default=[], max_length=6, description="Names used here but defined or imported off the slide")
    input: Text
    expected_output: Text
    output_kind: OutputKind
    explanation: list[Text] = Field(min_length=1, max_length=3)

    @field_validator("code")
    @classmethod
    def code_parses(cls, value: str) -> str:
        try:
            ast.parse(value)
        except SyntaxError as error:
            raise ValueError(f"Python syntax error on line {error.lineno}: {error.msg}") from error
        return value.strip("\n")


class ResultSlide(SlideBase):
    type: Literal["result"]
    output: Text
    output_kind: OutputKind
    limitation: Text
    use_case: Text
    saved: Text = Field(description="What this level saves the developer")
    developer_owns: Text = Field(description="What is still the developer's responsibility")


class TableSlide(SlideBase):
    type: Literal["table"]
    headers: list[Text] = Field(min_length=2, max_length=5, description="First header is the rightmost column")
    rows: list[list[Text]] = Field(min_length=2, max_length=7)

    @model_validator(mode="after")
    def rows_match_headers(self):
        if any(len(row) != len(self.headers) for row in self.rows):
            raise ValueError("every row must have the same number of cells as headers")
        return self


class Node(Strict):
    label: Text
    caption: Text


class DiagramSlide(SlideBase):
    type: Literal["diagram"]
    kind: Literal["flow", "stack"] = Field(description="flow: right to left steps; stack: layers, first is the bottom")
    nodes: list[Node] = Field(min_length=3, max_length=5)
    loop_label: Text | None = Field(default=None, description="flow only: text on an arrow back from the last node")
    loop_to: int = Field(default=0, ge=0, description="flow only: index of the node the loop arrow returns to")
    takeaway: Text

    @model_validator(mode="after")
    def loop_target_exists(self):
        if self.loop_label and (self.kind != "flow" or self.loop_to >= len(self.nodes) - 1):
            raise ValueError("a loop needs kind=flow and loop_to pointing to a node before the last one")
        return self


class SourcesSlide(SlideBase):
    """Lists the sources named in source_ids; titles and URLs come from sources.json."""

    type: Literal["sources"]


Slide = Annotated[
    TitleSlide | ExplainSlide | CodeSlide | ResultSlide | TableSlide | DiagramSlide | SourcesSlide,
    Field(discriminator="type"),
]


class Outline(Strict):
    title: Text
    language: Literal["he"]
    scenario: Text
    slides: list[Slide] = Field(min_length=1)

    @model_validator(mode="after")
    def ids_and_dependencies(self):
        earlier: set[str] = set()
        for slide in self.slides:
            if slide.id in earlier:
                raise ValueError(f"duplicate slide id: {slide.id}")
            if isinstance(slide, CodeSlide):
                unknown = set(slide.depends_on) - earlier
                if unknown:
                    raise ValueError(f"{slide.id} depends on slides that do not come before it: {sorted(unknown)}")
            earlier.add(slide.id)
        return self
