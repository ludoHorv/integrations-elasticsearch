import logging
import os
from typing import List, Literal

import requests
from elasticsearch import Elasticsearch
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path
from fastapi.staticfiles import StaticFiles

logger = logging.getLogger('[Elasticsearch Demo]')
logging.basicConfig(level='INFO')


class SearchRequest(BaseModel):
    query: str
    mode: Literal['match', 'embedding', 'hybrid']
    dataset_id: str


class SearchResponse(BaseModel):
    item_ids: List[str]


app = FastAPI()

ALLOWED_ORIGINS = os.environ.get("CORS_ALLOWED_ORIGINS", "https://console.dataloop.ai,https://gate.dataloop.ai").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

# hardcoded demo credentials - move to env vars / integration before any real deployment
ES_HOST = "https://9730c39dec7d4d9eb15e93be13c36f88.us-central1.gcp.cloud.es.io:443"
ES_API_KEY = os.getenv("ELASTIC_API_KEY")
GEMINI_API_KEY = os.getenv("DL_GOOGLE_API_KEY")
SIZE = 12

es = Elasticsearch(ES_HOST, api_key=ES_API_KEY)


def embed_query(text: str) -> list:
    """Embed search text with gemini-embedding-2 - same vector space as the indexed image embeddings"""
    response = requests.post(
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-2:embedContent",
        headers={"x-goog-api-key": GEMINI_API_KEY, "Content-Type": "application/json"},
        json={"content": {"parts": [{"text": text}]}, "outputDimensionality": 768},
        timeout=30,
    )
    response.raise_for_status()
    return response.json()["embedding"]["values"]


@app.post("/api/search")
async def search(request: SearchRequest) -> SearchResponse:
    """Search dataset images"""
    logger.info(f"Search in dataset {request.dataset_id}: mode={request.mode}, query={request.query!r}")

    # index is named after the dataset; ES _id == Dataloop item id (see nodes/export)
    match_query = {"match": {"item_description": {"query": request.query, "fuzziness": "AUTO"}}}
    knn = None
    if request.mode in ('embedding', 'hybrid'):
        knn = {"field": "embedding", "query_vector": embed_query(request.query), "k": SIZE, "num_candidates": 200}

    if request.mode == 'match':
        result = es.search(index=request.dataset_id, query=match_query, size=SIZE, source=False)
    elif request.mode == 'embedding':
        result = es.search(index=request.dataset_id, knn=knn, size=SIZE, source=False)
    else:
        result = es.search(
            index=request.dataset_id,
            retriever={
                "rrf": {
                    "retrievers": [
                        {"standard": {"query": match_query}},
                        {"knn": knn},
                    ],
                    "rank_window_size": SIZE,
                }
            },
            size=SIZE,
            source=False,
        )

    item_ids = [hit["_id"] for hit in result["hits"]["hits"]]

    logger.info(f"Returning {len(item_ids)} items")
    return SearchResponse(item_ids=item_ids)


# Get the project root directory (parent of scripts directory)
project_root = Path(__file__).parent.parent
panels_dir = project_root / "panels" / "elasticsearch_integration"

app.mount("/elasticsearch_integration", StaticFiles(directory=str(panels_dir), html=True), name='elasticsearch_integration')
