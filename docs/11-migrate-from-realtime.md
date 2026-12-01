[README](../README.md) › [Comparison](./06-comparison-one-pager.md) › 11 Migrate from Realtime

# Migrate an Azure OpenAI Realtime voice application

<p>
<img src="./assets/icons/azure-openai.svg" width="40" alt="Azure OpenAI"/>&nbsp;
<img src="./assets/icons/speech.svg" width="40" alt="Azure Speech"/>&nbsp;
<img src="./assets/icons/foundry-agent-service.svg" width="40" alt="Foundry Agent Service"/>&nbsp;
<img src="./assets/icons/managed-identity.svg" width="40" alt="Managed identity"/>
</p>

![GA](./assets/badges/ga.svg) ![Static only](./assets/badges/static-only.svg)

This playbook is for teams already running an Azure OpenAI Realtime application. Use it to decide whether to stay on Realtime, adopt Voice Live for Azure speech features, or move the voice configuration into a Foundry voice agent. Rehearse on separate endpoints with the same input and business tools before switching any traffic.

## At a glance

| Start from | What changes | Recommendation |
|---|---|---|
| <img src="./assets/icons/azure-openai.svg" width="24" alt=""/> **Stay on Realtime v1** ![GA](./assets/badges/ga.svg) | Keep the model deployment, session logic, voice options, tools, and deployment quota. Upgrade the protocol only if still using a preview client. | Default if Realtime meets your requirements or you depend on its transport and model controls. |
| <img src="./assets/icons/speech.svg" width="24" alt=""/> **Switch to Voice Live API** | Replace the upstream adapter; use a service-managed model and Azure voice, VAD, and speech-processing options. Your app still owns the prompt and tools. | Choose for Azure speech features without moving ownership of the agent definition out of the app. |
| <img src="./assets/icons/foundry-agent-service.svg" width="24" alt=""/> **Move to a Foundry voice agent** | Shift instructions, greeting, audio defaults, and tool declarations into a versioned Foundry definition. Use a managed model or an eligible existing deployment. | Choose when you need versioned configuration in a Foundry project. Keep the existing tool handlers for the first migration. |

[![Voice migration decisions, shared acceptance gates and new-session rollback](./assets/realtime-migration-paths.png)](./assets/realtime-migration-paths.png)

<sub>Editable source: [`assets/realtime-migration-paths.drawio`](./assets/realtime-migration-paths.drawio). Regenerate with `python scripts/export_diagrams.py docs/assets`.</sub>

> [!IMPORTANT]
> Realtime v1 is a supported option, not a required migration away from Realtime. Foundry's **realtime voice-agent** surface is also GA; the old date-stamped Foundry preview route is not required. Check the [Foundry feature matrix](https://learn.microsoft.com/en-us/azure/foundry/agents/overview#general-availability-and-preview-features) separately for preview features such as GPT-Live, inline subagents, post-call delivery, campaigns and SIP operations. Voice monitoring and evaluation [have their own preview status](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/voice-agent-observability).

## Prepare a comparable baseline

