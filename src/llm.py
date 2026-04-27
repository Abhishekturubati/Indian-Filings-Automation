import os
import sys
import time
from typing import Any, List, Optional
import numpy as np
from dotenv import load_dotenv

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

try:
    import tiktoken
except ImportError:
    tiktoken = None

from chromadb.utils import embedding_functions
from chonkie.embeddings.base import BaseEmbeddings

load_dotenv()

# ---------------------------------------------------------------------------
# DIMENSION NOTE:
#   qwen/qwen3-embedding-8b native max dimension = 4096
#   (MRL-supported: can be 32–4096, but 4096 gives best retrieval quality)
#   openai/text-embedding-3-large native max dimension = 3072
#   Always set dimension to the model's TRUE native max so ChromaDB HNSW
#   index is built with the correct vector size.  A mismatch causes silent
#   cosine-similarity corruption because the stored vectors and query vectors
#   have different lengths.
# ---------------------------------------------------------------------------
QWEN3_8B_DIMENSION = 4096


class ChonkieOpenRouterEmbeddings(BaseEmbeddings):
    """
    OpenRouter embeddings wrapper for Chonkie's SemanticChunker.
    Hardcode `dimension` to the model's native max to avoid a test API
    round-trip on every instantiation.
    """

    def __init__(
        self,
        model: str = "qwen/qwen3-embedding-8b",
        base_url: str = "https://openrouter.ai/api/v1",
        api_key: Optional[str] = None,
        tokenizer: Optional[Any] = None,
        dimension: Optional[int] = QWEN3_8B_DIMENSION,   # ← correct native dim
        **kwargs: Any,
    ):
        super().__init__()

        if OpenAI is None:
            raise ImportError("Please install openai: pip install openai")

        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY")
        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY not found in environment.")

        self.model = model
        self.client = OpenAI(
            base_url=base_url,
            api_key=self.api_key,
            **kwargs,
        )

        if dimension is not None:
            self._dimension = dimension
        else:
            # AUTO-DETECT: makes one test API call to get the true vector length.
            # Only hits this path when dimension=None is explicitly passed.
            try:
                test_embed = self.client.embeddings.create(
                    input=["test"], model=self.model
                )
                self._dimension = len(test_embed.data[0].embedding)
                print(
                    f"✅ OpenRouter '{self.model}' connected. "
                    f"Detected dimension: {self._dimension}"
                )
            except Exception as e:
                raise ValueError(
                    f"Could not connect to OpenRouter with model '{model}'. "
                    f"Check your API key and model ID. Error: {e}"
                )

        if tokenizer is not None:
            self._tokenizer = tokenizer
        elif tiktoken is not None:
            self._tokenizer = tiktoken.get_encoding("cl100k_base")
        else:
            self._tokenizer = None

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed(self, text: str) -> np.ndarray:
        response = self.client.embeddings.create(input=[text], model=self.model)
        return np.array(response.data[0].embedding, dtype=np.float32)

    def embed_batch(self, texts: List[str]) -> List[np.ndarray]:
        """
        Send the full batch to the API in one call with exponential-backoff retry.

        The previous version split texts into sub-chunks of 20 before sending.
        That was intended as an API rate-limit safeguard, but it was interfering
        with SemanticChunker: the chunker passes ALL sentences of the document at
        once so it can compute pairwise similarity across the whole text.
        Splitting into 20-sentence windows meant sentences from different windows
        could never be compared, producing worse chunk boundaries than chunk_size=1024
        alone.  We now send the full list in one API call and let the retry handle
        any transient rate-limit errors.
        """
        if not texts:
            return []

        max_retries = 5
        last_exc    = None

        for attempt in range(max_retries):
            try:
                response    = self.client.embeddings.create(input=texts, model=self.model)
                sorted_data = sorted(response.data, key=lambda x: x.index)
                return [np.array(item.embedding, dtype=np.float32) for item in sorted_data]
            except Exception as e:
                last_exc  = e
                wait_time = 2 ** attempt          # 1 → 2 → 4 → 8 → 16 s
                print(
                    f"⚠️  embed_batch attempt {attempt + 1}/{max_retries} failed. "
                    f"Retrying in {wait_time}s. Error: {e}"
                )
                time.sleep(wait_time)

        print("❌ Max retries reached. Batch embedding failed.")
        raise last_exc

    def count_tokens(self, text: str) -> int:
        if self._tokenizer and hasattr(self._tokenizer, "encode"):
            return len(self._tokenizer.encode(text))
        return len(text.split())

    def count_tokens_batch(self, texts: List[str]) -> List[int]:
        return [self.count_tokens(t) for t in texts]

    def get_tokenizer(self) -> Any:
        return self._tokenizer


# ---------------------------------------------------------------------------
# Singleton used by ChromaDB for both upsert-time and query-time embedding.
# Must use the SAME model and dimension as ChonkieOpenRouterEmbeddings so
# that stored vectors and query vectors live in the same vector space.
# ---------------------------------------------------------------------------
openrouter_ef = embedding_functions.OpenAIEmbeddingFunction(
    api_key    = os.getenv("OPENROUTER_API_KEY"),
    api_base   = "https://openrouter.ai/api/v1",
    model_name = "qwen/qwen3-embedding-8b",
    # OpenAI EF does not expose a 'dimensions' kwarg — it takes the full
    # native output from the model, which for qwen3-embedding-8b is 4096.
)