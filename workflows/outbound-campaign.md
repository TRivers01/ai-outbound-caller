# Outbound Campaign Workflow

How prospects are loaded, calls are initiated, results are tracked, and follow-ups are triggered.

---

## Overview

The outbound campaign workflow is a multi-stage process that takes a list of prospects and systematically reaches out to each one via AI-powered phone calls. Every call is tracked, results are logged, and follow-up actions are triggered automatically based on the outcome.

---

## Workflow Stages

### Stage 1: Prospect Loading

Prospects are loaded into the system via the `campaign-loader.py` script. The script accepts a CSV file and processes each row.

```
CSV File --> campaign-loader.py --> Vapi API (create calls)
                |
                +--> Campaign tracker (logged to CRM)
```

**What happens:**
1. Script reads the CSV and validates each row (name, phone required)
2. Phone numbers are checked against the DNC (Do Not Call) list
3. Each valid prospect is queued for an outbound call
4. Call requests are sent to the Vapi API with prospect-specific metadata injected into the system prompt
5. A campaign record is created in the CRM with status "queued"

**Personalization:** Each call includes the prospect's name, company, industry, and any notes from the CSV. These are injected into the AI agent's system prompt so the conversation feels personal, not robotic.

### Stage 2: Call Initiation

Calls are initiated through the Vapi API. The system respects rate limits and calling windows.

**Calling rules:**
- Calls are only placed between 9 AM and 8 PM in the prospect's local timezone
- Maximum 1 concurrent call per campaign (configurable)
- 30-second minimum gap between calls
- Retry logic: if a call fails to connect, retry up to 2 times with a 15-minute delay

**Call flow:**
1. Vapi creates an outbound call to the prospect's phone number
2. The AI agent (configured in `outbound-agent.json`) handles the conversation
3. The agent follows the pitch framework, handles objections, and routes to the appropriate action
4. When the call ends, Vapi fires a webhook to the n8n workflow

### Stage 3: Result Tracking

An n8n workflow receives the webhook from Vapi when each call ends and processes the results.

```
Vapi Webhook --> n8n Workflow --> Parse Results --> Update CRM
                                      |
                                      +--> Trigger Follow-Up Actions
```

**Data captured per call:**
- Call duration
- Call outcome (connected, voicemail, no answer, busy, declined)
- Full transcript
- AI-detected intent and sentiment
- Actions taken during the call (demo sent, call booked, opted out)
- Recording URL

**CRM updates:**
- Contact record updated with call notes and transcript
- Pipeline stage adjusted based on outcome
- Tags applied (e.g., "outbound-contacted", "demo-sent", "callback-scheduled")
- Next follow-up task created

### Stage 4: Follow-Up Triggers

Based on the call outcome, different follow-up actions are triggered automatically.

| Outcome | Follow-Up Action | Timing |
|---------|-----------------|--------|
| **Connected, interested** | Send demo link + follow-up email | Immediately |
| **Connected, booked call** | Send calendar confirmation + reminder | Immediately + 24hr before |
| **Connected, not now** | Add to nurture sequence | 3 days later |
| **Connected, not interested** | Mark as closed-lost, no further outreach | Immediately |
| **Voicemail** | Send follow-up SMS + email | 1 hour after |
| **No answer** | Retry call | 4 hours later, max 2 retries |
| **Busy** | Retry call | 2 hours later |
| **Opted out** | Remove from all lists, log compliance record | Immediately |

---

## Campaign Configuration

### Campaign Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `max_concurrent_calls` | 1 | Maximum simultaneous calls |
| `call_gap_seconds` | 30 | Minimum seconds between calls |
| `max_retries` | 2 | Maximum retry attempts for failed connections |
| `retry_delay_minutes` | 15 | Minutes to wait before retrying |
| `calling_hours_start` | 09:00 | Earliest time to call (local timezone) |
| `calling_hours_end` | 20:00 | Latest time to call (local timezone) |
| `voicemail_detection` | true | Attempt to detect voicemail |
| `leave_voicemail` | false | Leave an AI voicemail if detected |

### Campaign Tracking Fields

Each campaign tracks:
- Total prospects loaded
- Calls attempted
- Calls connected
- Demos sent
- Calls booked
- Opt-outs
- Average call duration
- Connection rate (connected / attempted)
- Conversion rate (booked / connected)

---

## Error Handling

| Error | Action |
|-------|--------|
| Invalid phone number | Skip prospect, log error, continue campaign |
| Vapi API rate limit | Pause 60 seconds, retry |
| Vapi API error | Log error, retry up to 3 times |
| Webhook delivery failure | n8n retries automatically (configure retry in n8n settings) |
| CRM update failure | Log to error queue, alert via Slack, retry in 5 minutes |

---

## Monitoring

Campaign progress can be monitored via:
1. **CRM dashboard** -- Filter contacts by campaign tag to see real-time results
2. **n8n execution log** -- View each workflow execution for debugging
3. **Campaign summary** -- The loader script outputs a summary after all calls are queued
4. **Slack notifications** -- Optional Slack alerts for high-value outcomes (hot lead, demo booked)
