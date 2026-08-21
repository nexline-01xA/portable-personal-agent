"""Base interface every connector implements.

A connector is the boundary between the agent's tool layer and one
external system (Gmail, Google Calendar, the local filesystem, GitHub,
...). The agent never talks to an external API directly — it only ever
calls tools that a registered Connector exposes, so every connector's
authentication, capabilities, and health can be reasoned about the same
way regardless of what it wraps.

Real connectors (Gmail, Calendar, Drive, filesystem, GitHub, ...) are
implemented starting Phase 5 of the build plan. This module defines the
contract they implement, and the tool registry they plug into arrives in
Phase 2. Nothing in this file is wired into the running API yet.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum


class ConnectorHealth(str, Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNAUTHENTICATED = "unauthenticated"
    UNREACHABLE = "unreachable"


@dataclass
class ToolDefinition:
    """Describes one action a connector exposes to the tool registry."""

    name: str
    description: str
    permission_level: int  # 0=read, 1=low-risk write, 2=important, 3=sensitive
    input_schema: dict
    output_schema: dict


@dataclass
class ConnectorMetadata:
    name: str
    display_name: str
    description: str
    tools: list[ToolDefinition] = field(default_factory=list)


class Connector(ABC):
    """Contract every connector (Gmail, Drive, filesystem, GitHub, ...) implements."""

    metadata: ConnectorMetadata

    @abstractmethod
    async def authenticate(self, account_id: str) -> None:
        """Complete or refresh authentication for a specific connected account."""

    @abstractmethod
    async def health_check(self, account_id: str) -> ConnectorHealth:
        """Report whether this connector's account is usable right now."""

    @abstractmethod
    def list_capabilities(self) -> list[ToolDefinition]:
        """Return the tools this connector exposes to the registry."""

    @abstractmethod
    async def execute(self, tool_name: str, params: dict, account_id: str) -> dict:
        """Run one tool call. Raises on failure — never returns a fabricated success."""
