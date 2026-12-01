[README](../README.md) › [docs index](./00-reproduce-this-demo.md) › 06 Comparison

# Voice agent comparison: Realtime, Voice Live and Foundry

<p>
<img src="./assets/icons/speech.svg" width="40" alt="Azure AI Voice Live"/>&nbsp;
<img src="./assets/icons/azure-openai.svg" width="40" alt="Azure OpenAI GPT Realtime"/>&nbsp;
<img src="./assets/icons/foundry-agent-service.svg" width="40" alt="Foundry Agent Service"/>&nbsp;
<img src="./assets/icons/foundry-models.svg" width="40" alt="Foundry Models"/>&nbsp;
<img src="./assets/icons/container-apps.svg" width="40" alt="Azure Container Apps"/>&nbsp;
<img src="./assets/icons/managed-identity.svg" width="40" alt="Managed identity"/>
</p>

![version](./assets/badges/version.svg) ![GA](./assets/badges/ga.svg) ![Public preview](./assets/badges/public-preview.svg) ![Static only](./assets/badges/static-only.svg)

**Bottom line:** the three core voice paths are generally available. Choose by what you want to own: the realtime model deployment, the app's speech and session configuration, or a versioned Foundry voice-agent definition.

This comparison is for architects selecting a voice stack and teams migrating an existing Azure OpenAI Realtime app. The examples share one browser UI, FastAPI core, tools, audio format and measurement harness, but run as separate apps. Use the [migration playbook](./11-migrate-from-realtime.md) for field mappings, a scripted call and cutover checks.

## At a glance

