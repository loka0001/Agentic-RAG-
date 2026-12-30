"""One place that decides whether a language model is available."""

import os

from dotenv import load_dotenv

load_dotenv()


def make_model(temperature: float = 0.0):
    """
    A chat model, or None so the agents fall back to rules.

    OPENAI_API_KEY uses OpenAI; otherwise GITHUB_TOKEN uses GitHub Models.
    """
    if os.getenv("OPENAI_API_KEY"):
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"), temperature=temperature)
    if os.getenv("GITHUB_TOKEN"):
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=os.getenv("GITHUB_MODEL", "gpt-4o"),
            api_key=os.getenv("GITHUB_TOKEN"),
            base_url="https://models.inference.ai.azure.com",
            temperature=temperature,
        )
    return None
