# Demo Link Sender Workflow

How the system automatically sends demo/product links via email or SMS during or after a call.

---

## Overview

When a prospect expresses interest during an outbound or inbound call, the AI agent can send them a demo link in real-time. The prospect receives an SMS or email within seconds while still on the phone, creating an immediate connection between the conversation and the product experience.

---

## How It Works

```
AI Agent Detects Interest
         |
         v
+-------------------+
| Agent calls       |
| send_demo_link    |  (Vapi tool call)
| function          |
+---------+---------+
          |
          v
+-------------------+
| n8n Webhook       |  /webhook/send-demo-link
| receives request  |
+---------+---------+
          |
     +----+----+
     |         |
     v         v
   SMS       Email
     |         |
     v         v
+--------+ +--------+
| Twilio | |SendGrid|
| API    | |/ SMTP  |
+--------+ +--------+
     |         |
     v         v
+-------------------+
| Log to CRM       |
| (tag: demo-sent) |
+-------------------+
```

---

## Trigger Conditions

The AI agent calls the `send_demo_link` function when it detects any of these signals:

| Signal | Example Phrases |
|--------|----------------|
| Direct request | "Can you send me a link?", "I'd like to see it" |
| Interest expression | "That sounds interesting", "Tell me more about how it works" |
| Pricing inquiry followed by openness | "How much?" then "That's reasonable" |
| Comparison shopping | "How does it compare to [competitor]?" |
| Agent's judgment | When the conversation naturally reaches the demo offer point in the pitch |

The agent always asks for confirmation before sending: "Would you like me to text you a link right now so you can check it out?"

---

## Delivery Methods

### SMS (Primary)

SMS is the preferred delivery method during live calls because:
- The prospect can see it immediately on their phone
- No email checking required
- Higher open rates (98% for SMS vs 20% for email)
- Creates a text thread for future follow-up

**SMS message format:**
```
Hi {prospect_name}! Here's the demo link we discussed:
{demo_url}

Check it out at your convenience. Reply to this text anytime if you have questions.

- {agent_name}, {business_name}
```

### Email

Email is used when:
- The prospect prefers email
- The prospect provides an email but not their phone number
- A more detailed overview is needed alongside the link

**Email includes:**
- Personalized subject line referencing the call
- Brief recap of what was discussed
- Demo link with clear CTA button
- Contact information for follow-up
- Unsubscribe option

---

## Demo Link Configuration

The demo link can be configured per campaign or per vertical:

| Vertical | Demo Link | Description |
|----------|-----------|-------------|
| General | `https://yourdomain.com/demo` | General product demo |
| Dental | `https://yourdomain.com/demo/dental` | Dental-specific demo |
| HVAC | `https://yourdomain.com/demo/hvac` | HVAC-specific demo |
| Legal | `https://yourdomain.com/demo/legal` | Legal-specific demo |
| Custom | Configured per campaign | Campaign-specific landing page |

Links include UTM tracking parameters:
```
https://yourdomain.com/demo/dental?utm_source=outbound-call&utm_campaign={campaign_id}&utm_content={call_id}
```

---

## n8n Workflow: Send Demo Link

### Webhook Input

The Vapi tool call sends this payload to the n8n webhook:

```json
{
  "delivery_method": "sms",
  "destination": "+15551234567",
  "call_id": "call_abc123",
  "prospect_name": "Jane Smith",
  "prospect_company": "Acme Dental",
  "industry": "dental",
  "campaign_id": "dental-outbound-april"
}
```

### Workflow Steps

1. **Receive webhook** -- Parse the incoming request
2. **Select demo URL** -- Choose the correct demo link based on industry/campaign
3. **Generate tracking link** -- Add UTM parameters and optional link shortening
4. **Send via selected method:**
   - **SMS**: Call Twilio API to send text message
   - **Email**: Send via SendGrid/SMTP with HTML template
5. **Log to CRM** -- Update the contact record:
   - Add `demo-sent` tag
   - Add note with timestamp and delivery method
   - Update custom field `demo_sent_at`
6. **Return success** -- Respond to Vapi so the agent knows the link was sent

### Response to Agent

The webhook returns a confirmation that the agent uses in conversation:

```json
{
  "success": true,
  "method": "sms",
  "message": "Demo link sent successfully via SMS"
}
```

The agent then says something like: "I just sent that over to your phone. You should see it pop up any second."

---

## Post-Send Follow-Up

After a demo link is sent, an automated follow-up sequence is triggered:

| Timing | Action |
|--------|--------|
| Immediately | Demo link delivered (SMS or email) |
| 2 hours later | Follow-up email: "Did you get a chance to check out the demo?" |
| 24 hours later | If demo not viewed: "Just wanted to make sure you got the link" |
| 3 days later | If demo viewed but no action: "What did you think of the demo?" |
| 7 days later | Final follow-up: "Still interested? Happy to answer any questions" |

The follow-up sequence pauses automatically if the prospect:
- Books a discovery call
- Replies to any message
- Opts out
- Is marked as closed in the CRM

---

## Tracking and Analytics

Each demo link is tracked to measure:

| Metric | How It's Tracked |
|--------|-----------------|
| Link delivered | Twilio delivery receipt / SendGrid events |
| Link clicked | UTM parameters + landing page analytics |
| Demo completed | Custom event on demo page |
| Conversion (booked call) | Cal.com booking with matching UTM |
| Time from send to click | Landing page timestamp vs send timestamp |

These metrics feed into the campaign analytics dashboard to measure the effectiveness of the demo send workflow.
