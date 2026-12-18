"""MiniLM sentence embeddings with caching and graceful degradation.

Pretrained model: sentence-transformers/all-MiniLM-L6-v2 (22M parameters, 384-dimensional vectors).
It is loaded lazily, once per process, and runs fully locally after the first download.

If the library or the model files are missing (for example offline on first run) the service marks itself
unavailable, remembers why, and every caller falls back to its non-semantic logic. Nothing raises into the UI.
"""
import hashlib
import os
import threading
from pathlib import Path
import numpy as np
import config


class SemanticUnavailable(RuntimeError):
    """Raised by encode()/corpus() when MiniLM cannot be used."""


class EmbeddingService:
    MAX_MEMORY_TEXTS = 4096

    def __init__(self, encoder=None, model_id=None, cache_dir=None):
        """encoder: optional callable(list[str]) -> 2-D array. It exists so tests can replace the model with a small
        deterministic stand-in; the application itself always uses the real MiniLM."""
        self._encoder = encoder
        self.model_id = model_id or (getattr(encoder, "name", "custom-encoder") if encoder else config.CONFIG["model_name"])
        self.cache_dir = Path(cache_dir or config.CONFIG["cache_dir"])
        self._lock = threading.RLock()
        self._attempted = encoder is not None
        self._model = None
        self._reason = None
        self.dim = None
        self._mem = {}
        self._corpora = {}
        self.stats = {"texts_encoded": 0, "memory_hits": 0, "corpus_memory_hits": 0, "corpus_disk_hits": 0, "corpus_computed": 0}

    # ------------------------------------------------------------ loading
    def _load(self):
        with self._lock:
            if self._attempted:
                return self.available_now
            self._attempted = True
            cfg = config.CONFIG
            if cfg["offline"]:
                os.environ["HF_HUB_OFFLINE"] = "1"
                os.environ["TRANSFORMERS_OFFLINE"] = "1"
            os.environ.setdefault("HF_HUB_ETAG_TIMEOUT", "10")      # fail fast instead of hanging offline
            os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "30")
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError:
                self._reason = "sentence-transformers is not installed (pip install sentence-transformers)."
                return False
            except Exception as exc:  # broken torch install etc.
                self._reason = f"sentence-transformers could not be imported ({type(exc).__name__}: {exc})."
                return False
            local = Path(cfg["model_dir"])
            source = str(local) if (local / "config.json").exists() else cfg["model_name"]
            try:
                self._model = SentenceTransformer(source)
                self.dim = int(self._model.get_sentence_embedding_dimension())
            except Exception as exc:
                self._model = None
                self._reason = (f"MiniLM could not be loaded ({type(exc).__name__}). Connect to the internet once, "
                                "or run `python download_model.py`, then restart the app.")
                return False
            if self.dim != cfg["embedding_dim"]:
                self._reason = f"Unexpected embedding size {self.dim} (expected {cfg['embedding_dim']})."
                self._model = None
                return False
            return True

    @property
    def available_now(self):
        return self._encoder is not None or self._model is not None

    @property
    def available(self):
        return self._load()

    @property
    def attempted(self):
        return self._attempted

    def retry(self):
        """Forget a failed load so the next call tries again (e.g. after downloading the model)."""
        with self._lock:
            if self._encoder is None and self._model is None:
                self._attempted, self._reason = False, None

    def warmup(self):
        return self._load()

    def status(self):
        return {"available": self.available_now, "attempted": self._attempted, "reason": self._reason,
                "model": self.model_id, "dim": self.dim, "offline": config.CONFIG["offline"], **self.stats}

    # ------------------------------------------------------------ encoding
    def _raw(self, texts):
        try:
            if self._encoder is not None:
                arr = np.asarray(self._encoder(list(texts)), dtype=float)
            else:
                arr = np.asarray(self._model.encode(list(texts), normalize_embeddings=True, show_progress_bar=False,
                                                    convert_to_numpy=True), dtype=float)
        except Exception as exc:
            self._model, self._encoder = None, None
            self._reason = f"Encoding failed ({type(exc).__name__}: {exc})."
            raise SemanticUnavailable(self._reason) from exc
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        arr = arr / np.where(norms == 0, 1, norms)  # L2-normalise so cosine similarity == dot product
        self.dim = arr.shape[1]
        return arr

    def encode(self, texts):
        """Return an (n, 384) array of unit vectors. Texts seen before are served from memory."""
        if not self._load():
            raise SemanticUnavailable(self._reason)
        texts = [str(t) for t in texts]
        if not texts:
            return np.zeros((0, self.dim or config.CONFIG["embedding_dim"]))
        unique = list(dict.fromkeys(texts))
        todo = [t for t in unique if t not in self._mem]
        self.stats["memory_hits"] += len(unique) - len(todo)
        if todo:
            for t, v in zip(todo, self._raw(todo)):
                self._mem[t] = v
            self.stats["texts_encoded"] += len(todo)
        out = np.vstack([self._mem[t] for t in texts])
        if len(self._mem) > self.MAX_MEMORY_TEXTS:  # keep memory bounded: drop the oldest half
            for k in list(self._mem)[: len(self._mem) // 2]:
                del self._mem[k]
        return out

    def corpus(self, name, texts):
        """Embeddings for a fixed list of texts (skills, careers). Cached in memory and on disk, and recomputed
        automatically if the texts or the model change (the cache key hashes both)."""
        texts = [str(t) for t in texts]
        sig = hashlib.sha256((self.model_id + "\x00" + "\x00".join(texts)).encode("utf-8")).hexdigest()[:16]
        key = f"{name}_{sig}"
        if key in self._corpora:
            self.stats["corpus_memory_hits"] += 1
            return self._corpora[key]
        if not self._load():
            raise SemanticUnavailable(self._reason)
        path = self.cache_dir / f"{key}.npy"
        matrix = None
        try:
            if path.exists():
                loaded = np.load(path)
                if loaded.shape[0] == len(texts):
                    matrix = loaded
                    self.dim = loaded.shape[1]
                    self.stats["corpus_disk_hits"] += 1
        except Exception:
            matrix = None  # corrupt cache file: recompute
        if matrix is None:
            matrix = self.encode(texts)
            self.stats["corpus_computed"] += 1
            try:
                self.cache_dir.mkdir(parents=True, exist_ok=True)
                for old in self.cache_dir.glob(f"{name}_*.npy"):
                    old.unlink()
                np.save(path, matrix)
            except OSError:
                pass  # read-only folder: the in-memory cache still works
        self._corpora[key] = matrix
        return matrix


_SERVICE = None
_LOCK = threading.Lock()


def get_service():
    global _SERVICE
    with _LOCK:
        if _SERVICE is None:
            _SERVICE = EmbeddingService()
        return _SERVICE


def set_service(service):
    """Replace the shared service (used by tests); pass None to reset to a fresh real one."""
    global _SERVICE
    with _LOCK:
        _SERVICE = service
