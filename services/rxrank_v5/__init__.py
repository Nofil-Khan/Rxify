"""Isolated RxRank V5 package for candidate retrieval, reranking, and inventory bridging."""

from services.rxrank_v5.adapters import CdciCatalogAdapter, PostgresCatalogAdapter
from services.rxrank_v5.domain import BridgeResolution, CatalogEntry, CatalogMode, CatalogSource, RankedCandidate
from services.rxrank_v5.inventory_bridge import ConservativeInventoryBridge
from services.rxrank_v5.retriever import UnifiedRxRankRetriever
from services.rxrank_v5.service import RxRankV5Service, default_rxrank_v5_service

__all__ = [
    "BridgeResolution",
    "CatalogEntry",
    "CatalogMode",
    "CatalogSource",
    "CdciCatalogAdapter",
    "ConservativeInventoryBridge",
    "PostgresCatalogAdapter",
    "RankedCandidate",
    "RxRankV5Service",
    "UnifiedRxRankRetriever",
    "default_rxrank_v5_service",
]
