"""Download sentence-transformers/all-MiniLM-L6-v2 once (about 90 MB) so CareerGuide can run fully offline afterwards.

    python download_model.py

The model is saved to ./models/all-MiniLM-L6-v2, which embeddings.py uses automatically before trying the internet.
To use a copy somewhere else set CAREERGUIDE_MODEL_DIR; to forbid any network access set CAREERGUIDE_OFFLINE=1.
"""
import config

try:
    from sentence_transformers import SentenceTransformer
except ImportError:
    raise SystemExit("Install it first:  pip install sentence-transformers")

model = SentenceTransformer(config.CONFIG["model_name"])
model.save(config.CONFIG["model_dir"])
dim = model.get_sentence_embedding_dimension()
print(f"Saved to {config.CONFIG['model_dir']} ({dim}-dimensional embeddings). You can now work offline.")