| | Question | One-line answer |
|---|---|---|
| <img src="./assets/icons/speech.svg" width="24" alt=""/> | **Who manages the model?** | Realtime: you, through a model deployment. Voice Live: managed model by default. Foundry: managed or compatible self-deployed model. |
| <img src="./assets/icons/monitor.svg" width="24" alt=""/> | **What limits capacity?** | Realtime: model and deployment quota. Voice Live and Foundry voice agents: Voice Live resource/session limits; self-deployed model quota also applies. |
| <img src="./assets/icons/code.svg" width="24" alt=""/> | **What changes in code?** | Change the upstream connection and session setup; keep the browser, app audio format and function handlers ([code changes](#what-changes-in-the-code)). |
| <img src="./assets/icons/foundry-agent-service.svg" width="24" alt=""/> | **What is generally available?** | ![GA](./assets/badges/ga.svg) Foundry's core realtime voice-agent operations use `v1`. Other capabilities have [separate release stages](https://learn.microsoft.com/en-us/azure/foundry/agents/overview#general-availability-and-preview-features). |

[![Voice Live API vs GPT Realtime API: side-by-side comparison with a recommendation](./assets/voice-live-vs-realtime-comparison.png)](./assets/voice-live-vs-realtime-comparison.png)

<sub>Editable source: [`assets/voice-live-vs-realtime-comparison.drawio`](./assets/voice-live-vs-realtime-comparison.drawio) - regenerate with `python scripts/export_diagrams.py docs/assets`.</sub>

> [!IMPORTANT]
> Voice Live does not remove capacity planning. Per-call p90 TPM x concurrency must still fit the resource limits (or a support increase), just as Realtime must fit deployment quota. See [Capacity & quota implications](#capacity--quota-implications-for-a-contact-center).

## Which should I use?

| Requirement | Azure OpenAI Realtime | Voice Live API (model mode) | Foundry voice agent |
|---|---|---|---|
| Configuration ownership | App owns deployment selection, prompts, tools and session settings. | App owns prompts, tools and session settings; service manages the default model. | Project owns the versioned prompt, greeting, audio defaults and tool declarations. The app still executes client functions. |
| Model ownership | Customer-deployed realtime model. | Service-managed by default; direct BYOM is a separate configuration. | Service-managed or `self_deployed` on an eligible deployment in the Foundry resource. |
| Audio | OpenAI voice set; semantic/server VAD and near/far-field noise reduction. | Azure or OpenAI voices; Azure VAD, echo cancellation, noise suppression and built-in transcription options depend on model. | Voice Live audio options compatible with the selected model, saved as agent defaults. |
| Transport | Server WebSocket shown; direct browser WebRTC and Realtime SIP are separate paths. | Server WebSocket shown; do not assume Realtime WebRTC/SIP credentials or plumbing carry over. | Project WebSocket shown. Foundry offers native Twilio and Teams Phone extensibility separately; the demo uses shared phone adapters instead. |
| **Recommendation** | **Stay** if your application meets requirements and you want to manage deployment and protocol directly. | **Change the adapter** if you need Azure speech features but want configuration in your app. | **Move the definition** if you need controlled agent versions, without rewriting the client tool backend. |


## <img src="./assets/icons/foundry-agent-service.svg" width="28" alt=""/> Foundry voice agent

![GA: core realtime voice agent](./assets/badges/ga.svg)

| | Aspect | Foundry voice agent (`examples\foundry-voice-agent\`) |
|---|---|---|
| <img src="./assets/icons/foundry-agent-service.svg" width="24" alt=""/> | Kind | ![GA](./assets/badges/ga.svg) Foundry voice agent (`kind: voice`, `sub_protocol: realtime`) built on Voice Live |
| <img src="./assets/icons/speech.svg" width="24" alt=""/> | Route | `wss://<foundry>.services.ai.azure.com/api/projects/<project>/agents/<agent>/endpoint/protocols/voice?api-version=v1`; optional `agent_version_override` to pin the version |
| <img src="./assets/icons/entra-id.svg" width="24" alt=""/> | Auth | Entra ID only |
| <img src="./assets/icons/foundry-models.svg" width="24" alt=""/> | Model | Managed `gpt-realtime-2.1-mini` by default; optional `self_deployed` uses a compatible existing deployment |
| <img src="./assets/icons/code.svg" width="24" alt=""/> | Bridge behavior | Uses saved definition with no startup `session.update`. Streams `response.output_audio.*`, as on Realtime v1. The shared `ToolRegistry` still executes client functions. |

The [Foundry example](../examples/foundry-voice-agent/README.md) creates a version through the stable Projects SDK. The demo leaves conversation storage off by default. If you opt into persistence, review the [audio and transcript storage settings](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/configure-voice-agent) and your retention requirements. Managed mode uses Voice Live limits rather than your own model deployment quota; self-deployed adds your deployment's limits.

> [!WARNING]
> ![Public preview](./assets/badges/public-preview.svg) The core realtime route needs no preview header. GPT-Live, inline subagents, post-call delivery, SIP writes and campaigns have separate preview requirements. Voice monitoring and evaluation are also preview. See the [feature matrix](https://learn.microsoft.com/en-us/azure/foundry/agents/overview#general-availability-and-preview-features).

> [!NOTE]
> [Download the one-page comparison](./assets/comparison-one-pager.pdf) or open the [HTML version](./assets/comparison-one-pager.html). Both compare all three paths. Regenerate the PDF with `pwsh scripts\export-comparison.ps1` (Microsoft Edge); the print copy omits local links.

## Side-by-side comparison

![Three ways to connect](./assets/diagrams/02-three-ways-to-connect.png)

| Dimension | Voice Live API example | Realtime API example |
|---|---|---|
| Service, status, API version | Azure AI Speech Voice Live API ![GA](./assets/badges/ga.svg); GA default `api-version=2026-07-15`. | Azure OpenAI GPT Realtime API GA `/openai/v1` ![GA](./assets/badges/ga.svg); no date-based `api-version`. |
| Endpoint | `wss://<foundry>.services.ai.azure.com/voice-live/realtime?api-version=2026-07-15&model=<model>`; `cognitiveservices.azure.com` host also works. | `wss://<resource>.openai.azure.com/openai/v1/realtime?model=<deployment>`; `model` is the Azure deployment name. |
| What you provision | Standalone: own `Microsoft.CognitiveServices/accounts` kind `AIServices`, S0, custom subdomain, local auth disabled, and a Foundry project; no model deployment. Shared: reuse platform resource/project. | Standalone: same resource/project shape plus `Microsoft.CognitiveServices/accounts/deployments` for the realtime model. Shared: reuse platform resource/project/deployment. |
| Model selection | Query string `model=<managed-model>` for this demo. Direct BYOM uses a different profile and resource setup. | Bicep creates a Global Standard deployment with `model.name`, `model.version`, `sku.capacity`, `versionUpgradeOption`, and `raiPolicyName`. |
| Models and lifecycle | Demo default `gpt-realtime-mini` and `gpt-realtime-2.1-mini` are both listed in the [Voice Live Standard tier](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/voice-live#supported-models-and-regions). Re-check model, region and features. | Demo default `gpt-realtime-2.1-mini` version `2026-07-07` retires **2027-07-31** per the [model retirement schedule](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-retirement-schedule). |
| Capacity and limits | No model deployment quota with managed models. S0 lists 100 new connections/min and up to 60 minutes per session. The connection limit affects the token limit; check effective tokens/minute for the resource before quoting a capacity. | Check the subscription/region/deployment type quota and the deployment's TPM/RPM. Requests can fail when quota or regional capacity is insufficient. |
| Scaling to N concurrent calls | Measure per-call p90 tokens/minute and connection bursts. Request a limit increase from support when needed. Foundry voice agents on the same resource count against the Voice Live limits. | Measure per-call p90 tokens/minute and compare with approved deployment capacity. The September reference deployment granted 10K TPM and 20 RPM per capacity unit of `gpt-realtime-2.1-mini`; check your actual deployment. |
| Regions | Confirm the selected voice model, feature and data-processing scope in the [Voice Live region matrix](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/regions?tabs=voice-live#regions). | Confirm the deployment SKU, exact model/version and capacity in the target Azure region. A region where you can create a resource does not guarantee capacity. |
| Auth and RBAC | Entra bearer scope `https://ai.azure.com/.default`. Roles: Cognitive Services User `a97b65f3-24c7-4388-baec-2e87135dc908` and Foundry User `53ca6127-db72-4b80-b1b0-d745d6d5456d`. | Entra bearer scope `https://ai.azure.com/.default` by default. Role: Cognitive Services OpenAI User `5e0bd9bd-7b93-4f28-af87-19fc36ad61bd`. |
| Session schema | Flat realtime shape: `modalities`, top-level `voice`, `input_audio_format`, `output_audio_format`, `input_audio_sampling_rate`, top-level `turn_detection`. | GA nested shape: `session.type="realtime"`, `output_modalities`, `audio.input.format`, `audio.input.turn_detection`, `audio.output.voice`, `max_output_tokens`. |
| Event names | Voice Live beta-style audio names: `response.audio.delta`, `response.audio_transcript.delta`, `conversation.item.created`, plus `response.done`, `input_audio_buffer.speech_started/stopped`, and tool events. | GA names: `response.output_audio.delta`, `response.output_audio_transcript.delta`, `conversation.item.added/.done`, `rate_limits.updated`, plus shared `response.done`, speech, and tool events. |
| Voices | Azure standard neural/HD/custom voices and OpenAI voices. Demo default: `en-US-Ava:DragonHDLatestNeural`. | OpenAI voices: `alloy`, `ash`, `ballad`, `coral`, `echo`, `sage`, `shimmer`, `verse`, `marin`, `cedar`. Demo default: `marin`. |
| Turn detection | `azure_semantic_vad`, `azure_semantic_vad_multilingual`, or `server_vad`; OpenAI `semantic_vad` only for selected realtime models. | `semantic_vad` with eagerness or `server_vad`. Demo default: `semantic_vad` with `eagerness="auto"`. |
| Noise and echo | Built-in `azure_deep_noise_suppression` and `server_echo_cancellation` enabled by default in the bridge. | `near_field`, `far_field`, or no noise-reduction block; no equivalent echo-cancellation block in this bridge. |
| Input transcription | Built in: demo defaults to `gpt-4o-mini-transcribe` for `gpt-realtime` / `gpt-realtime-mini`, otherwise `azure-speech`; no separate deployment. | Optional and separate: `audio.input.transcription.model` must be an Azure deployment name with its own model deployment and quota. |
| Telephony and transports | Demo uses server-side WebSocket for parity. Production options include Voice Live accelerator connectors such as ACS, Genesys AudioHook, Twilio, Infobip, Sinch, and Bandwidth. | Demo uses server-side WebSocket for parity. Production browser guidance favors WebRTC with `client_secrets`; SIP is available only in `eastus2` and `swedencentral`. |
| Extras | Avatar, direct BYOM, audio timestamps, visemes, interim responses, Azure voices. Check model and feature support separately. | WebRTC ephemeral tokens, `/realtime/calls`, SIP, GA nested schema, direct deployment lifecycle control. |
| SDK | `azure-ai-voicelive` 1.3.0 is GA; this demo uses raw WebSockets so the two bridges are line-comparable. | This demo uses raw WebSockets against the GA endpoint; production browser paths can use WebRTC + ephemeral tokens. |
| Pricing model | Check the current Voice Live tier and add any Azure speech or optional feature meters. Mini models are Standard. Foundry self-deployed includes the existing model's charges. | Check the deployment's text/audio input/output prices and cached-input meters for the region and SKU. Compare cost per completed call, not token counts alone. |
| Monitoring notes | App logs one `voice_turn` JSON line per turn to Log Analytics; use app-side TTFA, response time, tokens/min, and busy counts. | Same app-side metrics, plus Azure OpenAI Requests by status code, token metrics, and Realtime API Seconds Used. App-side timestamps remain primary for latency. |

For current pricing and limits, see [Sources](#sources). The historical model-unit observations are in the [changelog](../CHANGELOG.md); they don't establish your effective quota.

## What changes in the code

Realtime and Voice Live both send `session.update`, but their payloads differ. The examples below use an empty-tool profile to expose the schema; the running apps inject instructions and tools from the shared profile. The Foundry bridge sends neither payload: `scripts\create-voice-agent.py` saves those defaults on the versioned agent and the bridge waits for `session.created`.

<table>
<tr>
<th>Voice Live API default <code>session.update</code></th>
<th>Realtime API default <code>session.update</code></th>
</tr>
<tr>
<td>

<pre><code>{
  "type": "session.update",
  "session": {
    "modalities": ["text", "audio"],
    "instructions": "You are a helpful voice-first assistant. Keep spoken answers concise.",
    "voice": {
      "type": "azure-standard",
      "name": "en-US-Ava:DragonHDLatestNeural",
      "temperature": 0.8
    },
    "input_audio_format": "pcm16",
    "output_audio_format": "pcm16",
    "input_audio_sampling_rate": 24000,
    "turn_detection": {
      "type": "azure_semantic_vad",
      "threshold": 0.5,
      "prefix_padding_ms": 300,
      "silence_duration_ms": 500,
      "create_response": true,
      "interrupt_response": true,
      "remove_filler_words": false
    },
    "input_audio_noise_reduction": {"type": "azure_deep_noise_suppression"},
    "input_audio_echo_cancellation": {"type": "server_echo_cancellation"},
    "input_audio_transcription": {"model": "gpt-4o-mini-transcribe"},
    "tools": [],
    "tool_choice": "auto",
    "temperature": 0.8,
    "max_response_output_tokens": "inf"
  }
}</code></pre>

</td>
<td>

<pre><code>{
  "type": "session.update",
  "session": {
    "type": "realtime",
    "instructions": "You are a helpful voice-first assistant. Keep spoken answers concise.",
    "output_modalities": ["audio"],
    "audio": {
      "input": {
        "format": {"type": "audio/pcm", "rate": 24000},
        "turn_detection": {
          "type": "semantic_vad",
          "eagerness": "auto",
          "create_response": true,
          "interrupt_response": true
        },
        "noise_reduction": {"type": "near_field"}
      },
      "output": {
        "format": {"type": "audio/pcm", "rate": 24000},
        "voice": "marin"
      }
    },
    "tools": [],
    "tool_choice": "auto",
    "max_output_tokens": "inf"
  }
}</code></pre>

</td>
</tr>
</table>

| Hook | Voice Live API bridge | Realtime API bridge |
|---|---|---|
| `build_url` | Converts `https://<foundry>.services.ai.azure.com` to `wss://<foundry>.services.ai.azure.com/voice-live/realtime?api-version=2026-07-15&model=<model>`. Existing `ws` / `wss` endpoints keep their query values when already set. | Converts `https://<resource>.openai.azure.com` to `wss://<resource>.openai.azure.com/openai/v1/realtime?model=<deployment>` and overwrites `model` with the deployment name. |
| `build_headers` scope | `https://ai.azure.com/.default` with optional local-only `VOICE_LIVE_API_KEY`. | `AZURE_OPENAI_TOKEN_SCOPE`, default `https://ai.azure.com/.default`, with optional local-only `AZURE_OPENAI_API_KEY`. |
| `build_session_update` | Flat schema, Azure voice object, Azure semantic VAD, deep noise suppression, echo cancellation, built-in transcription, `temperature`, `max_response_output_tokens`. | ![GA](./assets/badges/ga.svg) Nested schema, OpenAI voice string, semantic/server VAD, optional noise reduction, optional separate transcription deployment, `max_output_tokens`. |
| Event aliases | Shared base accepts both `response.audio.*` and `conversation.item.created`. | Shared base accepts both `response.output_audio.*` and `conversation.item.added`. |
| Infra delta | Standalone creates `AIServices` plus a Foundry project; shared mode reuses them. Grants Cognitive Services User + Foundry User to the UAMI and deploying principal; no model deployment. | Adds a deployment resource in standalone mode (reuses the platform deployment in shared mode), `REALTIME_DEPLOYMENT_CAPACITY`, model version mapping, `versionUpgradeOption`, and Cognitive Services OpenAI User role assignments. |

Everything else reuses the same implementation: browser mic/speaker client, 24 kHz PCM16 WebSocket envelope, FastAPI server factory, tool registry, metrics, admission control, history trimming, local-run script, fake upstream tests, and the load probe. Each example runs its own app instance and `SessionHub`; the admission counter is not shared across the three apps, even in shared-platform mode.

## Capacity & quota implications for a contact center

Use this generic sizing formula before cutover:

```text
required TPM ~= p90 tokens/minute per active call x target concurrent calls
```

Worked example: if a test profile measures **8K TPM/call p90** and the target is **20 concurrent calls**, then **8K × 20 ≈ 160K TPM** before adding headroom. It is an illustration, not a measured result or a service limit. Long pauses and degraded time to first audio can appear before visible throttling.

How each option handles that:

- **Voice Live API:** request a new-connections/min increase, which raises the dependent TPM limit, and/or shard across resources. Confirm the 100 new-connections/min gate separately from steady concurrent sessions.
- **Foundry voice agent:** shares the resource's Voice Live limits with the Voice Live example in shared mode. Run one path at a time or use separate resources for capacity characterization. A self-deployed model also draws from the selected deployment's quota.
- **Realtime API:** secure quota for the model and deployment type, choose a supported region with available capacity, and confirm the resulting deployment's TPM and RPM.
- **All three apps:** keep each app's `MAX_CONCURRENT_SESSIONS` below its validated capacity envelope. Browser overflow gets `busy` + `1013`; ACS/Twilio use configured overflow or reject/end the call; Asterisk sends `HANGUP` for dialplan fallback. There is no built-in human queue; see [architecture](./01-architecture.md#end-to-end-data-flow).

Token-reduction levers are usually cheaper than quota: trim instructions and tool schemas, keep spoken answers to one or two sentences, cap or delete history with `conversation.max_history_items`, and load test with the same prompts, audio cadence, and tool frequency expected in production. Upstream unheard-audio truncation via `conversation.item.truncate` remains future hardening; the current bridge flushes/cancels/discards playback but does not implement that truncation.

**Confirm before you move:** get quota or Voice Live limit increases approved and visible, run the load probe at target concurrency, verify p90 TTFA and busy count in Log Analytics, and keep the current region/path as a rollback option until the bake-off passes.

## <img src="./assets/icons/gear.svg" width="28" alt=""/> Migration path

| | Direction | Summary |
|---|---|---|
| <img src="./assets/icons/azure-openai.svg" width="24" alt=""/> | Realtime preview → Realtime v1 ![GA](./assets/badges/ga.svg) | Keep the deployment; move to the v1 URL, nested session and renamed events. |
| <img src="./assets/icons/speech.svg" width="24" alt=""/> | Realtime → Voice Live | Swap the upstream URL and access; convert to the flat session and Voice Live events. Retain the Realtime deployment for rollback. |
| <img src="./assets/icons/foundry-agent-service.svg" width="24" alt=""/> | Realtime → Foundry voice agent | Save a versioned definition, switch to the project v1 URL, and retain client tools. Choose managed or a compatible existing deployment. |

Use the [migration playbook](./11-migrate-from-realtime.md) to compare the changes, run the same scripted call, and route new sessions only after the target meets your acceptance gates.

## How to reproduce

See [03-deployment.md](03-deployment.md) for the full tenant-explicit `az` / `azd` setup and [04-testing.md](04-testing.md) for functional, load, and bake-off testing. Always pin the tenant and subscription first. Never run a bare `azd up` against ambient credentials.

```powershell
az login --tenant <TENANT_ID>
az account set --subscription <SUBSCRIPTION_ID>
azd auth login --tenant-id <TENANT_ID>
```

Voice Live API example:

```powershell
cd examples\voice-live-api
azd env new vl-demo
azd env set AZURE_TENANT_ID <TENANT_ID>
azd env set AZURE_SUBSCRIPTION_ID <SUBSCRIPTION_ID>
azd env set AZURE_LOCATION centralus
azd up
```

Realtime API example:

```powershell
cd examples\realtime-api
azd env new rt-demo
azd env set AZURE_TENANT_ID <TENANT_ID>
azd env set AZURE_SUBSCRIPTION_ID <SUBSCRIPTION_ID>
azd env set AZURE_LOCATION centralus
azd up
```

After deployment, run the shared tests and load probe from [04-testing.md](04-testing.md); all three examples expose the same browser UI and `/ws` bridge so results are comparable.

## <img src="./assets/icons/file.svg" width="28" alt=""/> Sources

Release stage, API contracts and model lifecycle re-checked 2026-12-01. Verify region access, effective quota and pricing for your environment before cutover.

| Topic | Where to re-check |
|---|---|
| Voice Live API | Reference, overview, release notes, quotas, regions and pricing pages (first six links below) |
| Realtime API | How-to, WebRTC how-to, retirement schedule, quotas, quota management, region matrix and pricing (next links) |
| Foundry voice agent ![GA](./assets/badges/ga.svg) | [Feature stage](https://learn.microsoft.com/en-us/azure/foundry/agents/overview#general-availability-and-preview-features), [SDK and setup](https://learn.microsoft.com/en-us/azure/foundry/agents/quickstarts/prompt-voice-agent), [migration wire contract](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/migrate-from-voice-live), [pricing](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/voice-agent-pricing) |

- Voice Live API reference: https://learn.microsoft.com/en-us/azure/ai-services/speech-service/voice-live-api-reference-2026-07-15
- Voice Live overview, models, features, and pricing tiers: https://learn.microsoft.com/en-us/azure/ai-services/speech-service/voice-live
- Voice Live release notes: https://learn.microsoft.com/en-us/azure/ai-services/speech-service/releasenotes
- Voice Live quotas and limits: https://learn.microsoft.com/en-us/azure/ai-services/speech-service/speech-services-quotas-and-limits?tabs=voice-live
- Voice Live regions: https://learn.microsoft.com/en-us/azure/ai-services/speech-service/regions?tabs=voice-live
- Voice Live pricing page: https://azure.microsoft.com/en-us/pricing/details/cognitive-services/speech-services/
- Realtime API how-to: https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/realtime-audio
- Realtime WebRTC and ephemeral-token how-to: https://learn.microsoft.com/en-us/azure/ai-foundry/openai/how-to/realtime-audio-webrtc
- Azure OpenAI model retirement schedule: https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-retirement-schedule
- Azure OpenAI quotas and limits: https://learn.microsoft.com/en-us/azure/foundry/openai/quotas-limits
- Azure OpenAI quota management: https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/quota
- Realtime region availability matrix: https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability
- Azure OpenAI pricing page: https://azure.microsoft.com/en-us/pricing/details/cognitive-services/openai-service/
- Azure Retail Prices API: https://prices.azure.com/api/retail/prices
- Repo code inspected: `examples\voice-live-api\src\voice_live_bridge.py`, `examples\realtime-api\src\realtime_api_bridge.py`, both `infra\modules\resources.bicep`, both `azure.yaml`, both example `README.md`, and `shared\voiceagent_core\bridge.py`.

---

**Next:** [07 Telephony and shared endpoint](./07-telephony-and-shared-endpoint.md)

*Last updated: 2026-12-01*
