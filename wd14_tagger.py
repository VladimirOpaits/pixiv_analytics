"""WD14 Tagger v3 wrapper for extracting both Danbooru tags and dense embeddings."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Union

import huggingface_hub
import numpy as np
import pandas as pd
import timm
import torch
from PIL import Image
from timm.data import create_transform, resolve_model_data_config


DEFAULT_MODEL_ID = "SmilingWolf/wd-swinv2-tagger-v3"


@dataclass
class WD14Result:
    rating: dict[str, float]
    general: dict[str, float]
    character: dict[str, float]
    embedding: np.ndarray  # Dense feature vector before classification head
    all_probs: np.ndarray  # Full vector of probabilities for all ~10,861 tags


def pad_to_square(img: Image.Image) -> Image.Image:
    """Convert to RGB on white background and pad to a square (as expected by WD14)."""
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        canvas = Image.new("RGBA", img.size, (255, 255, 255, 255))
        canvas.alpha_composite(img.convert("RGBA"))
        img = canvas.convert("RGB")
    else:
        img = img.convert("RGB")

    w, h = img.size
    max_dim = max(w, h)
    if w == h:
        return img

    padded = Image.new("RGB", (max_dim, max_dim), (255, 255, 255))
    padded.paste(img, ((max_dim - w) // 2, (max_dim - h) // 2))
    return padded


class WD14Tagger:
    def __init__(
        self,
        model_id: str = DEFAULT_MODEL_ID,
        device: str | None = None,
    ) -> None:
        self.model_id = model_id
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")

        # Download tag metadata
        tags_csv = huggingface_hub.hf_hub_download(
            repo_id=model_id,
            filename="selected_tags.csv",
        )
        self.tags_df = pd.read_csv(tags_csv)
        self.tag_names = self.tags_df["name"].tolist()
        self.rating_indices = np.where(self.tags_df["category"] == 9)[0]
        self.general_indices = np.where(self.tags_df["category"] == 0)[0]
        self.character_indices = np.where(self.tags_df["category"] == 4)[0]

        # Load timm model from Hugging Face Hub
        self.model = timm.create_model(f"hf-hub:{model_id}", pretrained=True)
        self.model.eval().to(self.device)

        data_config = resolve_model_data_config(self.model)
        self.transform = create_transform(**data_config, is_training=False)

    def _preprocess(self, image: Union[str, Path, Image.Image]) -> torch.Tensor:
        if not isinstance(image, Image.Image):
            image = Image.open(image)
        img = pad_to_square(image)
        tensor = self.transform(img)
        # WD14 models expect BGR channel order
        tensor = tensor[[2, 1, 0], :, :]
        return tensor.unsqueeze(0).to(self.device)

    @torch.inference_mode()
    def predict(
        self,
        image: Union[str, Path, Image.Image],
        general_threshold: float = 0.35,
        character_threshold: float = 0.85,
        normalize_embedding: bool = True,
    ) -> WD14Result:
        x = self._preprocess(image)

        feats = self.model.forward_features(x)
        emb = self.model.forward_head(feats, pre_logits=True)
        logits = self.model.forward_head(feats, pre_logits=False)
        probs = torch.sigmoid(logits).squeeze(0).cpu().numpy()

        emb_vec = emb.squeeze(0).cpu().numpy().astype(np.float32)
        if normalize_embedding:
            norm = np.linalg.norm(emb_vec)
            if norm > 0:
                emb_vec = emb_vec / norm

        rating = {
            self.tag_names[i]: float(probs[i])
            for i in self.rating_indices
        }
        general = {
            self.tag_names[i]: float(probs[i])
            for i in self.general_indices
            if probs[i] >= general_threshold
        }
        general = dict(sorted(general.items(), key=lambda kv: kv[1], reverse=True))

        character = {
            self.tag_names[i]: float(probs[i])
            for i in self.character_indices
            if probs[i] >= character_threshold
        }
        character = dict(sorted(character.items(), key=lambda kv: kv[1], reverse=True))

        return WD14Result(
            rating=rating,
            general=general,
            character=character,
            embedding=emb_vec,
            all_probs=probs,
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run WD14 Tagger v3 on an image.")
    parser.add_argument("image", type=Path, help="Path to an image file")
    parser.add_argument("--model", default=DEFAULT_MODEL_ID, help="Hugging Face model ID")
    parser.add_argument("--general-threshold", type=float, default=0.35)
    parser.add_argument("--character-threshold", type=float, default=0.85)
    parser.add_argument("--top-k", type=int, default=30, help="Max general tags to display")
    args = parser.parse_args()

    tagger = WD14Tagger(model_id=args.model)
    res = tagger.predict(
        args.image,
        general_threshold=args.general_threshold,
        character_threshold=args.character_threshold,
    )

    print(f"Model:      {args.model} (device={tagger.device})")
    print(f"Embedding:  shape={res.embedding.shape}, dtype={res.embedding.dtype}, L2-norm={np.linalg.norm(res.embedding):.4f}")
    print(f"All probs:  shape={res.all_probs.shape} (total Danbooru tags)")
    print("\n--- Rating ---")
    for k, v in sorted(res.rating.items(), key=lambda kv: kv[1], reverse=True):
        print(f"  {k:<15} {v:.4f}")

    if res.character:
        print("\n--- Character tags ---")
        for k, v in res.character.items():
            print(f"  {k:<30} {v:.4f}")

    print(f"\n--- General tags (showing top {min(args.top_k, len(res.general))} of {len(res.general)}) ---")
    for k, v in list(res.general.items())[: args.top_k]:
        print(f"  {k:<30} {v:.4f}")


if __name__ == "__main__":
    main()
