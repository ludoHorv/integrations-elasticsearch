# Elasticsearch Image Search Demo

**Use case:** you have a Dataloop dataset full of images and want to find them by describing what's in them — "red truck", "people at a table", "construction site at night" — without anyone ever tagging them.

This demo enriches the dataset once with Gemini, exports the result to Elasticsearch, and gives you a search panel right in the dataset browser with three search flavors to compare:

| Mode | What it searches | Good at |
|---|---|---|
| **Match** | AI-generated captions (BM25 full-text, typo-tolerant, stemmed) | Literal words: "excavator", "blue jacket" |
| **Embedding** | The images themselves (cross-modal kNN over image vectors) | Meaning: "vehicle" finds trucks the caption called "pickup" |
| **Hybrid (RRF)** | Both, fused by reciprocal rank fusion | Best overall — consensus wins |

## Walkthrough

### What you need

- A Dataloop project with an image dataset
- An Elasticsearch cluster (Elastic Cloud works out of the box)
- A Gemini API key

### Step 1 — Enrich the dataset (one-off, local)

Every image gets a **caption** (`gemini-3.5-flash`, written to the item description) and a 768-dim **image embedding** (`gemini-embedding-2`, stored in a Dataloop feature set):

```bash
export GEMINI_API_KEY=your-key        # PowerShell: $env:GEMINI_API_KEY="your-key"
python scripts/enrich_dataset.py --dataset_id <DATASET_ID>
```

Runs 6 items in parallel, retries rate limits, and is idempotent — re-run anytime, finished items are skipped. At the end it prints the `feature_set_id` for step 2. You can spot-check the result in the platform: items now have descriptions.

### Step 2 — Export to Elasticsearch (pipeline node)

Install the export app, then drop the **Export to Elasticsearch** node into a pipeline:

```bash
python nodes/export/install.py --project_id <PROJECT_ID>
```

Give the node three inputs: `dataset_id`, `feature_set_id` (from step 1), and your ES `host`; the api key comes from the Elasticsearch integration (`ELASTIC_API_KEY`). The node creates the index automatically — English-analyzed captions + cosine `dense_vector`s, one document per image, `_id` = item id — and returns a summary (`exported`, `skipped_no_vector`). Re-runs are idempotent upserts. Details: [nodes/export/README.md](nodes/export/README.md).

### Step 3 — Search

Open your dataset in the Dataloop console → **Elasticsearch Demo** tab. Type a query, pick a mode, hit Search — the top hits appear as a thumbnail grid.

Things to try:
- A word you know appears in captions → **Match** nails it.
- A concept the captions phrase differently ("automobile", "meal") → **Embedding** finds it anyway; that's the shared text↔image vector space at work.
- A typo → Match still works (fuzziness), and **Hybrid** ranks items both methods agree on first.

## Repo map

- `scripts/enrich_dataset.py` — step 1 CLI
- `nodes/export/` — step 2: self-contained pipeline-node app ([README](nodes/export/README.md))
- `src/` + `scripts/app.py` — the search panel (Vue) and its FastAPI backend (`POST /api/search`)
- `dataloop.json` — panel app manifest (integrations: `ELASTIC_API_KEY`, `DL_GOOGLE_API_KEY`)

Want to run or modify the panel locally? See [DEVELOPER.md](DEVELOPER.md).
