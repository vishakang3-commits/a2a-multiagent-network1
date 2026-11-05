"""
A2A Agent Card Discovery Service.
Discovers and maintains registry of active institution agents over the A2A network
by polling standard /.well-known/agent.json endpoints.
"""

import httpx
from typing import Dict, List, Optional
from common.a2a_models import AgentCard

# Standard known discovery seeds for the cross-bank federation
DEFAULT_REGISTRY_SEEDS = [
    "http://127.0.0.1:8001/.well-known/agent.json",
    "http://127.0.0.1:8002/.well-known/agent.json",
    "http://127.0.0.1:8003/.well-known/agent.json"
]

class A2ADiscoveryRegistry:
    def __init__(self, seed_urls: Optional[List[str]] = None):
        self.seed_urls = seed_urls or DEFAULT_REGISTRY_SEEDS
        self.discovered_agents: Dict[str, AgentCard] = {}

    async def discover_all(self) -> Dict[str, AgentCard]:
        """Polls all seed endpoints to fetch Agent Cards."""
        async with httpx.AsyncClient(timeout=4.0) as client:
            for url in self.seed_urls:
                try:
                    resp = await client.get(url)
                    if resp.status_code == 200:
                        card_data = resp.json()
                        card = AgentCard(**card_data)
                        self.discovered_agents[card.name] = card
                except Exception as e:
                    # Service may be offline or initializing
                    pass
        return self.discovered_agents

    def get_agent_for_skill(self, skill_id: str) -> Optional[AgentCard]:
        """Finds an agent whose Agent Card declares support for the required skill."""
        for card in self.discovered_agents.values():
            for skill in card.skills:
                if skill.id == skill_id:
                    return card
        return None

    def get_all(self) -> List[Dict]:
        return [card.model_dump() for card in self.discovered_agents.values()]
