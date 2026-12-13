"""Configure a real SDK request deadline for LangChain Google embeddings."""

import os


def google_embeddings(model):
    from google.genai import Client
    from google.genai.types import HttpOptions, HttpRetryOptions
    from langchain_google_genai import GoogleGenerativeAIEmbeddings
    from pydantic import SecretStr

    key = os.environ["GOOGLE_API_KEY"]
    embeddings = GoogleGenerativeAIEmbeddings(
        model=model, api_key=SecretStr(key), vertexai=False
    )
    # The pinned LangChain adapter exposes request_options but does not forward
    # them here. Configure the SDK itself; ingestion owns retries and pacing.
    embeddings.client.close()
    embeddings.client = Client(
        api_key=key,
        http_options=HttpOptions(
            timeout=20_000, retry_options=HttpRetryOptions(attempts=1)
        ),
    )
    return embeddings
