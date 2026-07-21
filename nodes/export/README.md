# Export to Elasticsearch — Dataloop Pipeline Node

Indexes a dataset's image items into an Elasticsearch index: one document per image with the item's description (`item_description`, English-analyzed text) and its feature vector (`embedding`, `dense_vector` with cosine similarity, dims taken from the feature set). The index is named after the dataset id and `_id` = Dataloop item id, so re-runs are idempotent upserts.

## Inputs

| name | type | description |
|---|---|---|
| `dataset_id` | String | Dataset to export (also used as the index name) |
| `feature_set_id` | String | Dataloop feature set holding the embeddings |
| `host` | String | Elasticsearch URL, e.g. `https://<cluster>.es.io:443` |

Output: Json `summary` — `{total_items, exported, skipped_no_vector, index}`. Items without a vector in the feature set are skipped and counted.

## Authentication

The ES api key comes from the Elasticsearch key-value integration declared on the module in `dataloop.json`, surfaced to the service as the `ELASTIC_API_KEY` env var (set it when installing the app). Without it, only unsecured local-dev clusters work.

## Install

```bash
python nodes/export/install.py --project_id <PROJECT_ID>
```

Publishes this folder as its own DPK (`elasticsearch-integration`) and installs/updates the app in the project. The node then appears in the pipeline composer under the **Elasticsearch** category.
