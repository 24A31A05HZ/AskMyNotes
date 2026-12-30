"""HuggingFace all-MiniLM-L6-v2 embeddings via ChromaDB's lightweight ONNX runtime."""

from functools import lru_cache
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2


@lru_cache(maxsize=1)
def get_embedding_function() -> ONNXMiniLM_L6_V2:
    """Return a cached all-MiniLM-L6-v2 ONNX embedding function.

    Using ONNXMiniLM_L6_V2 runs HuggingFace's all-MiniLM-L6-v2 locally on CPU
    without requiring PyTorch, keeping memory usage compatible with 512MB free hosts.
    """
    return ONNXMiniLM_L6_V2()
