import os

from backend.app.core.config import WORK


def main():
    os.environ.setdefault("HF_HOME", str(WORK / "huggingface"))
    from huggingface_hub import snapshot_download

    path = snapshot_download(
        "intfloat/multilingual-e5-small", local_dir=WORK / "nlp",
        allow_patterns=[
            "config.json", "tokenizer.json", "tokenizer_config.json", "special_tokens_map.json",
            "sentencepiece.bpe.model", "model.safetensors",
        ],
    )
    print(f"Local multilingual E5 model: {path}")


if __name__ == "__main__":
    main()
