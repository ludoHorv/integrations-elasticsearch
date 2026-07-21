import os
import logging

import dtlpy as dl
from elasticsearch import Elasticsearch, helpers

logger = logging.getLogger('[ElasticsearchExport]')


class ElasticsearchBase(dl.BaseServiceRunner):
    """Pipeline node exporting dataset image embeddings and descriptions to Elasticsearch."""

    def dataloop_to_elasticsearch(self, dataset_id: str, feature_set_id: str, host: str) -> dict:
        """Index every image item's embedding and description from a dataset into an Elasticsearch index named after the dataset."""
        dataset = dl.datasets.get(dataset_id=dataset_id)
        feature_set = dataset.project.feature_sets.get(feature_set_id=feature_set_id)

        # ELASTIC_API_KEY is injected by the dl-elasticsearch-api-key integration; None keeps a security-disabled local ES working
        es = Elasticsearch(host, api_key=os.environ.get('ELASTIC_API_KEY') or None)
        es.info()

        if not es.indices.exists(index=dataset_id):
            es.indices.create(
                index=dataset_id,
                mappings={
                    'properties': {
                        'item_description': {'type': 'text', 'analyzer': 'english'},
                        'embedding': {
                            'type': 'dense_vector',
                            'dims': feature_set.size,
                            'index': True,
                            'similarity': 'cosine',
                        },
                    }
                },
            )
            logger.info(f'created index {dataset_id} with embedding dims={feature_set.size}')

        vectors = {feature.entity_id: feature.value for feature in feature_set.features.list().all()}

        filters = dl.Filters()
        filters.add(field='metadata.system.mimetype', values='image/*')
        actions = []
        total = 0
        skipped = 0
        for item in dataset.items.list(filters=filters).all():
            total += 1
            vector = vectors.get(item.id)
            if vector is None:
                skipped += 1
                continue
            actions.append(
                {
                    '_index': dataset_id,
                    '_id': item.id,
                    # item.id stands in for item_description until the VLM flow writes real descriptions
                    '_source': {'item_description': item.description or item.id, 'embedding': vector},
                }
            )

        exported, _ = helpers.bulk(es, actions)
        if skipped > 0:
            logger.warning(f'{skipped}/{total} image items had no feature vector in feature set {feature_set_id} and were skipped')
        logger.info(f'exported {exported}/{total} items to index {dataset_id} on {host}')
        return {'total_items': total, 'exported': exported, 'skipped_no_vector': skipped, 'index': dataset_id}
