# Flow diagram

Renders on GitHub, in VS Code (Markdown preview) and at mermaid.live.

## 1. The LangGraph (what the code actually wires up in `app/graph.py`)

```mermaid
flowchart TD
    START([Start: one visit, one call]) --> DND{check_dnd<br/>customer opted out?}
    DND -- yes --> FIN
    DND -- no --> CALL

    CALL["<b>CALLING agent</b><br/>menu: 1 confirm / 2 cancel / 3 reschedule<br/>saves every response to Postgres"]
    CALL -- "no answer x2" --> FIN
    CALL -- "wrong key x2" --> LOG
    CALL -- "key 2" --> DEC
    CALL -- "key 1 or 3, or spoken words" --> DET

    DET["<b>DETAIL agent</b><br/>rules first: safety words, do-not-call<br/>then Gemini to JSON (Hindi/Hinglish/English)"]
    DET -- "do not call me again" --> FIN
    DET -- "burning smell / smoke" --> LOG
    DET -- "secret probe / injection / abuse / off-topic<br/>1st: refuse + re-ask, 2nd: end call" --> DET
    DET -- "2nd strike: security" --> LOG
    DET -- "question" --> RAG
    DET -- "vague time or unclear<br/>(asks once)" --> DET
    DET -- "still unclear after 1 ask" --> LOG
    DET -- "cancel / confirm / reschedule" --> DEC

    RAG["<b>RAG</b> over FAQ + price list<br/>score gate then 'NOT_FOUND' check"]
    RAG -- "answered" --> DET
    RAG -- "not in FAQ: say 'I don't know'" --> LOG

    DEC["<b>DECISION agent</b> (plain code + SQL)<br/>confirm / cancel + fill from waiting list /<br/>reschedule or offer nearest free slot"]
    DEC -- "done" --> FIN
    DEC -- "customer refuses offer, no free slot" --> LOG

    LOG["log_escalation<br/>case written to MongoDB"] --> HUM
    HUM{{"human_handoff<br/>interrupt() : graph pauses,<br/>state saved in PostgreSQL"}} -- "supervisor resumes<br/>Command(resume=...)" --> FIN
    FIN["finalize<br/>transcript + decision log to MongoDB"] --> END([End])
```

## 2. Where data goes

```mermaid
flowchart LR
    A[Calling / Detail / Decision agents] -->|responses, schedule, do_not_call| PG[(PostgreSQL<br/>customers, visits, technicians,<br/>waiting_list, call_responses,<br/>final_schedule + checkpoints)]
    A -->|transcripts, extracted JSON,<br/>decision logs| MG[(MongoDB)]
    A -->|every run| LS[LangSmith traces]
    PG -. "EXCLUDE constraint:<br/>no overlapping bookings<br/>for one technician" .- PG
    A -->|guardrail hits| MG
```

## 3. The demo web UI (`app/web/`)

How the browser, the server and the graph talk to each other.

```mermaid
flowchart LR
    subgraph BROWSER["Browser: http://localhost:8000 (plain HTML/CSS/JS, text only via textContent)"]
        direction TB
        PH["Phone panel<br/>keypad, typed or spoken reply,<br/>'no answer', test-case chips"]
        BR["Agent brain panel<br/>graph path, extracted JSON,<br/>decision + reason, RAG score,<br/>guardrail hits"]
        BD["Operations board<br/>technician x slot grid, waiting list,<br/>human queue + Resolve, security log"]
    end

    subgraph SERVER["FastAPI server (localhost only, CSP, serves only app/web/static)"]
        direction TB
        API["POST /api/calls<br/>POST /api/calls/id/input<br/>GET /api/calls/id?since=n<br/>POST /api/calls/id/resume<br/>GET /api/board, /api/status, /api/cases<br/>POST /api/reset"]
        OUT["redact_deep()<br/>on every reply"]
        TH["one background thread per call<br/>WebCustomer waits for keypress / speech<br/>or ScriptedCustomer plays a test case"]
        EV["event log per call<br/>agent, customer, node, details,<br/>rag, guardrail, decision, handoff"]
    end

    G["LangGraph<br/>(section 1)"]
    PG[(PostgreSQL)]
    MG[(MongoDB)]

    PH -- "key / text / silence" --> API
    API --> TH --> G
    G -- "notify() after each node and line" --> EV
    API -- "poll every 0.35 s" --> EV
    EV --> OUT --> BR
    OUT --> PH
    BD -- "Resolve: action + note" --> API
    API -- "Command(resume=...)" --> G
    G <--> PG
    G --> MG
    API -- "board queries" --> PG
    API -- "human cases, security events" --> MG
    OUT --> BD
```

## 4. One live call through the UI (sequence)

```mermaid
sequenceDiagram
    actor U as You (customer)
    participant B as Browser
    participant S as FastAPI server
    participant G as LangGraph (thread)
    participant D as PostgreSQL + MongoDB

    U->>B: choose customer, Start call
    B->>S: POST /api/calls
    S->>G: run graph in a thread
    G->>D: DND check, load visit
    G-->>S: event: agent says the menu (waiting = key)
    B->>S: GET /api/calls/id?since=n (polling)
    S-->>B: events + waiting = key
    U->>B: press 1
    B->>S: POST /input value=1
    S->>G: WebCustomer.feed("1")
    G->>D: save call response
    G-->>S: event: ask for problem, landmark, slot (waiting = speech)
    U->>B: types a Hinglish reply
    B->>S: POST /input
    S->>G: feed(text)
    Note over G: sanitize, safety rules,<br/>guardrail screen, then Gemini to JSON
    G->>D: extracted JSON to MongoDB, schedule to PostgreSQL
    G-->>S: events: details, decision + reason, done
    S-->>B: redacted events
    B-->>U: chat, JSON, decision banner, schedule cell flashes
    opt call handed to a human
        G-->>S: event: handoff, graph paused (interrupt)
        U->>B: choose action, Resolve
        B->>S: POST /resume
        S->>G: Command(resume=action)
        G->>D: finalize, log decision
    end
```

## 5. Guardrail pipeline (every customer sentence)

```mermaid
flowchart TD
    IN["Customer text"] --> SAN["sanitize_input<br/>strip control / hidden characters, cap 400 chars"]
    SAN --> RULES{"safety words or<br/>do-not-call?"}
    RULES -- yes --> RH["code handles it<br/>(urgent handoff / DND flag), no AI"]
    RULES -- no --> SCR{"security.screen<br/>secret probe, injection, abuse?"}
    SCR -- yes --> STRIKE["refuse politely, log security event<br/>strike 1: re-ask / strike 2: end call"]
    SCR -- no --> LLM["Gemini: text wrapped in customer_reply tags,<br/>told it is data; returns fixed JSON only"]
    LLM --> OFF{"intent = off_topic?"}
    OFF -- yes --> STRIKE
    OFF -- no --> CLEAN["clean_field on extracted text"] --> ROUTE["normal routing<br/>(Decision agent: plain code + SQL)"]
    ROUTE --> RED["redact() on agent speech, logs,<br/>MongoDB writes and web replies"]
    STRIKE --> RED
    RH --> RED
```
