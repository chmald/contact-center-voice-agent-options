# Foundry voice agent example

> Core Foundry realtime voice agents are generally available on the project `v1` route. Review the [GA and preview feature list](https://learn.microsoft.com/en-us/azure/foundry/agents/overview#general-availability-and-preview-features) separately. This non-production demo leaves conversation storage off by default.

This example runs the same browser UI, bridge, tools, RAG, and phone adapters against a Foundry voice-based prompt agent (`kind: voice`, `sub_protocol: realtime`). Instructions, greeting, audio defaults and functions are saved as versions rather than sent for every new session.

Architecture: browser or phone → FastAPI bridge on Azure Container Apps → Foundry project `v1` voice endpoint → managed `gpt-realtime-2.1-mini` by default, or an eligible existing deployment.

## What is different from the Voice Live example

| | Voice Live example | This example |
|---|---|---|
| Connection | `.../voice-live/realtime?api-version=2026-07-15&model=<model>` | `.../api/projects/<project>/agents/<agent>/endpoint/protocols/voice?api-version=v1`; no preview header |
| Instructions, tools, voice, greeting, audio pipeline | Sent by the bridge (`session.update` + greeting `response.create`) | Saved on a **versioned agent**. The bridge waits for `session.created` and sends no startup override or greeting. |
| Where the agent lives | The application owns the configuration | Foundry project (`accounts/projects`); optional audio and transcript persistence with explicit opt-in |
| Auth | Entra ID (API key allowed locally) | Entra ID only |
| Model / quota | Managed model, per-resource Voice Live limits | Managed or `self_deployed`; Voice Live limits apply, plus deployment quota for self-deployed |
| Tools and RAG | Shared `ToolRegistry` incl. `search_knowledge_base` | Same functions, declared on the agent and executed client-side by the shared bridge |
| Phone | Shared ACS / Twilio adapters | Same shared adapters (Foundry's native Twilio/Teams binding is intentionally not used, to keep all three aligned) |

## Deploy

Tenant-explicit auth first (see the root README). Standalone:

```powershell
az login --tenant <TENANT_ID>
az account set --subscription <SUBSCRIPTION_ID>
az account show --query "{tenant:tenantId, subscription:id}" -o table
azd auth login --tenant-id <TENANT_ID>
cd examples\foundry-voice-agent
azd env new <name>
azd env set AZURE_TENANT_ID <TENANT_ID>
azd env set AZURE_SUBSCRIPTION_ID <SUBSCRIPTION_ID>
azd env set AZURE_LOCATION centralus
# azd env set AZURE_APP_LOCATION eastus2   # when Container Apps is constrained in AZURE_LOCATION
azd up
```

`azd up` provisions the Foundry resource + project, then the `postprovision` hook runs `scripts\create-voice-agent.py`, which creates a new agent version from `config\agent-profile.json` (installing `scripts\requirements-agent.txt` if needed). The deploying user gets the Foundry User role for that step.

Shared single-endpoint mode (same Foundry resource and project as the platform):

```powershell
./scripts/use-shared-platform.ps1 -Example foundry-voice-agent -PlatformEnv <platform-env> -Telephony acs,twilio [-AppLocation eastus2]
cd examples\foundry-voice-agent
azd up
```

To reuse the model, wire the shared platform first. Then set `VOICE_AGENT_MODEL_TYPE` to `self_deployed` and `VOICE_AGENT_MODEL` to the compatible deployment name before `azd up`. See the [migration playbook](../../docs/11-migrate-from-realtime.md#3-move-to-a-foundry-voice-agent).

After editing `config\agent-profile.json`, rerun `azd hooks run postprovision` (or the creation script) to publish a new version. New calls resolve the agent by name unless `VOICE_AGENT_VERSION` pins a tested version. If tool definitions change, deploy a bridge with matching tool handlers.

## Configuration

| Setting | Default | Notes |
|---|---|---|
| `VOICE_AGENT_ENDPOINT` | provisioned | `https://<foundry>.services.ai.azure.com` |
| `VOICE_AGENT_PROJECT` | provisioned | Foundry project name holding the agent |
| `VOICE_AGENT_PROJECT_ENDPOINT` | provisioned | Used by the agent-creation hook |
| `VOICE_AGENT_NAME` | `voice-agent-demo` | Agent name |
| `VOICE_AGENT_VERSION` | empty (resolve by name) | Pin via `agent_version_override` |
| `VOICE_AGENT_MODEL` | `gpt-realtime-2.1-mini` | Managed model or existing deployment name |
| `VOICE_AGENT_MODEL_TYPE` | `managed` | `self_deployed` reuses a compatible model deployment in the project's Foundry resource |
| `VOICE_AGENT_STORE` | `false` | Hook only; set `true` to retain conversation audio and text |
| `VOICE_AGENT_VOICE` | `en-US-Ava:DragonHDLatestNeural` | Stored on the agent |

All common settings (`AZURE_LOCATION`, `AZURE_APP_LOCATION`, `MAX_CONCURRENT_SESSIONS`, telephony, search) are in [docs\09-environment-variables.md](../../docs/09-environment-variables.md).

### Session configuration errors

Do not copy an old Voice Live `session.update` or a preview feature header into the `v1` connection. Check the project's agent name and version, that the app identity has access, and that the definition uses realtime PCM16 mono at 24 kHz. See [troubleshooting](../../docs/05-troubleshooting.md#foundry-voice-agent-session-contract) for the diagnostic probe.

## Optional: knowledge base and phone channels

Browser-only by default. To add the synthetic Azure AI Search knowledge base or phone channels (Asterisk over WSS, Twilio, ACS),
see [03 — Optional add-ons](../../docs/03-deployment.md#optional-add-ons-knowledge-base-and-phone-channels). Asterisk in three commands:

```powershell
../../scripts/enable-telephony.ps1 -Example foundry-voice-agent -Providers asterisk   # generates the secrets
azd up
../../scripts/enable-telephony.ps1 -Example foundry-voice-agent -WriteAsteriskConfig  # writes .azure/<env>/asterisk/*.conf
```

## Tear down

```powershell
azd down --purge
```

*Last updated: 2026-12-01*
