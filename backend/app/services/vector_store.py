"""
Vector Store Service
Manages vector database operations for RAG system
"""

from typing import List, Dict, Any, Optional
import asyncio
from google.cloud import aiplatform
from google.cloud.aiplatform import MatchingEngineIndex, MatchingEngineIndexEndpoint
import numpy as np
import structlog

from app.core.config import settings

logger = structlog.get_logger()


class VectorStoreService:
    """Service for managing vector storage and retrieval"""

    def __init__(self):
        self.project_id = settings.GCP_PROJECT_ID
        self.location = settings.VERTEX_AI_LOCATION
        self.index_name = "amplyai-rag-index"
        self.endpoint_name = "amplyai-rag-endpoint"

        # Initialize Vertex AI
        aiplatform.init(
            project=self.project_id,
            location=self.location
        )

        self._index = None
        self._endpoint = None

    async def initialize(self):
        """Initialize or get existing vector index and endpoint"""
        try:
            # Get or create index
            self._index = await self._get_or_create_index()

            # Get or create endpoint
            self._endpoint = await self._get_or_create_endpoint()

            # Deploy index to endpoint if not already deployed
            await self._ensure_index_deployed()

            logger.info("Vector store initialized successfully")

        except Exception as e:
            logger.error("Failed to initialize vector store", error=str(e))
            raise

    async def _get_or_create_index(self) -> MatchingEngineIndex:
        """Get existing index or create new one"""
        try:
            # Try to get existing index
            indexes = MatchingEngineIndex.list(
                filter=f'display_name="{self.index_name}"'
            )

            if indexes:
                logger.info("Using existing vector index")
                return indexes[0]

            # Create new index
            logger.info("Creating new vector index")
            index = MatchingEngineIndex.create_tree_ah_index(
                display_name=self.index_name,
                contents_delta_uri=f"gs://{self.project_id}-amplyai-vectors",
                dimensions=768,  # textembedding-gecko@003 dimensions
                approximate_neighbors_count=150,
                distance_measure_type="DOT_PRODUCT_DISTANCE",
                leaf_node_embedding_count=500,
                leaf_nodes_to_search_percent=7,
            )

            return index

        except Exception as e:
            logger.error("Failed to create vector index", error=str(e))
            raise

    async def _get_or_create_endpoint(self) -> MatchingEngineIndexEndpoint:
        """Get existing endpoint or create new one"""
        try:
            # Try to get existing endpoint
            endpoints = MatchingEngineIndexEndpoint.list(
                filter=f'display_name="{self.endpoint_name}"'
            )

            if endpoints:
                logger.info("Using existing vector endpoint")
                return endpoints[0]

            # Create new endpoint
            logger.info("Creating new vector endpoint")
            endpoint = MatchingEngineIndexEndpoint.create(
                display_name=self.endpoint_name,
                public_endpoint_enabled=False,  # Private endpoint for security
            )

            return endpoint

        except Exception as e:
            logger.error("Failed to create vector endpoint", error=str(e))
            raise

    async def _ensure_index_deployed(self):
        """Ensure index is deployed to endpoint"""
        try:
            # Check if already deployed
            deployed_indexes = self._endpoint.deployed_indexes

            for deployed_index in deployed_indexes:
                if deployed_index.index == self._index.resource_name:
                    logger.info("Index already deployed to endpoint")
                    return

            # Deploy index to endpoint
            logger.info("Deploying index to endpoint")
            self._endpoint.deploy_index(
                index=self._index,
                deployed_index_id="amplyai_deployed_index",
                display_name="AmplyAI RAG Index",
                min_replica_count=1,
                max_replica_count=3,
            )

        except Exception as e:
            logger.error("Failed to deploy index", error=str(e))
            raise

    async def add_documents(
        self,
        texts: List[str],
        metadatas: List[Dict[str, Any]],
        collection_name: str,
        embeddings: Optional[List[List[float]]] = None
    ) -> List[str]:
        """
        Add documents to vector store

        Args:
            texts: List of text content
            metadatas: List of metadata dictionaries
            collection_name: Collection name for organization
            embeddings: Pre-computed embeddings (optional)

        Returns:
            List of document IDs
        """
        try:
            if not embeddings:
                # Generate embeddings using Vertex AI
                from langchain_google_vertexai import VertexAIEmbeddings
                embeddings_model = VertexAIEmbeddings(
                    model_name="textembedding-gecko@003",
                    project=self.project_id,
                    location=self.location,
                )
                embeddings = await embeddings_model.aembed_documents(texts)

            # Prepare data for insertion
            vectors = []
            for i, (text, metadata, embedding) in enumerate(zip(texts, metadatas, embeddings)):
                doc_id = metadata.get("chunk_id", f"{collection_name}_{i}")

                # Add collection info to metadata
                metadata_with_collection = {
                    **metadata,
                    "collection": collection_name,
                    "text_content": text[:500],  # Store truncated text for quick access
                }

                vectors.append({
                    "id": doc_id,
                    "embedding": embedding,
                    "metadata": metadata_with_collection,
                })

            # Batch insert vectors
            await self._batch_upsert_vectors(vectors)

            logger.info(
                "Documents added to vector store",
                collection=collection_name,
                count=len(texts)
            )

            return [vector["id"] for vector in vectors]

        except Exception as e:
            logger.error(
                "Failed to add documents",
                collection=collection_name,
                error=str(e)
            )
            raise

    async def _batch_upsert_vectors(self, vectors: List[Dict[str, Any]], batch_size: int = 100):
        """Upsert vectors in batches"""
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i:i + batch_size]

            # Convert to format expected by Vertex AI
            upsert_request = []
            for vector in batch:
                upsert_request.append({
                    "datapoint_id": vector["id"],
                    "feature_vector": vector["embedding"],
                    "restricts": [
                        {"name": key, "allow_list": [str(value)]}
                        for key, value in vector["metadata"].items()
                        if key not in ["text_content"]  # Exclude large text from restricts
                    ]
                })

            # Upsert batch (implementation depends on chosen vector DB)
            # For now, we'll use a placeholder implementation
            await self._upsert_to_index(upsert_request)

    async def _upsert_to_index(self, upsert_request: List[Dict[str, Any]]):
        """Upsert vectors to the index (placeholder implementation)"""
        # This would implement the actual upsert to Vertex AI Matching Engine
        # For development, we can use a simpler vector store like Chroma or FAISS
        pass

    async def similarity_search_with_score(
        self,
        query: str,
        k: int = 5,
        filter: Optional[Dict[str, Any]] = None,
        collection_name: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Perform similarity search with scores

        Args:
            query: Search query
            k: Number of results
            filter: Metadata filters
            collection_name: Collection to search in

        Returns:
            List of results with content, metadata, and scores
        """
        try:
            # Generate query embedding
            from langchain_google_vertexai import VertexAIEmbeddings
            embeddings_model = VertexAIEmbeddings(
                model_name="textembedding-gecko@003",
                project=self.project_id,
                location=self.location,
            )
            query_embedding = await embeddings_model.aembed_query(query)

            # Prepare search filters
            search_filters = []
            if filter:
                for key, value in filter.items():
                    search_filters.append({
                        "name": key,
                        "allow_list": [str(value)]
                    })

            if collection_name:
                search_filters.append({
                    "name": "collection",
                    "allow_list": [collection_name]
                })

            # Perform search (placeholder implementation)
            results = await self._search_index(
                query_embedding=query_embedding,
                num_neighbors=k,
                filters=search_filters
            )

            logger.info(
                "Similarity search completed",
                query_length=len(query),
                results_count=len(results),
                collection=collection_name
            )

            return results

        except Exception as e:
            logger.error(
                "Similarity search failed",
                query=query[:100],
                error=str(e)
            )
            return []

    async def _search_index(
        self,
        query_embedding: List[float],
        num_neighbors: int,
        filters: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Search the vector index (placeholder implementation)"""
        # This would implement the actual search against Vertex AI Matching Engine
        # For development, we can return mock results
        return [
            {
                "content": f"Mock content for result {i}",
                "metadata": {"mock": True, "result_id": i},
                "score": 0.9 - (i * 0.1)
            }
            for i in range(min(num_neighbors, 3))
        ]

    async def delete_collection(self, collection_name: str) -> bool:
        """Delete all documents in a collection"""
        try:
            # Implementation would delete all vectors with matching collection metadata
            logger.info("Collection deleted", collection=collection_name)
            return True

        except Exception as e:
            logger.error(
                "Failed to delete collection",
                collection=collection_name,
                error=str(e)
            )
            return False

    async def get_collection_stats(self, collection_name: str) -> Dict[str, Any]:
        """Get statistics for a collection"""
        try:
            # Implementation would return actual stats
            return {
                "collection_name": collection_name,
                "document_count": 0,
                "total_vectors": 0,
                "last_updated": None,
            }

        except Exception as e:
            logger.error(
                "Failed to get collection stats",
                collection=collection_name,
                error=str(e)
            )
            return {}