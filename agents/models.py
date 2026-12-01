"""The language models the pipeline uses, behind one small interface so tests can swap in fakes."""

from dataclasses import dataclass
from typing import Any

from langchain_core.runnables import Runnable


@dataclass
class Models:
    writer: Any  # Claude: research (with tools), fact sheet, writing, storyboard
    checker: Any  # Gemini: checks claims
    fallback_checker: Any  # Claude: checks claims if Gemini fails
    vision: Any  # Claude: looks at rendered frames


def make_models(settings) -> Models:
    # Imported here so tests don't need the provider packages configured
    from langchain_anthropic import ChatAnthropic
    from langchain_google_genai import ChatGoogleGenerativeAI

    # No temperature: current Claude models only accept the default (decision 20)
    return Models(
        writer=ChatAnthropic(model=settings.writer_model, max_tokens=8000),
        checker=ChatGoogleGenerativeAI(model=settings.checker_model),
        fallback_checker=ChatAnthropic(model=settings.fallback_checker_model, max_tokens=8000),
        vision=ChatAnthropic(model=settings.vision_model, max_tokens=4000),
    )


def structured(model, schema) -> Runnable:
    """A model that answers with an instance of `schema` (a Pydantic model).

    Claude models always think, and with thinking on a tool call can't be forced,
    so for Claude we use its built-in structured outputs, which guarantee the schema.
    """
    from langchain_anthropic import ChatAnthropic

    if isinstance(model, ChatAnthropic):
        return model.with_structured_output(schema, method="json_schema")
    return model.with_structured_output(schema)


def checker_with_fallback(models: Models, schema) -> Runnable:
    """The checker, falling back to the other provider's model if it fails."""
    return structured(models.checker, schema).with_fallbacks([structured(models.fallback_checker, schema)])
