"""
RAG Ingestion Service
Handles vectorization and indexing of business profile data
"""

import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime
import json
import hashlib

from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.schema import Document
from langchain_google_vertexai import VertexAIEmbeddings
from google.cloud import aiplatform
import structlog

from app.core.config import settings
from app.models.business import BusinessProfile, BrandGuidelines, ProductCatalog
from app.services.vector_store import VectorStoreService

logger = structlog.get_logger()


class RAGIngestionService:
    """Service for ingesting business profile data into RAG system"""

    def __init__(self):
        self.embeddings = VertexAIEmbeddings(
            model_name="textembedding-gecko@003",
            project=settings.GCP_PROJECT_ID,
            location=settings.VERTEX_AI_LOCATION,
        )
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=100,
            length_function=len,
            separators=["\n\n", "\n", ". ", "! ", "? ", " ", ""],
        )
        self.vector_store = VectorStoreService()

    async def ingest_business_profile(
        self,
        business_profile: BusinessProfile,
        force_reindex: bool = False
    ) -> Dict[str, Any]:
        """
        Ingest complete business profile into RAG system

        Args:
            business_profile: BusinessProfile instance with related data
            force_reindex: Force re-vectorization even if already done

        Returns:
            Dictionary with ingestion results and metadata
        """
        try:
            logger.info(
                "Starting RAG ingestion",
                business_id=str(business_profile.id),
                business_name=business_profile.business_name
            )

            # Check if already vectorized and not forcing reindex
            if business_profile.vectorized_at and not force_reindex:
                logger.info("Business profile already vectorized, skipping")
                return {
                    "status": "skipped",
                    "message": "Already vectorized",
                    "vectorized_at": business_profile.vectorized_at,
                }

            # Extract and prepare documents
            documents = await self._prepare_documents(business_profile)

            if not documents:
                logger.warning("No documents to ingest")
                return {
                    "status": "error",
                    "message": "No content to vectorize",
                    "document_count": 0,
                }

            # Generate embeddings and store in vector database
            ingestion_results = await self._ingest_documents(
                documents,
                business_profile.id
            )

            # Update business profile with vectorization metadata
            await self._update_vectorization_metadata(
                business_profile,
                ingestion_results
            )

            logger.info(
                "RAG ingestion completed",
                business_id=str(business_profile.id),
                document_count=len(documents),
                chunk_count=ingestion_results.get("chunk_count", 0)
            )

            return {
                "status": "success",
                "business_id": str(business_profile.id),
                "document_count": len(documents),
                "chunk_count": ingestion_results.get("chunk_count", 0),
                "vectorized_at": datetime.utcnow(),
                "embedding_model": "textembedding-gecko@003",
            }

        except Exception as e:
            logger.error(
                "RAG ingestion failed",
                business_id=str(business_profile.id),
                error=str(e)
            )
            return {
                "status": "error",
                "message": str(e),
                "business_id": str(business_profile.id),
            }

    async def _prepare_documents(
        self, business_profile: BusinessProfile
    ) -> List[Document]:
        """Prepare documents from business profile data"""
        documents = []

        # Business identity document
        business_content = self._create_business_identity_content(business_profile)
        if business_content:
            documents.append(Document(
                page_content=business_content,
                metadata={
                    "business_id": str(business_profile.id),
                    "document_type": "business_identity",
                    "source": "business_profile",
                    "created_at": business_profile.created_at.isoformat(),
                }
            ))

        # Brand guidelines document
        if business_profile.brand_guidelines:
            brand_content = self._create_brand_guidelines_content(
                business_profile.brand_guidelines
            )
            if brand_content:
                documents.append(Document(
                    page_content=brand_content,
                    metadata={
                        "business_id": str(business_profile.id),
                        "document_type": "brand_guidelines",
                        "source": "brand_guidelines",
                        "created_at": business_profile.brand_guidelines.created_at.isoformat(),
                    }
                ))

        # Product catalog documents
        for product in business_profile.product_catalog:
            if product.is_active:
                product_content = self._create_product_content(product)
                if product_content:
                    documents.append(Document(
                        page_content=product_content,
                        metadata={
                            "business_id": str(business_profile.id),
                            "product_id": str(product.id),
                            "document_type": "product_catalog",
                            "source": "product_catalog",
                            "product_name": product.name,
                            "product_category": product.category,
                            "created_at": product.created_at.isoformat(),
                        }
                    ))

        return documents

    def _create_business_identity_content(
        self, business_profile: BusinessProfile
    ) -> str:
        """Create comprehensive business identity content for RAG"""
        content_parts = []

        # Basic business information
        content_parts.append(f"Business Name: {business_profile.business_name}")
        content_parts.append(f"Industry: {business_profile.industry}")

        if business_profile.description:
            content_parts.append(f"Business Description: {business_profile.description}")

        if business_profile.website_url:
            content_parts.append(f"Website: {business_profile.website_url}")

        # Location information
        location_parts = []
        if business_profile.city:
            location_parts.append(business_profile.city)
        if business_profile.state_province:
            location_parts.append(business_profile.state_province)
        if business_profile.country:
            location_parts.append(business_profile.country)

        if location_parts:
            content_parts.append(f"Location: {', '.join(location_parts)}")

        # Target audience
        if business_profile.target_audience:
            content_parts.append(f"Target Audience: {business_profile.target_audience}")

        # Unique selling points
        if business_profile.unique_selling_points:
            content_parts.append(f"Unique Selling Points: {business_profile.unique_selling_points}")

        # Brand voice
        if business_profile.brand_voice:
            content_parts.append(f"Brand Voice: {business_profile.brand_voice}")

        # Competitive landscape
        if business_profile.competitive_landscape:
            content_parts.append(f"Competitive Landscape: {business_profile.competitive_landscape}")

        # Customer insights
        if business_profile.customer_data_summary:
            content_parts.append(f"Customer Insights: {business_profile.customer_data_summary}")

        if business_profile.support_themes:
            content_parts.append(f"Common Support Topics: {business_profile.support_themes}")

        if business_profile.purchase_patterns:
            content_parts.append(f"Purchase Patterns: {business_profile.purchase_patterns}")

        return "\n\n".join(content_parts)

    def _create_brand_guidelines_content(
        self, brand_guidelines: BrandGuidelines
    ) -> str:
        """Create brand guidelines content for RAG"""
        content_parts = []

        # Color palette
        if brand_guidelines.primary_colors:
            colors = []
            for color in brand_guidelines.primary_colors:
                colors.append(f"{color.get('name', 'Unnamed')}: {color.get('hex', 'N/A')}")
            content_parts.append(f"Primary Colors: {', '.join(colors)}")

        if brand_guidelines.secondary_colors:
            colors = []
            for color in brand_guidelines.secondary_colors:
                colors.append(f"{color.get('name', 'Unnamed')}: {color.get('hex', 'N/A')}")
            content_parts.append(f"Secondary Colors: {', '.join(colors)}")

        # Typography
        if brand_guidelines.primary_font:
            content_parts.append(f"Primary Font: {brand_guidelines.primary_font}")

        if brand_guidelines.secondary_font:
            content_parts.append(f"Secondary Font: {brand_guidelines.secondary_font}")

        # Logo guidelines
        if brand_guidelines.logo_usage_rules:
            content_parts.append(f"Logo Usage Rules: {brand_guidelines.logo_usage_rules}")

        # Visual style
        if brand_guidelines.image_style_guide:
            content_parts.append(f"Image Style Guide: {brand_guidelines.image_style_guide}")

        if brand_guidelines.photography_style:
            content_parts.append(f"Photography Style: {brand_guidelines.photography_style}")

        # Brand voice and messaging
        if brand_guidelines.tone_of_voice:
            content_parts.append(f"Tone of Voice: {brand_guidelines.tone_of_voice}")

        if brand_guidelines.messaging_guidelines:
            content_parts.append(f"Messaging Guidelines: {brand_guidelines.messaging_guidelines}")

        # Prohibited terms
        if brand_guidelines.prohibited_terms:
            content_parts.append(f"Prohibited Terms: {', '.join(brand_guidelines.prohibited_terms)}")

        # Compliance requirements
        if brand_guidelines.compliance_requirements:
            content_parts.append(f"Compliance Requirements: {brand_guidelines.compliance_requirements}")

        return "\n\n".join(content_parts)

    def _create_product_content(self, product: ProductCatalog) -> str:
        """Create product catalog content for RAG"""
        content_parts = []

        content_parts.append(f"Product Name: {product.name}")
        content_parts.append(f"Category: {product.category}")
        content_parts.append(f"Description: {product.description}")

        if product.short_description:
            content_parts.append(f"Short Description: {product.short_description}")

        # Pricing information
        if product.base_price:
            content_parts.append(f"Base Price: {product.base_price} {product.currency}")

        if product.pricing_tiers:
            pricing_info = []
            for tier in product.pricing_tiers:
                pricing_info.append(f"{tier.get('name', 'Tier')}: {tier.get('price', 'N/A')}")
            content_parts.append(f"Pricing Tiers: {', '.join(pricing_info)}")

        # Marketing data
        if product.key_benefits:
            content_parts.append(f"Key Benefits: {', '.join(product.key_benefits)}")

        if product.target_demographics:
            content_parts.append(f"Target Demographics: {product.target_demographics}")

        if product.use_cases:
            content_parts.append(f"Use Cases: {', '.join(product.use_cases)}")

        if product.selling_points:
            content_parts.append(f"Selling Points: {product.selling_points}")

        # Content generation data
        if product.keywords:
            content_parts.append(f"Keywords: {', '.join(product.keywords)}")

        if product.hashtags:
            content_parts.append(f"Hashtags: {', '.join(product.hashtags)}")

        if product.content_themes:
            content_parts.append(f"Content Themes: {', '.join(product.content_themes)}")

        return "\n\n".join(content_parts)

    async def _ingest_documents(
        self, documents: List[Document], business_id: str
    ) -> Dict[str, Any]:
        """Ingest documents into vector store"""
        all_chunks = []

        # Split documents into chunks
        for doc in documents:
            chunks = self.text_splitter.split_documents([doc])
            all_chunks.extend(chunks)

        if not all_chunks:
            return {"chunk_count": 0}

        # Generate embeddings
        texts = [chunk.page_content for chunk in all_chunks]
        metadatas = [chunk.metadata for chunk in all_chunks]

        # Add chunk IDs and hashes for deduplication
        for i, metadata in enumerate(metadatas):
            content_hash = hashlib.sha256(texts[i].encode()).hexdigest()
            metadata.update({
                "chunk_id": f"{business_id}_{i}",
                "content_hash": content_hash,
                "ingested_at": datetime.utcnow().isoformat(),
            })

        # Store in vector database
        await self.vector_store.add_documents(
            texts=texts,
            metadatas=metadatas,
            collection_name=f"business_{business_id}"
        )

        return {
            "chunk_count": len(all_chunks),
            "document_count": len(documents),
        }

    async def _update_vectorization_metadata(
        self, business_profile: BusinessProfile, ingestion_results: Dict[str, Any]
    ):
        """Update business profile with vectorization metadata"""
        business_profile.vectorized_at = datetime.utcnow()
        business_profile.embedding_version = "textembedding-gecko@003"

    async def search_business_context(
        self,
        business_id: str,
        query: str,
        k: int = 5,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search business context using RAG

        Args:
            business_id: Business profile ID
            query: Search query
            k: Number of results to return
            filter_metadata: Additional metadata filters

        Returns:
            List of relevant documents with scores
        """
        try:
            # Base filter for business
            base_filter = {"business_id": business_id}
            if filter_metadata:
                base_filter.update(filter_metadata)

            # Perform similarity search
            results = await self.vector_store.similarity_search_with_score(
                query=query,
                k=k,
                filter=base_filter,
                collection_name=f"business_{business_id}"
            )

            return [
                {
                    "content": result["content"],
                    "metadata": result["metadata"],
                    "score": result["score"],
                }
                for result in results
            ]

        except Exception as e:
            logger.error(
                "RAG search failed",
                business_id=business_id,
                query=query,
                error=str(e)
            )
            return []

    async def delete_business_data(self, business_id: str) -> bool:
        """Delete all vectorized data for a business"""
        try:
            await self.vector_store.delete_collection(f"business_{business_id}")
            logger.info("Business RAG data deleted", business_id=business_id)
            return True
        except Exception as e:
            logger.error(
                "Failed to delete business RAG data",
                business_id=business_id,
                error=str(e)
            )
            return False