"""
Qdrant Vector Database Integration for Credit Underwriting Policies & Compliance Guidelines.
Uses Qdrant in-memory client to index credit risk guidelines and perform semantic
compliance retrieval for the Consistency Agent.
"""

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from typing import List, Dict, Any
import hashlib
import json

COLLECTION_NAME = "underwriting_credit_policies"

# Standard underwriting policy documents
POLICIES = [
    {
        "id": 1,
        "policy_code": "POL-REV-01",
        "title": "Revenue Match Policy (Bank Statements vs GST Returns)",
        "description": "Calculates if the money coming into Bank Statements matches the sales turnover declared on GST returns and loan application. Any stated revenue exceeding certified GST return sales or bank statement deposits by more than 15% constitutes a critical discrepancy indicating income inflation, requiring immediate loan rejection or escalation.",
        "risk_category": "FRAUD_INFLATION",
        "severity": "CRITICAL"
    },
    {
        "id": 2,
        "policy_code": "POL-REG-02",
        "title": "Identity Match & MSME Udyam Registration Standing Policy",
        "description": "Borrowers must hold an active MSME Udyam Registration certificate in good standing. The legal business name on the MSME certificate must match the registered legal name on the GST portal and the loan application. Entities with suspended or delinquent registrations cannot enter binding loan contracts.",
        "risk_category": "LEGAL_CAPACITY",
        "severity": "CRITICAL"
    },
    {
        "id": 3,
        "policy_code": "POL-CPA-03",
        "title": "Bank Statement Liquidity & Operating Cash Flow Solvency",
        "description": "Commercial loan applicants must demonstrate verified positive operating cash flow across bank statements and clean CPA audit opinions. Inward cheque bounces or cash flow deficits indicate acute liquidity risk requiring manual underwriter mitigation.",
        "risk_category": "DEBT_SERVICE_CAPACITY",
        "severity": "HIGH"
    },
    {
        "id": 4,
        "policy_code": "POL-CNS-04",
        "title": "Digital Security Token & Cryptographic Consent Verification",
        "description": "Strict compliance with applicant data consent. Any external institution refusing verification due to expired or revoked digital consent tokens mandates immediate pause of the underwriting pipeline and applicant re-authorization.",
        "risk_category": "REGULATORY_COMPLIANCE",
        "severity": "HIGH"
    }
]

def _simple_text_embedding(text: str, dim: int = 16) -> List[float]:
    """
    Deterministic normalized embedding generator for lightweight in-memory Qdrant testing
    without requiring heavy 1GB Torch model downloads.
    """
    vec = [0.0] * dim
    for i, word in enumerate(text.lower().split()):
        h = int(hashlib.md5(word.encode()).hexdigest(), 16)
        vec[i % dim] += (h % 1000) / 1000.0
    # Normalize
    norm = sum(x**2 for x in vec) ** 0.5 or 1.0
    return [round(x / norm, 4) for x in vec]

class UnderwritingPolicyStore:
    def __init__(self):
        self.client = QdrantClient(":memory:")
        self._init_collection()

    def _init_collection(self):
        dim = 16
        if self.client.collection_exists(COLLECTION_NAME):
            self.client.delete_collection(COLLECTION_NAME)
        self.client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=dim, distance=Distance.COSINE)
        )
        points = []
        for policy in POLICIES:
            text = f"{policy['title']} {policy['description']} {policy['risk_category']}"
            vector = _simple_text_embedding(text, dim)
            points.append(
                PointStruct(
                    id=policy["id"],
                    vector=vector,
                    payload=policy
                )
            )
        self.client.upsert(collection_name=COLLECTION_NAME, points=points)

    def search_applicable_policy(self, query: str, limit: int = 2) -> List[Dict[str, Any]]:
        dim = 16
        query_vector = _simple_text_embedding(query, dim)
        results = self.client.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector,
            limit=limit
        ).points
        return [hit.payload for hit in results]