| Capture from the running Realtime app | Why it matters |
|---|---|
| Resource, region, deployed **name** and model version, current transports, rate limits, and peak connection rate | A deployment name is not necessarily a model name. Check [deployment availability and retirement](https://learn.microsoft.com/en-us/azure/foundry/openai/concepts/model-retirement-schedule) and preserve headroom to run both paths. |
| Instructions, greeting, each tool's schema and authorization, and error/timeout behavior | Move configuration, not credentials or conversation history. Keep backend contracts unchanged in the first migration. |
| Input/output codecs and sample rate, voice/languages, transcription, VAD, playback queue, and interruption policy | Match supported audio formats and measure differences in response onset, clipping, and barge-in. |
| p50/p90 time to first audio, tool success, turn failures, busy/429 rate, and cost per call under normal and peak load | Compare on the same connection shape and prompt set. Token totals are not directly comparable across different model and speech meters. |
| Identity policy, network boundaries, data processing geography, storage and retention | Re-check each dependency for the target region and deployment type. The Foundry demo leaves conversation storage off by default. |

## 1. Stay on Realtime v1

> [!NOTE]
> Microsoft [deprecated the Realtime preview protocol on April 30, 2026](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/realtime-audio-preview-api-migration-guide). If you're still on preview, establish a working v1 baseline before evaluating a new voice stack. Protocol deprecation and model retirement are separate.

| Keep | Changes to reach v1 ![GA](./assets/badges/ga.svg) |
|---|---|
| The deployment and approval path, app-owned tools and prompts, and existing transport where supported. | Connect to `wss://<resource>.openai.azure.com/openai/v1/realtime?model=<deployment>` without a date-based `api-version`. Use the nested `session.audio.input` and `.output` schema with `type: realtime`; listen for `response.output_audio.*`, `response.output_audio_transcript.*` and `conversation.item.added`/`.done`. |
| Your current browser or telephone call-control model, if validated on v1. | For WebRTC, migrate both the `client_secrets` and call connection endpoints, not just the media events. Follow the [Microsoft Realtime preview-to-GA guide](https://learn.microsoft.com/en-us/azure/foundry/openai/how-to/realtime-audio-preview-api-migration-guide). |

The [Realtime example](../examples/realtime-api/README.md) is the baseline. If the application already uses v1, keep its existing adapter and quota in place while evaluating alternatives.

## 2. Move to Voice Live model mode

| Layer | Migration action |
|---|---|
| Endpoint and identity | Use `wss://<resource>.services.ai.azure.com/voice-live/realtime?api-version=2026-07-15&model=<managed-model>`. Assign the Voice Live runtime identity the appropriate Voice Live resource access; use Entra scope `https://ai.azure.com/.default`. The demo uses a Foundry resource. See the [Voice Live API reference](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/voice-live-api-reference-2026-07-15#endpoint-and-authentication). |
| Initialization | Replace Realtime's nested `session.update` with Voice Live's flat session configuration: `modalities`, `input_audio_format`, `output_audio_format`, `input_audio_sampling_rate`, `voice`, `turn_detection`, and `input_audio_transcription`. Keep the app's instructions and tool declarations. Wait for `session.updated` before treating new settings as applied. |
| Audio and event names | With the demo's `pcm16` and 24 kHz mono, keep the same application media pipeline. Send `input_audio_buffer.append`; map `response.audio.*`, `response.audio_transcript.*` and `conversation.item.created` into your app's normalized events. Confirm each chosen feature works with the selected model, voice and region. |
| Model and quota | Set `VOICE_LIVE_MODEL` to a supported managed model, not your Realtime deployment alias. Start with the [Voice Live example](../examples/voice-live-api/README.md); re-check the [live model and region matrix](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/voice-live#supported-models-and-regions). Validate Voice Live per-resource connection and token limits; deployment quota from Realtime does not transfer to managed model mode. |

> [!NOTE]
> If you need both app-owned session settings and deployment reuse, [direct Voice Live BYOM](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/how-to-bring-your-own-model) is a separate configuration. The documented Realtime profile uses `api-version=2026-04-10&profile=byom-azure-openai-realtime&model=<deployment>` on the Voice Live resource. Confirm that your deployed model supports that profile and follow the resource and identity setup for the selected mode. This demo's Voice Live adapter shows managed model mode; it does not provision direct BYOM. For new applications that need model reuse, Microsoft recommends the Foundry `self_deployed` path below.

## 3. Move to a Foundry voice agent

| Layer | Migration action |
|---|---|
| Project, identity and route ![GA](./assets/badges/ga.svg) | Create a voice agent in a supported Foundry project. Connect with Entra (`https://ai.azure.com/.default`) to `wss://<resource>.services.ai.azure.com/api/projects/<project>/agents/<agent>/endpoint/protocols/voice?api-version=v1`. Remove the old date-stamped preview version and `Foundry-Features` header for the core realtime path. The path identifies a **voice agent**, not an OpenAI deployment or a text agent. |
| Definition | Create a new `kind: voice`, `sub_protocol: realtime` version. Move session defaults into `instructions`, `audio.input`, `audio.output`, `greeting` and `tools`. The app uses the saved definition without a startup `session.update` or app-injected greeting; wait for `session.created`. Use only documented overrides if you need them. |
| Choose model ownership | `managed`: use a supported service model name, no deployment to create. `self_deployed`: use a compatible **deployment name** in the Foundry resource containing the project. Set `VOICE_AGENT_MODEL_TYPE=self_deployed` and `VOICE_AGENT_MODEL=<deployment>` in the Foundry example's azd environment **after** wiring the shared platform; the example does not create that deployment. An unrelated Azure OpenAI resource is not a drop-in reuse target. |
| Media and tools | Keep PCM16 24 kHz mono and the `response.output_audio.*` and `response.output_audio_transcript.*` events from Realtime v1. Keep local client functions declared by name and schema. Read `response.function_call_arguments.done`, validate arguments and execute the authorized handler, return `conversation.item.create` with a `function_call_output` and matching `call_id`, and send one follow-up `response.create` after the active response finishes. Service-managed MCP and toolbox tools are a separate execution model. |
| Pin and compare | Test the new version before routing callers to it. `VOICE_AGENT_VERSION` maps to the documented `agent_version_override` query parameter for new WebSocket sessions; unset resolves by name. Versioning the agent does not migrate stored conversations or change external call routing. Keep build and runtime model/voice metadata aligned with the pinned definition. |

<details>
<summary>Preview the definition locally without writing to Azure</summary>

From the demo root, replace the example deployment name with your compatible deployment name:

```powershell
python .\scripts\create-voice-agent.py --dry-run --model-type self_deployed --model existing-realtime --no-store
```

Inspect the printed settings before using [the Foundry deployment instructions](./03-deployment.md#phase-4--deploy-the-foundry-voice-agent-example). To use a managed model instead, omit both model flags. For a live run with non-sensitive data you can opt into stored audio and transcript with `VOICE_AGENT_STORE=true` or `--store`; don't enable retention merely to compare the paths.

</details>

For version, audio, and tool mappings see [Configure a voice agent](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/configure-voice-agent) and [Microsoft's Voice Live-to-Foundry migration reference](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/migrate-from-voice-live). The latter starts from a Voice Live integration with a **separate text agent**, not an Azure OpenAI Realtime client; use its target contract, not its source assumptions.

## Rehearse the same call on each target

Use the three deployed app URLs from [Reproduce this demo](./00-reproduce-this-demo.md), or load each example's `.env.local` and run `scripts\run-local.ps1` in separate PowerShell terminals, using `-Example realtime-api -Port 8000`, `-Example voice-live-api -Port 8001`, and `-Example foundry-voice-agent -Port 8002`. These local entry points still use your configured Azure voice resources. The browser comparison marks the active path and shows the configured model and voice.

| Step | Presenter action | What to compare |
|---|---|---|
| 1. Establish baseline | Start each app in its own tab; stop the other sessions before using the microphone. | Greeting once, connection ready, expected model/voice. In Foundry, verify the saved greeting without sending a second one. |
| 2. Prove tool parity | Say **“What's the weather in zero two one zero eight?”** | `get_weather` receives string `02108`; the result is for Boston. Compare tool success and broad semantics, not an exact forecast, since upstream data changes. |
| 3. Test interruption | Interrupt a long answer with **“Instead, use nine zero two one zero.”** | Playback stops and the next completed turn uses `90210`. Check actual audible cutoff and that the next turn doesn't assume words the caller never heard. |
| 4. Exercise failure | Use `00000` or a disabled test tool endpoint. | Same user-safe failure and recovery; no invented weather. Repeat at low and target load with [the capacity probe](../loadtest/README.md), **using the time-only prompts** to avoid load on public weather providers. |
| 5. Show ownership | Change the greeting in a staging copy of the profile. Restart the Realtime and Voice Live apps with `-Profile <staging-profile>`. For Foundry, publish a staging agent version with `create-voice-agent.py --profile <staging-profile>`, then connect to that tested version. | App-owned configuration versus project-owned version. If using a self-deployed model, show the existing deployment and unchanged Realtime endpoint. |

> [!WARNING]
> The common demo flushes queued playback; it does not track the exact wall-clock offset the caller heard. For production WebSockets, verify cancellation and history truncation against the target protocol and keep them tied to *played* audio. See [Voice Live auto-truncation](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/how-to-voice-live-auto-truncation). Do not assume v1 WebRTC secrets, SIP trunks, or phone transfer behavior carry over. The comparison uses the same server-side browser/phone bridge; native Foundry [Twilio or Teams Phone extensibility](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/voice-agent-telephony-channels) is a separate rollout.

## Cut over and roll back

| Gate | Proceed when | If it fails |
|---|---|---|
| Functional | Correct session/pin, one greeting, codec parity, interruption, tool success and failure recovery meet the baseline. | Leave Realtime routing unchanged. Fix and replay the failing turn on a fresh session. |
| Operational | Agreed p90 first-audio, playback and tool latency, connection/429 and busy rates, and cost-per-call budgets hold at peak. Confirm approved quotas and region/model availability. | Keep dual capacity. If an app shares the resource, size for combined Voice Live and Foundry traffic; if using the same model deployment, confirm that model quota too. |
| Release | Approved identity, audio/transcript retention and channel tests pass. Route a small cohort of **new sessions** to the target, then expand only if metrics stay within your agreed bounds. | Send new calls back to the existing Realtime deployment or last tested Foundry version. Drain or end existing target sessions; don't splice a live WebSocket or replay side-effecting tool calls. |

> [!TIP]
> Use a dedicated test number or route on a test trunk before moving an existing phone number or queue. First verify inbound routing, two-way audio, hang-up/overflow behavior, and transfer if you use it.

**Next:** [Testing and presenter walkthrough](./04-testing.md) · [Environment variables](./09-environment-variables.md) · [Download the one-page comparison](./assets/comparison-one-pager.pdf).

*Last updated: 2026-12-01*
