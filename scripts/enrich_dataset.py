"""One-off enrichment: caption every image with gemini-3.5-flash (-> item description)
and embed it with gemini-embedding-2 (-> Dataloop feature set). See README step 1."""
import argparse
import base64
import logging
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import dtlpy as dl
import requests

logger = logging.getLogger('[Enrich Dataset]')
logging.basicConfig(level='INFO')

GEMINI_API_ROOT = "https://generativelanguage.googleapis.com/v1beta"
DESCRIBE_MODEL = "gemini-3.5-flash"
EMBED_MODEL = "gemini-embedding-2"
EMBED_DIMS = 768
FEATURE_SET_NAME = "gemini-description-embeddings"
WORKERS = 6
PROMPT = "Describe this image in 2-3 concise sentences for search indexing. " "Mention the main subjects, actions, setting, colors and any visible text."


def gemini_post(path: str, body: dict, api_key: str) -> dict:
    # 429/503 are expected on free-tier rate limits, not bugs - retry with backoff
    for delay in (0, 5, 20):
        if delay:
            logger.warning(f"Gemini rate limited, retrying in {delay}s")
            time.sleep(delay)
        response = requests.post(
            f"{GEMINI_API_ROOT}/{path}",
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json=body,
            timeout=120,
        )
        if response.status_code not in (429, 503):
            break
    response.raise_for_status()
    return response.json()


def describe_image(image_bytes: bytes, mimetype: str, api_key: str) -> str:
    body = {
        "contents": [
            {
                "parts": [
                    {"inline_data": {"mime_type": mimetype, "data": base64.b64encode(image_bytes).decode()}},
                    {"text": PROMPT},
                ]
            }
        ],
        # captioning needs no reasoning - minimal thinking cuts latency
        "generationConfig": {"thinkingConfig": {"thinkingLevel": "minimal"}},
    }
    result = gemini_post(f"models/{DESCRIBE_MODEL}:generateContent", body, api_key)
    return result["candidates"][0]["content"]["parts"][0]["text"].strip()


def embed_image(image_bytes: bytes, mimetype: str, api_key: str) -> list:
    body = {
        "content": {"parts": [{"inline_data": {"mime_type": mimetype, "data": base64.b64encode(image_bytes).decode()}}]},
        "outputDimensionality": EMBED_DIMS,
    }
    result = gemini_post(f"models/{EMBED_MODEL}:embedContent", body, api_key)
    return result["embedding"]["values"]


def process_item(item: dl.Item, feature_set, embedded_ids: set, api_key: str):
    """Enrich one item; returns (described, embedded, description) increments."""
    has_description = bool(item.description)
    has_vector = item.id in embedded_ids
    if has_description and has_vector:
        return 0, 0, None

    image_bytes = item.download(save_locally=False).getvalue()
    mimetype = item.metadata['system']['mimetype']

    described = embedded = 0
    if not has_description:
        description = describe_image(image_bytes, mimetype, api_key)
        item.description = description
        item.update()
        described = 1
    else:
        description = item.description

    if not has_vector:
        vector = embed_image(image_bytes, mimetype, api_key)
        feature_set.features.create(value=vector, entity=item)
        embedded = 1

    return described, embedded, description


def main(dataset_id: str, api_key: str):
    if dl.token_expired():
        dl.login()

    dataset = dl.datasets.get(dataset_id=dataset_id)
    project = dataset.project

    try:
        feature_set = project.feature_sets.get(feature_set_name=FEATURE_SET_NAME)
    except dl.exceptions.NotFound:
        feature_set = project.feature_sets.create(
            name=FEATURE_SET_NAME,
            size=EMBED_DIMS,
            set_type='embeddings',
            entity_type=dl.FeatureEntityType.ITEM,
        )
        logger.info(f"Created feature set {FEATURE_SET_NAME} ({feature_set.id}, dims={EMBED_DIMS})")
    logger.info(f"Feature set id: {feature_set.id}")

    embedded_ids = {feature.entity_id for feature in feature_set.features.list().all()}

    filters = dl.Filters()
    filters.add(field='metadata.system.mimetype', values='image/*')
    items = list(dataset.items.list(filters=filters).all())
    logger.info(f"{len(items)} image items in dataset {dataset.name}")

    described = embedded = skipped = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(process_item, item, feature_set, embedded_ids, api_key): item for item in items}
        for i, future in enumerate(as_completed(futures), start=1):
            item = futures[future]
            item_described, item_embedded, description = future.result()
            described += item_described
            embedded += item_embedded
            if item_described == 0 and item_embedded == 0:
                skipped += 1
                continue
            logger.info(f"[{i}/{len(items)}] {item.name}: {description[:80]}...")

    logger.info(f"Done: {described} described, {embedded} embedded, {skipped} already complete")
    logger.info(f"Use feature_set_id={feature_set.id} for the Elasticsearch export")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Add Gemini descriptions and embeddings to all images in a dataset')
    parser.add_argument('--dataset_id', required=True, help='Dataloop dataset ID')
    parser.add_argument('--api_key', required=False, help='Gemini API key (default: GEMINI_API_KEY env var)')
    args = parser.parse_args()

    key = args.api_key or os.environ.get('GEMINI_API_KEY')
    if not key:
        print("Error: pass --api_key or set GEMINI_API_KEY")
        sys.exit(1)
    main(dataset_id=args.dataset_id, api_key=key)
