<p align="center">
  <img src="https://img.shields.io/badge/Vapi-Voice%20AI-6C5CE7?style=for-the-badge" alt="Vapi"/>
  <img src="https://img.shields.io/badge/Twilio-Telephony-F22F46?style=for-the-badge&logo=twilio&logoColor=white" alt="Twilio"/>
  <img src="https://img.shields.io/badge/ElevenLabs-Voice%20Synthesis-000000?style=for-the-badge" alt="ElevenLabs"/>
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python"/>
  <img src="https://img.shields.io/badge/n8n-Automation-FF6D5A?style=for-the-badge&logo=n8n&logoColor=white" alt="n8n"/>
  <img src="https://img.shields.io/badge/Cal.com-Scheduling-292929?style=for-the-badge" alt="Cal.com"/>
  <img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"/>
</p>

# AI Outbound Caller

**An AI-powered outbound calling system that makes sales calls to prospects, delivers personalized pitches, handles objections, sends demo links, and books discovery calls -- all autonomously.** When prospects call back, the system recognizes them and picks up right where the conversation left off.

This is not a basic autodialer. It is a full conversational AI agent that adapts to each prospect, handles real objections, and knows when to send a link versus when to book a meeting.

---

## Architecture

```
+------------------+     +------------------+     +------------------+
|  Campaign CSV /  |     |  Campaign Loader |     |   Vapi Platform  |
|  CRM Export      +---->+  (Python Script) +---->+  (Outbound Call) |
+------------------+     +--------+---------+     +--------+---------+
                                  |                        |
                                  |                        v
                         +--------+---------+     +------------------+
                         |  Results Tracker |     | AI Voice Agent   |
                         |  (n8n Workflow)  |<----+ (Outbound Config)|
                         +--------+---------+     +------------------+
                                  |                        |
                    +-------------+-------------+          |
                    |             |             |           |
              +-----v---+  +-----v---+  +------v--+       |
              | Follow   |  | Demo    |  | Book    |       |
              | Up Email |  | Link    |  | Call    |       |
              +----------+  | Sender  |  | Cal.com |       |
                            +---------+  +---------+       |
                                                           |
                                                           v
                                              +-------------------+
                                              | Inbound Handler   |
                                              | (Recognizes       |
                                              |  returning callers|
                                              |  from outbound)   |
                                              +-------------------+
```

```
Outbound Flow:
  Load Prospects --> Initiate Calls via Vapi API --> AI Delivers Pitch
    --> Prospect Engages --> Handle Objections --> Route to Action:
        [1] Send demo link (SMS/email during call)
        [2] Book discovery call (Cal.com integration)
        [3] Flag for human follow-up
        [4] Mark as not interested

Inbound Callback Flow:
  Prospect Calls Back --> Caller ID Lookup --> Match to Outbound Record
    --> Load Previous Context --> Route to Correct Vertical Agent
    --> Continue Conversation with Full History
```

---

## Features

### Outbound Calling
| Feature | Description |
|---------|-------------|
| **AI Pitch Delivery** | Conversational agent that delivers a natural, personalized pitch based on prospect data |
| **Objection Handling** | Trained on common objections with calibrated responses that keep the conversation going |
| **Real-Time Demo Links** | Sends product demo links via SMS or email mid-call when the prospect shows interest |
| **Discovery Call Booking** | Books calls directly on your calendar via Cal.com integration |
| **Campaign Management** | Load prospects from CSV, track call results, manage retry logic |
| **Multi-Vertical Support** | Different pitch scripts and configurations per industry or product line |
| **Do-Not-Call Compliance** | Respects DNC lists and opt-out requests automatically |

### Inbound Callback Recognition
| Feature | Description |
|---------|-------------|
| **Caller ID Matching** | Recognizes inbound callers who were previously contacted outbound |
| **Context Loading** | Loads the full history from the outbound call so the agent picks up where things left off |
| **Vertical Routing** | Routes the callback to the correct agent configuration based on the original campaign |
| **Warm Handoff** | If the prospect called back, they are already interested -- the agent adjusts tone accordingly |
| **Unknown Caller Fallback** | Gracefully handles callers who were not part of an outbound campaign |

### Post-Call Automation
| Feature | Description |
|---------|-------------|
| **Follow-Up Emails** | Automatic personalized email sent after every completed call |
| **CRM Updates** | Call results, transcripts, and next steps pushed to GoHighLevel or your CRM |
| **Lead Scoring** | Each call outcome feeds into the lead scoring pipeline |
| **Campaign Analytics** | Track connection rates, conversion rates, and average call duration per campaign |

---

## Use Cases

- **Service businesses** running outreach to leads who filled out a form but did not book
- **Sales teams** qualifying warm leads before routing to a human closer
- **Appointment-based businesses** recovering no-shows and cancellations
- **Product demos** where the agent can walk prospects through features and send a try-it-now link
- **Re-engagement campaigns** reaching out to past customers with new offers

