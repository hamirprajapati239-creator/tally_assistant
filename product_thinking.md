# TallyAI — Product Thinking Document

---

## Part 1 — Understanding the Problem

### Who are the target users?

Small and mid-sized business owners who use Tally for accounting — typically founders, business owners, or finance managers who aren't financial analysts. They know their business but struggle to extract insights from their own data without help from an accountant or a technical person.

### Problems they face today

Tally stores everything but surfaces nothing. To answer even a basic question like "which customers owe me money?", a user has to know which report to open, filter it correctly, and then make sense of rows of numbers. Most users just don't bother — they wait for their CA to tell them at month end, by which point the information is too old to act on.

The workflow is broken in three ways:
1. **Access** — getting the data out requires exporting to Excel, which most non-tech users do inconsistently or incorrectly
2. **Analysis** — once in Excel, building a pivot or formula to answer a question requires skills most business owners don't have
3. **Speed** — the whole process takes 30–60 minutes for something that should take 10 seconds

### MVP Definition

**Must-have (core value delivery):**
- Upload CSV / Excel exports from Tally
- Natural language question interface: ask anything about the data
- Answer common queries: total sales, top customers, outstanding invoices, monthly trends, GST
- View and search the raw uploaded data
- Query history so users can revisit past answers

**Nice-to-have (makes it stickier):**
- Auto-detect column types so users don't need to configure anything
- Basic charts (bar, line) alongside tabular answers
- Support for multiple files / date ranges side by side
- Simple scheduled reports — "email me monthly sales every Monday"
- Export answers to PDF or Excel

**Future (post-PMF):**
- Direct Tally API / XML sync (removes the export step entirely)
- Multi-user accounts with role-based access
- Anomaly detection: "your expenses jumped 40% in March — here's why"
- Comparison mode: "how does this quarter compare to last year?"
- WhatsApp bot interface for owners who don't open laptops

**Prioritization rationale:**  
I focused the MVP on the upload-and-ask loop because that's the core insight: removing the "how do I even get this data?" friction. Charts and multi-file support add value but aren't needed to validate whether people find the AI answers useful. Everything in the "future" list requires either deeper Tally integration or significant infrastructure — neither is needed to learn.

---

### Discovery Questions

Before building, I'd want answers to these from founders or early users:

1. How often do you currently look at your sales/financial data? Daily, weekly, or only when something goes wrong?
2. When you have a question about your business numbers, who do you call or what do you do first?
3. Have you tried exporting from Tally before? What stopped you or what was confusing about it?
4. What's the one number you wish you could see instantly every morning?
5. Do multiple people at your company need access to these reports, or is it just you?
6. How comfortable are you using software on a laptop vs a phone? (This affects whether we build a web app or a WhatsApp bot first)
7. Are you using Tally Prime, Tally ERP 9, or something else? (Different versions export differently)
8. What's a business decision you made recently where better data would have helped?
9. How much would you pay per month for a tool that saves you 2 hours a week on financial reporting?
10. If this tool gave you a wrong answer, what would the consequences be? (Helps us understand how much accuracy matters vs speed)
11. Do you have a CA or accountant who currently handles reports? Would they use this, or would it replace them in your workflow?
12. What's your biggest fear about trusting an AI with your financial data?

---

## Part 2 — Solution Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        USER                                 │
│              (Browser — any device)                         │
└────────────────────────┬────────────────────────────────────┘
                         │ HTTP
┌────────────────────────▼────────────────────────────────────┐
│                   Django Web App                            │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────────┐ │
│  │ Upload View │  │  Data View   │  │    Ask / Query     │ │
│  │ (CSV/Excel) │  │ (table +     │  │    View            │ │
│  └──────┬──────┘  │  search)     │  └────────┬───────────┘ │
│         │         └──────────────┘           │             │
└─────────┼─────────────────────────────────────┼────────────┘
          │                                     │
┌─────────▼──────────────┐         ┌────────────▼────────────┐
│   File Storage         │         │    AI Engine             │
│   (media/uploads/)     │◄────────│  (ai_engine.py)          │
│   .csv / .xlsx files   │  loads  │                          │
└────────────────────────┘  with   │  pandas operations:      │
                            pandas │  • group by customer     │
