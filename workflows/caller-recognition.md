# Caller Recognition Workflow

How the system recognizes inbound callers who were previously called outbound and connects them to the right context.

---

## Overview

When a prospect receives an outbound call from the AI agent and later calls back, the system needs to recognize them instantly. Instead of treating them like a cold inbound caller, the system loads the full context from the previous outbound interaction and picks up where the conversation left off.

This creates a seamless experience for the prospect and significantly increases conversion rates on callbacks.

---

## How It Works

```
Inbound Call Arrives
       |
       v
+------------------+
| Extract Caller ID|  (phone number from Twilio/Vapi)
+--------+---------+
         |
         v
+------------------+
| Lookup in CRM /  |  Query by phone number
| Call Database    |
+--------+---------+
         |
    +----+----+
    |         |
    v         v
 FOUND    NOT FOUND
    |         |
    v         v
+--------+ +--------+
|Load    | |Standard|
|Context | |Inbound |
|from    | |Flow    |
|Previous| +--------+
|Call    |
+--------+
    |
    v
+------------------+
| Inject Context   |  Previous call summary, campaign,
| into Agent Prompt|  industry, objections, interests
+--------+---------+
         |
         v
+------------------+
| Route to Correct |  Dental agent, HVAC agent,
| Vertical Agent   |  general agent, etc.
+------------------+
```

---

## Recognition Flow (Detailed)

### Step 1: Caller ID Extraction

When an inbound call arrives, the system extracts the caller's phone number from the call metadata. This happens automatically through the Vapi/Twilio integration before the AI agent even picks up.

### Step 2: Database Lookup

The `lookup_caller` function (configured as a tool in `inbound-handler.json`) sends the phone number to an n8n webhook that queries the CRM.

**Query logic:**
1. Search GoHighLevel contacts by phone number
2. Check for the `outbound-contacted` tag
3. If found, pull the contact record including custom fields

**Data retrieved:**
- Contact name
- Company and industry
- Campaign they were part of
- Previous call transcript summary
- Previous call outcome
- Lead score
- Any scheduled follow-ups
- Tags and pipeline stage

### Step 3: Context Injection

If the caller is recognized, the retrieved data is formatted and injected into the AI agent's conversation context. This happens via the `lookup_caller` tool response, which the agent receives as structured data.

**Example context injected:**
```json
{
  "recognized": true,
  "caller_name": "Jane Smith",
  "company": "Acme Dental",
  "industry": "dental",
  "previous_campaign": "dental-outbound-april",
  "previous_call_date": "2025-04-08",
  "previous_call_summary": "Spoke for 3 minutes. Jane was interested in after-hours call handling. Asked about pricing. We offered to send a demo link but she preferred to think about it first. Said to follow up next week.",
  "previous_outcome": "interested_followup",
  "lead_score": 62,
  "previous_objections": ["wanted to think about it", "asked about pricing"],
  "notes": "Decision maker. Practice has 3 front desk staff. Mentioned missing calls during lunch hours."
}
```

### Step 4: Vertical Routing

Based on the prospect's industry, the agent adjusts its conversation approach:

| Industry | Agent Behavior |
|----------|---------------|
| **Dental** | Reference patient calls, appointment scheduling, after-hours coverage |
| **HVAC** | Reference emergency dispatch, seasonal volume spikes, service scheduling |
| **Legal** | Reference intake calls, confidentiality, 24/7 availability |
| **Real Estate** | Reference lead capture, showing scheduling, buyer/seller inquiries |
| **Medical** | Reference patient scheduling, HIPAA compliance, triage |
| **General** | General receptionist behavior, appointment booking, message taking |

The routing is handled entirely within the AI agent's system prompt. The `recommended_agent` field in the lookup response tells the agent which vertical script to follow.

---

## Unknown Caller Handling

If the phone number is not found in the outbound database, the system falls back to standard inbound receptionist behavior:

1. Greet the caller warmly
2. Ask how you can help
3. Answer common questions about services
4. Book appointments if appropriate
5. Collect their information for the CRM
6. Create a new contact record

The caller never knows they were "looked up" -- the experience is seamless either way.

---

## Edge Cases

| Scenario | Handling |
|----------|---------|
| Caller was contacted outbound but opted out | Lookup returns `opted_out: true`. Agent treats as standard inbound, does not reference previous outbound call. |
| Caller was contacted by multiple campaigns | Lookup returns the most recent campaign context. |
| Caller ID is blocked or unavailable | Falls back to unknown caller flow. |
| Caller is recognized but calling about something unrelated | Agent acknowledges the callback but pivots to help with their actual need. |
| Same phone number, different person | Agent asks "Is this [name]?" at the start. If not, switches to unknown caller flow. |

---

## Technical Implementation

### n8n Webhook: `/webhook/lookup-caller`

This webhook receives the phone number and returns the caller context.

**Workflow steps:**
1. Receive phone number from Vapi tool call
2. Query GoHighLevel API: `GET /v1/contacts/lookup?phone={number}`
3. If found, check for `outbound-contacted` tag
4. Pull custom fields (call transcript, lead score, campaign)
5. Format response as structured JSON
6. Return to Vapi (which passes it to the AI agent)

**Response time target:** Under 2 seconds. The caller hears "Just one moment while I pull up your information" during the lookup.

### Data Freshness

The lookup always queries the CRM in real-time to ensure the latest data is used. This means if a human team member updated the contact record between the outbound call and the callback, the AI agent will have the most current information.