---

## Project Structure

```
ai-outbound-caller/
  assistant-config/
    outbound-agent.json         # Vapi assistant config for outbound calls
    inbound-handler.json        # Vapi assistant config for inbound callbacks
  workflows/
    outbound-campaign.md        # Outbound campaign workflow documentation
    caller-recognition.md       # Inbound caller recognition documentation
    demo-link-sender.md         # Demo link automation documentation
  scripts/
    campaign-loader.py          # Python script to load CSVs and initiate calls
  .env.example                  # Environment variable template
  README.md                     # This file
```

---

## Quick Start

### Prerequisites

- **Vapi account** with API access
- **Twilio account** with an outbound-capable phone number
- **ElevenLabs account** for custom voice synthesis
- **Cal.com account** for appointment booking
- **Python 3.10+** for the campaign loader script
- **n8n instance** for post-call automation workflows

### Setup

1. **Clone this repository**
   ```bash
   git clone https://github.com/TRivers01/ai-outbound-caller.git
   cd ai-outbound-caller
   ```

2. **Configure environment variables**
   ```bash
   cp .env.example .env
   # Edit .env with your actual credentials
   ```

3. **Install Python dependencies**
   ```bash
   pip install requests python-dotenv
   ```

4. **Configure the outbound agent**
   - Edit `assistant-config/outbound-agent.json` with your pitch script
   - Upload to Vapi via their dashboard or API
   - Note the assistant ID

5. **Configure the inbound handler**
   - Edit `assistant-config/inbound-handler.json` with your callback routing logic
   - Upload to Vapi and assign to your inbound phone number

6. **Run a campaign**
   ```bash
   python scripts/campaign-loader.py --csv prospects.csv --assistant-id asst_your_id
   ```

---

## Campaign CSV Format

The campaign loader expects a CSV with these columns:

| Column | Required | Description |
|--------|----------|-------------|
| `name` | Yes | Prospect's full name |
| `phone` | Yes | Phone number (E.164 format: +1234567890) |
| `email` | No | Email address for follow-up |
| `company` | No | Company name for personalization |
| `industry` | No | Industry vertical for pitch customization |
| `notes` | No | Any context to inject into the AI prompt |
| `source` | No | Lead source for tracking |

Example:
```csv
name,phone,email,company,industry,notes,source
Jane Smith,+15551234567,jane@acme.com,Acme Dental,dental,Filled out pricing form last week,website
Bob Johnson,+15559876543,bob@coolhvac.com,Cool HVAC,hvac,Attended webinar on April 5,webinar
```

---

## Configuration

### Outbound Agent Customization

The outbound agent system prompt in `assistant-config/outbound-agent.json` controls:

- **Opening line** -- How the agent introduces itself
- **Pitch structure** -- Key value propositions and talking points
- **Objection responses** -- Pre-trained responses to common pushback
- **Call-to-action** -- What the agent tries to achieve (book a call, send a demo, etc.)
- **Compliance** -- DNC handling, opt-out language, call-time restrictions

### Inbound Handler Customization

The inbound handler in `assistant-config/inbound-handler.json` controls:

- **Caller recognition** -- How the system identifies returning callers
- **Context loading** -- What previous call data to inject
- **Routing logic** -- Which vertical agent handles the callback
- **Fallback behavior** -- What happens when an unknown caller reaches the inbound line

---

## Tech Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Voice AI Platform | Vapi | Manages AI voice agents, handles telephony |
| Telephony | Twilio | Provides phone numbers and call routing |
| Voice Synthesis | ElevenLabs | Natural-sounding AI voice for outbound calls |
| Scheduling | Cal.com | Books discovery calls and demos |
| Automation | n8n | Post-call workflows, CRM updates, follow-ups |
| CRM | GoHighLevel | Stores contacts, tracks pipeline, manages campaigns |
| Campaign Script | Python | Loads prospects and initiates outbound calls |
| AI Model | OpenAI GPT-4 | Powers conversation intelligence and objection handling |

---

## Compliance

This system is designed with compliance in mind:

- **DNC list checking** -- Prospects are checked against do-not-call lists before dialing
- **Opt-out handling** -- The agent immediately stops and marks the prospect if they request removal
- **Call time restrictions** -- Calls are only placed during permitted hours (configurable per timezone)
- **Recording disclosure** -- The agent discloses call recording at the start of each call
- **Consent management** -- All consent signals are logged and tracked

Always consult with a legal professional to ensure your outbound calling practices comply with TCPA, state-specific regulations, and any applicable laws in your jurisdiction.

---

## License

This project is licensed under the MIT License.

---

<p align="center">
  <strong>Built by a Certified Prompt Engineer</strong><br/>
  <a href="https://www.upwork.com/freelancers/~01e9b2e07e5e8e3c0d">Hire me on Upwork</a> |
  <a href="https://github.com/TRivers01">GitHub</a>
</p>