┌────────────────────────┐         │  • sum by period         │
│   SQLite Database      │         │  • filter by status      │
│                        │         │  • date range queries    │
│  DataFile (metadata)   │         │  • column auto-detect    │
│  QueryLog (history)    │         └──────────────────────────┘
└────────────────────────┘

           Tally Data Flow
           ──────────────
           Tally → Export → CSV/Excel → Upload → Parsed by pandas → Answered by AI
```

**Key architecture decisions:**

- **Django + SQLite**: Right for a prototype. No infra overhead, runs locally, easy to hand off. SQLite handles dozens of users fine; swap to Postgres when needed.
- **Rule-based AI engine over LLM**: For this use case, 90% of questions map to 8–10 pandas operations. A deterministic engine is faster, cheaper, and more reliable than calling GPT for every query. An LLM layer can be added later for edge cases.
- **File-based storage for raw data**: Storing each row as a DB record would be premature. pandas reads the file on each query — fast enough for files under 100k rows, and avoids a complex ETL pipeline at this stage.
- **Column auto-detection**: Tally exports don't have standardized column names. The engine uses fuzzy candidate matching so it works out of the box with any export format.

---

## Part 4 — Product Ownership

### Problems I'd expect when 100 companies start using this

**1. Data quality / column detection failures (most common, earliest)**  
Every company's Tally export looks different — some have merged header rows, some use Hindi column names, some export totals rows that corrupt aggregates. The AI engine will give wrong answers for malformed files. I'd add a "column mapping" screen where users can confirm which column is "Amount" vs "GST" before querying.

**2. File size and slow queries**  
A company with 5 years of daily transactions might upload a 200k-row file. pandas on a single thread will be slow. Fix: cap file size at 50k rows for MVP, add a background job queue (Celery) when needed.

**3. Confused users who don't know what to ask**  
Most business owners have never typed a natural language query into software before. They'll just stare at the input box. Fix: pre-populated question buttons based on detected columns (already built), plus a short 60-second onboarding video.

**4. Wrong answers users trust blindly**  
If someone makes a business decision based on a wrong sum, it damages trust irreversibly. Fix: always show the source data below the answer so users can cross-check; add a "how I calculated this" tooltip.

**5. Cost if we add an LLM layer**  
At 100 companies × 20 queries/day, an OpenAI-based approach would cost ~$500–800/month. Rule-based engine costs $0. Keep the rule-based engine as default; add LLM only for queries it can't handle.

### Top 5 improvement priorities

1. **Column mapping UI** — wrong column detection breaks the whole product; fix this before anything else
2. **Direct Tally XML sync** — removing the manual export step eliminates the biggest point of friction
3. **Scheduled email reports** — "send me Monday morning summary" is the feature that creates weekly habits and reduces churn
4. **Multi-file comparison** — "compare Q1 2024 vs Q1 2025" is the second most common business question after totals
5. **Mobile-friendly / WhatsApp bot** — most SME owners in India run their business from their phone, not a laptop

---

## Bonus — Acquiring First 50 Paying Customers (Zero Budget)

**The insight**: Tally users are densely clustered in specific communities — CA WhatsApp groups, Tally user forums, local CA offices. One right person in the right group can reach 200 potential customers overnight.

**What I'd actually do:**

Start with 10 CAs (chartered accountants). They each serve 20–40 SME clients and are constantly asked "can you just send me my sales numbers?". A tool that saves them 30 minutes per client per month is a tool they'll recommend themselves. Give them free access, let them white-label it for their clients, and let them charge a small markup. This creates a distribution channel, not just customers.

Post a live demo in 3 Tally user groups on Telegram/WhatsApp with a 90-second screen recording showing "I asked it my total GST and it answered in 3 seconds." Don't sell — just show the thing working. Include a link for free trial, no signup friction.

Find 5 SMEs from the CA's client list who are willing to test it publicly. For each, document a specific problem it solved (e.g., "found ₹1.2L in uncollected invoices in 10 minutes"). These become case studies shared in those same Telegram groups.

Target is 10 CAs × 5 SME clients each = 50 paying customers, with CAs as the ongoing distribution channel. Pricing: ₹999/month per company, with CAs getting 20% referral credit.

---

*Architecture diagram is embedded above as an ASCII diagram in the Solution Design section.*
