# Integration design: plugging the agent into an existing booking platform

*(No code. One page. The prototype simulates the phone line; this shows how the same graph would run in production.)*

```mermaid
flowchart LR
    BP[Booking platform<br/>visits, customers, technicians] -- "1. nightly: GET /visits?date=tomorrow" --> SCH[Campaign scheduler]
    SCH -- "2. one job per visit" --> Q[(Job queue)]
    Q --> AG[Agent service<br/>LangGraph + Gemini + RAG]
    AG -- "3. start call" --> TEL[Telephony provider<br/>Exotel / Twilio]
    TEL <-- "4. audio + keypresses (WebSocket)<br/>speech-to-text / text-to-speech" --> AG
    TEL -- "5. call status webhook" --> WH[Webhook receiver]
    WH --> AG
    AG -- "6. confirm / cancel / reschedule" --> BP
    AG --> PG[(PostgreSQL)]
    AG --> MG[(MongoDB)]
    AG -- "7. escalations" --> OPS[Ops console: review queue]
    OPS -- "8. resume decision" --> AG
```

## 1. APIs

| Direction | Call | Purpose |
|---|---|---|
| Platform to us (or we poll) | `GET /visits?date=D&status=booked` | Load tomorrow's visits with customer, technician, slot |
| Us to platform | `POST /visits/{id}/confirm` · `/cancel` · `/reschedule {slot, technician}` | Write back each outcome |
| Us to platform | `GET /technicians/{id}/availability?date=D` | Only if the platform, not our DB, owns capacity |
| Us to telephony | `POST /calls {to, from, callback_url, stream_url}` | Place an outbound call |
| Ops console to us | `GET /escalations?resolved=false` · `POST /escalations/{call_id}/resume {action, note}` | Review and resolve handed-off cases (this is `Command(resume=...)`) |
| Anyone to us | `GET /schedule/tomorrow` | Final technician schedule |

All write calls carry an **idempotency key** (`visit_id + call_id + action`), so a retry never books twice.

## 2. Webhooks and events

- **Telephony to us:** `POST /webhooks/call-status` (ringing, answered, no-answer, busy, failed, completed) and a streaming WebSocket for audio and DTMF digits. Verify the provider's signature, store the raw event first, then process.
- **Platform to us:** `visit.created`, `visit.updated`, `visit.cancelled`, so a cancellation made elsewhere stops a pending call and frees the slot.
- **Us to platform:** `visit.confirmed`, `visit.rescheduled`, `escalation.opened`.

## 3. Database tables (what we add; the platform keeps its own)

| Store | Tables / collections | Notes |
|---|---|---|
| PostgreSQL | `customers` (incl. `do_not_call`), `technicians`, `visits`, `waiting_list`, `call_responses`, `final_schedule` | Exclusion constraint blocks overlapping bookings per technician. This is the prototype's schema. |
| PostgreSQL (new) | `outbox_events(id, type, payload, status, attempts)` · `idempotency_keys(key, result)` · `external_ids(visit_id, platform_visit_id)` | Reliable write-back and de-duplication |
| PostgreSQL (LangGraph) | `checkpoints*` | Paused calls survive a restart |
| MongoDB | `call_transcripts`, `extracted_json`, `agent_decision_logs` | Index on `{requires_human, resolved, created_at}` for the ops queue |

## 4. Failure handling

| What fails | How we notice | What happens |
|---|---|---|
| Two bookings race for one technician slot | Database exclusion-constraint error | Code tries the next technician; if none, offer another slot or hand to a human |
| Gemini slow, rate-limited or returns bad JSON | Timeout / 429 / schema error | Retry with backoff (3 tries); then hand to a human with the reason. Nothing is guessed. |
| RAG has no answer | Score under 0.50, or model says NOT_FOUND | Say "I don't know", hand to a human |
| Customer does not answer / wrong key | Call status, DTMF log | One retry, then leave visit unconfirmed, retry window later; repeated wrong keys go to a human |
| Call drops mid-conversation | Webhook `completed` before the graph finished | Checkpoint is saved; schedule one callback or send to the human queue |
| Webhook lost or duplicated | No final status after timeout; duplicate event id | Poll the provider's call record; idempotency key drops duplicates |
| Booking platform API down | 5xx / timeout on write-back | Write to `outbox_events`, retry with backoff, alert after N failures; the call outcome is never lost |
| Provider rate limit (HTTP 429) | Dialer response | Queue with jittered backoff; cap calls per minute |
| Customer says "do not call me again" | Rule match, not AI | Set `do_not_call = TRUE` immediately; the dialer checks it before every call |
| Duplicate paused-call resume | Same `call_id` resumed twice | Resume is idempotent; the second one is ignored |

**Privacy and compliance:** only the number and visit details needed are sent to external models; call recordings and transcripts have a retention period; opt-outs are permanent and honoured before any new campaign.
