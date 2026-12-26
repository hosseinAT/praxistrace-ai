"""Optional explicit download. Runtime model loaders are offline only."""

import argparse
import hashlib
from pathlib import Path

MODELS = {
    "minilm": (
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        "e8f8c211226b894fcb81acc59f3b34ba3efd5f42",
        "eaa086f0ffee582aeb45b36e34cdd1fe2d6de2bef61f8a559a1bbc9bd955917b",
        [
            "1_Pooling/config.json",
            "sentence_bert_config.json",
            "config_sentence_transformers.json",
            "sentencepiece.bpe.model",
            "special_tokens_map.json",
            "modules.json",
        ],
    ),
    "qwen": (
        "Qwen/Qwen2.5-0.5B-Instruct",
        "7ae557604adf67be50417f59c2c2f167def9a775",
        "fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe",
        ["generation_config.json", "merges.txt", "vocab.json"],
    ),
}


def verify(directory: Path, key: str) -> None:
    with (directory / "model.safetensors").open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != MODELS[key][2]:
            raise RuntimeError(f"Unexpected weight digest in {key}. Do not use this download.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=Path, default=Path("models"))
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    for key, (repo, revision, _, extras) in MODELS.items():
        dest = args.target / key
        if not args.verify_only:
            from huggingface_hub import snapshot_download

            files = [
                "model.safetensors",
                "config.json",
                "tokenizer.json",
                "tokenizer_config.json",
                *extras,
            ]
            snapshot_download(
                repo_id=repo, revision=revision, local_dir=dest, allow_patterns=files, token=False
            )
        verify(dest, key)
        print(f"Verified {key}.")


if __name__ == "__main__":
    main()
