"""
download_models.py — Download all MedRAG local models.

Downloads:
  1. ncbi/MedCPT-Article-Encoder  → models/medcpt/article/
  2. ncbi/MedCPT-Query-Encoder    → models/medcpt/query/
  3. google/flan-t5-base           → models/llm/

Total download: ~2.4 GB (article ~440 MB, query ~440 MB, flan-t5-base ~990 MB)

Usage:
  cd backend
  python scripts/download_models.py
"""

import os
import sys

# Resolve backend/ as the base directory (script lives in backend/scripts/)
BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def _check_already_downloaded(path: str) -> bool:
    return os.path.isfile(os.path.join(path, "config.json"))


def download_medcpt_article():
    model_id = "ncbi/MedCPT-Article-Encoder"
    target = os.path.join(BACKEND_DIR, "models", "medcpt", "article")
    print(f"\n{'='*60}")
    print(f"=== Downloading {model_id} ===")
    print(f"{'='*60}")
    if _check_already_downloaded(target):
        print(f"Already downloaded: {target}")
        return
    os.makedirs(target, exist_ok=True)
    print(f"Target: {target}")
    from transformers import AutoTokenizer, AutoModel
    print("Downloading tokenizer...")
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    print("Downloading model...")
    model = AutoModel.from_pretrained(model_id)
    print("Saving to local path...")
    tokenizer.save_pretrained(target)
    model.save_pretrained(target)
    print(f"Done: {model_id} saved to {target}")


def download_medcpt_query():
    model_id = "ncbi/MedCPT-Query-Encoder"
    target = os.path.join(BACKEND_DIR, "models", "medcpt", "query")
    print(f"\n{'='*60}")
    print(f"=== Downloading {model_id} ===")
    print(f"{'='*60}")
    if _check_already_downloaded(target):
        print(f"Already downloaded: {target}")
        return
    os.makedirs(target, exist_ok=True)
    print(f"Target: {target}")
    from transformers import AutoTokenizer, AutoModel
    print("Downloading tokenizer...")
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    print("Downloading model...")
    model = AutoModel.from_pretrained(model_id)
    print("Saving to local path...")
    tokenizer.save_pretrained(target)
    model.save_pretrained(target)
    print(f"Done: {model_id} saved to {target}")


def download_flan_t5_base():
    model_id = "google/flan-t5-base"
    target = os.path.join(BACKEND_DIR, "models", "llm")
    print(f"\n{'='*60}")
    print(f"=== Downloading {model_id} ===")
    print(f"{'='*60}")
    if _check_already_downloaded(target):
        print(f"Already downloaded: {target}")
        return
    os.makedirs(target, exist_ok=True)
    print(f"Target: {target}")
    from transformers import AutoTokenizer, T5ForConditionalGeneration
    print("Downloading tokenizer...")
    tokenizer = AutoTokenizer.from_pretrained(model_id)
    print("Downloading model (~990 MB, this may take a few minutes)...")
    model = T5ForConditionalGeneration.from_pretrained(model_id)
    print("Saving to local path...")
    tokenizer.save_pretrained(target)
    model.save_pretrained(target)
    print(f"Done: {model_id} saved to {target}")


def main():
    print("MedRAG Model Downloader")
    print("=" * 60)
    print(f"Backend directory: {BACKEND_DIR}")
    print("Estimated total download: ~2.4 GB")
    print("  - ncbi/MedCPT-Article-Encoder: ~440 MB")
    print("  - ncbi/MedCPT-Query-Encoder:   ~440 MB")
    print("  - google/flan-t5-base:          ~990 MB")

    try:
        download_medcpt_article()
        download_medcpt_query()
        download_flan_t5_base()
    except KeyboardInterrupt:
        print("\nDownload interrupted.")
        sys.exit(1)
    except Exception as exc:
        print(f"\nERROR: {exc}")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("All models downloaded successfully.")
    print("Next steps:")
    print("  1. Start ChromaDB:")
    print("     python -m chromadb.cli.cli run --host localhost --port 8001 --path ./chroma_data")
    print("  2. Start backend:")
    print("     python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload")
    print("  3. Index documents via: POST /api/documents/{id}/index")
    print("=" * 60)


if __name__ == "__main__":
    main()
