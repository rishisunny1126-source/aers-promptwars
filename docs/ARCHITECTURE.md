# AERS MVP Architecture

## Runtime topology

```text
Citizen / Command / Responder React UI
              |
        REST / JSON
              |
        FastAPI monolith
       /      |       \
   Agents  Services   Integrations
     |        |          |
     +------ SQLite    Open-Meteo
     |                   Groq (optional)
  NetworkX
 synthetic road graph
```

## Trust boundaries
- Browser submissions are untrusted. Pydantic validates payload shape, size, coordinate range and enumerated resource types.
- Hosted AI receives report text only when both the provider key and model are configured and hosted AI is enabled. Never send sensitive real victim data.
- Hosted AI output is parsed against Pydantic models before being used. Invalid output falls back to deterministic extraction.
- Inventory, allocation, route graph and mission state are controlled by deterministic backend code, never by the LLM.
- All facilities, stock, vehicles, road nodes and example incidents are synthetic and unverified.

## Allocation invariants
- SQLite foreign keys and CHECK constraints protect inventory quantities.
- Reservation uses `BEGIN IMMEDIATE` to serialize allocation transactions.
- Only available vehicles without an active mission can be reserved.
- Vehicle class is checked against the resource type for boats and ambulances.
- The MVP capacity convention is one resource unit per vehicle capacity unit; it is intentionally approximate.
- Allocation ranks candidate warehouses by graph route ETA, then available stock. It is greedy, not globally optimal.
- Delivery confirmation is unique per mission. Delivered stock is deducted; undelivered cargo is assumed returned in the demo.

## Routing and recovery
- The graph is a compact, synthetic Vijayawada-area topology.
- Each graph edge has distance and estimated minutes.
- Active road closures remove the edge from the graph.
- Route revisions are persisted with geometry, distance, duration and source.
- If a closure leaves no path, the mission becomes BLOCKED and is exposed for operator review.
- Replan is from the vehicle's current graph position to the incident destination.
- Routes are not suitable for navigation or real emergency dispatch.

## Deliberately deferred
Gemini backup, Nominatim, Overpass, OpenRouteService, SSE, continuous background scheduler, multi-disruption recovery, authentication/RBAC, offline-first synchronization, production deployment and external emergency-service integrations.
