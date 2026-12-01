"""Foundry voice agent bridge using the project-scoped v1 realtime protocol.

The versioned agent owns instructions, voice, greeting, audio defaults, and tool
declarations. The bridge sends no startup session override, streams audio, and
executes client functions with the shared ToolRegistry. Authentication is Entra only.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote, urlencode, urlsplit, urlunsplit

from voiceagent_core.auth import TokenProvider, build_auth_headers
from voiceagent_core.bridge import RealtimeStyleBridge
from voiceagent_core.metrics import SessionMetrics
from voiceagent_core.profile import AgentProfile
from voiceagent_core.tools import ToolRegistry

VOICE_AGENT_SCOPE = "https://ai.azure.com/.default"
DEFAULT_AGENT_NAME = "voice-agent-demo"


def build_voice_agent_url(endpoint: str, project: str, agent: str, version: str | None = None) -> str:
    parsed = urlsplit(endpoint)
    scheme = {"https": "wss", "http": "ws"}.get(parsed.scheme, parsed.scheme)
    if scheme not in {"ws", "wss"} or not parsed.netloc:
        raise ValueError("VOICE_AGENT_ENDPOINT must be an HTTPS resource URL or a WebSocket URL")
    path = f"/api/projects/{quote(project, safe='')}/agents/{quote(agent, safe='')}/endpoint/protocols/voice"
    query = {"api-version": "v1"}
    if version:
        query["agent_version_override"] = version
    return urlunsplit((scheme, parsed.netloc, path, urlencode(query), ""))


@dataclass(frozen=True)
class VoiceAgentSettings:
    """Environment-backed settings for the Foundry voice agent example."""

    endpoint: str
    project_name: str
    agent_name: str = DEFAULT_AGENT_NAME
    agent_version: str | None = None
    model_label: str = "gpt-realtime-2.1-mini"
    model_type: str = "managed"
    voice_label: str = "en-US-Ava:DragonHDLatestNeural"

    @classmethod
    def from_env(cls) -> "VoiceAgentSettings":
        endpoint = (os.getenv("VOICE_AGENT_ENDPOINT") or "").strip()
        if not endpoint:
            raise ValueError(
                "VOICE_AGENT_ENDPOINT is required, for example https://<foundry-resource>.services.ai.azure.com"
            )
        project = (os.getenv("VOICE_AGENT_PROJECT") or "").strip()
        if not project:
            raise ValueError("VOICE_AGENT_PROJECT (the Foundry project name that holds the agent) is required")
        return cls(
            endpoint=endpoint,
            project_name=project,
            agent_name=(os.getenv("VOICE_AGENT_NAME") or DEFAULT_AGENT_NAME).strip(),
            agent_version=(os.getenv("VOICE_AGENT_VERSION") or "").strip() or None,
            model_label=(os.getenv("VOICE_AGENT_MODEL") or "gpt-realtime-2.1-mini").strip(),
            model_type=(os.getenv("VOICE_AGENT_MODEL_TYPE") or "managed").strip(),
            voice_label=(os.getenv("VOICE_AGENT_VOICE") or "en-US-Ava:DragonHDLatestNeural").strip(),
        )


class VoiceAgentBridge(RealtimeStyleBridge):
    api_name = "Foundry Voice Agent"

    def __init__(
        self,
        profile: AgentProfile,
        tools: ToolRegistry,
        emit,
        metrics: SessionMetrics,
        session_id: str,
        *,
        settings: VoiceAgentSettings | None = None,
        token_provider: TokenProvider | None = None,
    ):
        super().__init__(profile, tools, emit, metrics, session_id)
        self.settings = settings or VoiceAgentSettings.from_env()
        self.token_provider = token_provider or TokenProvider()

    async def build_url(self) -> str:
        return build_voice_agent_url(
            self.settings.endpoint,
            self.settings.project_name,
            self.settings.agent_name,
            self.settings.agent_version,
        )

    async def build_headers(self) -> dict[str, str]:
        return await build_auth_headers(None, VOICE_AGENT_SCOPE, self.token_provider)

    async def send_greeting(self) -> None:
        """The agent speaks its own greeting (agent definition), so the bridge sends nothing."""

        return None

    def build_session_update(self) -> None:
        return None

    def model_label(self) -> str:
        model = self.settings.model_label
        if self.settings.model_type == "self_deployed":
            model += " deployment"
        version = f" v{self.settings.agent_version}" if self.settings.agent_version else ""
        return f"{model} (agent {self.settings.agent_name}{version})"

    def voice_label(self) -> str:
        return self.settings.voice_label
