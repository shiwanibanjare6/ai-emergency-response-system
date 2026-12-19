"""
Tests for the RAG pipeline.

They use an in-memory ChromaDB client and a tiny bag-of-words embedding
instead of the real MiniLM model, so they run offline and in milliseconds.
"""

import hashlib
import math
import re
import uuid
from unittest.mock import patch

import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from django.test import SimpleTestCase

from apps.ai_engine import rag, services


class BagOfWordsEmbedding(EmbeddingFunction[Documents]):
    """Deterministic stand-in for MiniLM: hashes each word into one of 512 dimensions."""

    DIM = 512
    STOPWORDS = {"with", "from", "that", "this", "they", "them", "their", "have", "into", "only", "when", "your", "until", "there"}

    def __init__(self) -> None:
        pass

    def __call__(self, input: Documents) -> Embeddings:
        vectors = []
        for text in input:
            vec = [0.0] * self.DIM
            # words of 4+ letters only, so "the", "and", "with" don't dominate
            for word in re.findall(r"[a-z]{4,}", text.lower()):
                if word in self.STOPWORDS:
                    continue
                vec[int(hashlib.md5(word.encode()).hexdigest(), 16) % self.DIM] += 1.0
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vectors.append([v / norm for v in vec])
        return vectors

    @staticmethod
    def name() -> str:
        return "bag_of_words_test"

    def get_config(self) -> dict:
        return {}

    @staticmethod
    def build_from_config(config: dict) -> "BagOfWordsEmbedding":
        return BagOfWordsEmbedding()


def make_collection():
    client = chromadb.EphemeralClient()
    # unique name per test so collections never leak between tests
    collection = client.get_or_create_collection(
        name=f"test_{uuid.uuid4().hex[:8]}",
        embedding_function=BagOfWordsEmbedding(),
        metadata={"hnsw:space": "cosine"},
    )
    rag.build_index(collection)
    return collection


class ProtocolLoadingTests(SimpleTestCase):
    def test_every_protocol_has_title_responder_and_actions(self):
        protocols = rag.load_protocols()
        self.assertEqual(len(protocols), 14)
        for p in protocols:
            self.assertTrue(p["title"])
            self.assertIn(p["responder"], {"ambulance", "fire", "police"})
            self.assertGreaterEqual(len(rag.immediate_actions(p["text"])), 3, p["id"])

    def test_immediate_actions_strips_numbering(self):
        text = "# X\n\n## Immediate actions\n1. Call 112.\n2. Stay calm.\n\n## Do not\n- Panic"
        self.assertEqual(rag.immediate_actions(text), ["Call 112.", "Stay calm."])


class RetrievalTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.collection = make_collection()

    def top(self, query):
        return rag.retrieve_protocols(query, collection=self.collection, max_distance=2.0)[0]["id"]

    def test_index_is_idempotent(self):
        rag.build_index(self.collection)
        self.assertEqual(self.collection.count(), 14)

    def test_retrieves_matching_protocol(self):
        self.assertEqual(self.top("strong gas smell from the LPG cylinder in the kitchen"), "gas_leak")
        self.assertEqual(self.top("my father has chest pain and is sweating a lot"), "heart_attack")
        self.assertEqual(self.top("robbery and theft, a man with a knife attacked me"), "assault_robbery")

    def test_distance_threshold_drops_irrelevant_matches(self):
        results = rag.retrieve_protocols("quarterly revenue spreadsheet", collection=self.collection, max_distance=0.5)
        self.assertEqual(results, [])

    def test_empty_query_returns_nothing(self):
        self.assertEqual(rag.retrieve_protocols("   ", collection=self.collection), [])


class GuidanceTests(SimpleTestCase):
    PROTOCOLS = [
        {"id": "burns", "title": "Burns and Scalds", "distance": 0.21,
         "text": "# Burns\n\n## Immediate actions\n1. Cool the burn for 20 minutes.\n2. Cover loosely.\n"},
    ]

    def test_hallucinated_protocol_ids_are_dropped(self):
        result = services.attach_protocol_guidance(
            {"immediate_actions": ["Cool the burn"], "protocol_ids_used": ["burns", "made_up_protocol"]},
            self.PROTOCOLS,
        )
        self.assertEqual([s["id"] for s in result["protocol_sources"]], ["burns"])
        self.assertNotIn("protocol_ids_used", result)

    def test_rule_engine_path_still_gets_grounded_actions(self):
        result = services.attach_protocol_guidance({"severity": "medium"}, self.PROTOCOLS)
        self.assertEqual(result["immediate_actions"], ["Cool the burn for 20 minutes.", "Cover loosely."])
        self.assertEqual(result["protocol_sources"][0]["title"], "Burns and Scalds")

    def test_no_protocols_means_no_actions(self):
        result = services.attach_protocol_guidance({"severity": "low"}, [])
        self.assertEqual(result["immediate_actions"], [])
        self.assertEqual(result["protocol_sources"], [])

    def test_full_analysis_without_gemini_uses_rules_and_rag(self):
        with patch.object(services, "_get_genai", return_value=None), \
             patch.object(services, "retrieve_protocols", return_value=self.PROTOCOLS):
            result = services.analyze_emergency_report("hot water spilled, my hand is burnt")

        self.assertEqual(result["analysis_engine"], "rules")
        self.assertEqual(result["protocol_sources"][0]["id"], "burns")
        self.assertTrue(result["immediate_actions"])
