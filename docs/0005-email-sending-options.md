# Email Sending Options for POS2 System

> **Research / options comparison - not an implementation backlog.** Current ops (km0digital primary + optional Gmail fallback): **[0098-smtp-fallback-and-env.md](0098-smtp-fallback-and-env.md)**. Day-to-day Gmail/SMTP setup: **[0056-gmail-setup.md](0056-gmail-setup.md)**. Missing reservation confirmation emails: **[0030-reservation-confirmation-email-troubleshooting.md](0030-reservation-confirmation-email-troubleshooting.md)**. Do not treat provider shopping below as open product work.

## Proton Mail Analysis

### ✅ What Proton Mail Offers

**SMTP Support Available:**
- ✅ SMTP server: `smtp.protonmail.ch`
- ✅ Port: `587` (STARTTLS)
- ✅ Authentication: SMTP tokens (app-specific passwords)
- ✅ Zero-access encryption (emails encrypted at rest)
- ✅ Privacy-focused (Swiss-based, no tracking)

### ⚠️ Limitations for Transactional Emails

1. **Requires Paid Plan**
   - Free accounts don't have SMTP access
   - Need Proton Mail Plus or Business plan (~€4-8/month)

2. **Requires Custom Domain**
   - Must have your own domain configured
   - Need to set up SPF, DKIM, DMARC records

3. **No API Access**
   - Only SMTP (not REST API)
   - Slower than API-based services
   - No webhooks or real-time analytics

4. **Sending Limits**
   - Lower limits than dedicated transactional services
   - Not optimized for high-volume sending

5. **No Email Templates**
   - Must build templates yourself
   - No template management system

6. **No Delivery Analytics**
   - Limited tracking of delivery, opens, clicks
   - No bounce/complaint handling

### 📋 Setup Requirements

If using Proton Mail SMTP:

1. **Proton Account Setup:**
   ```
   - Sign up for Proton Mail Plus/Business
   - Add custom domain (e.g., pos2.yourdomain.com)
   - Configure DNS records (SPF, DKIM, DMARC)
   ```

2. **Generate SMTP Token:**
   ```
   Settings > IMAP/SMTP > SMTP tokens > Generate token
   - Name: "POS2 System"
   - Email: your-email@yourdomain.com
   - Save the token (this is your SMTP password)
   ```

3. **Configuration:**
   ```env
   SMTP_HOST=smtp.protonmail.ch
   SMTP_PORT=587
   SMTP_USER=your-email@yourdomain.com
   SMTP_PASSWORD=<generated_smtp_token>
   SMTP_USE_TLS=true
   EMAIL_FROM=noreply@yourdomain.com
   ```

---

## Alternative Solutions

### Option 1: Dedicated Transactional Email Services ⭐ **RECOMMENDED**

**Best for:** Production systems, high reliability, analytics

#### A. SendGrid (Twilio)
- **Free Tier:** 100 emails/day forever
- **Paid:** $19.95/month for 50,000 emails
- **Features:**
  - REST API + SMTP
  - Email templates
  - Delivery analytics
  - Webhooks
  - Bounce handling
- **Setup:** Simple API key
- **Best for:** High volume, analytics needed

#### B. Mailgun
- **Free Tier:** 5,000 emails/month (first 3 months), then 1,000/month
- **Paid:** $35/month for 50,000 emails
- **Features:**
  - REST API + SMTP
  - Email validation
  - Webhooks
  - Good deliverability
- **Best for:** Developer-friendly, good API

#### C. AWS SES (Simple Email Service)
- **Free Tier:** 62,000 emails/month (if on EC2)
- **Paid:** $0.10 per 1,000 emails
- **Features:**
  - Very cheap at scale
  - Integrates with AWS
  - SMTP + API
- **Best for:** Already using AWS, high volume

#### D. Resend
- **Free Tier:** 3,000 emails/month
- **Paid:** $20/month for 50,000 emails
- **Features:**
  - Modern API
  - React email templates
  - Good developer experience
- **Best for:** Modern apps, React-based

### Option 2: Domain mailbox SMTP (km0digital) - **current ops primary**

**Best for:** Production when you already have a domain mailbox (e.g. `hello@yourdomain.com`) and want plain SMTP without a third-party transactional API.

**km0digital** hosts domain mail for Satisfecho. The panel exposes:

| Service | Encryption | Host | Port |
| --- | --- | --- | --- |
| SMTP | STARTTLS | `mail.km0digital.com` | **587** (preferred) |
| SMTPS | SSL | `mail.km0digital.com` | 465 |

Prefer **587**. Outbound **465** may be blocked on some networks.

```env
SMTP_HOST=mail.km0digital.com
SMTP_PORT=587
SMTP_USER=hello@yourdomain.com
SMTP_PASSWORD=<mailbox_app_password>
SMTP_USE_TLS=true
EMAIL_FROM=hello@yourdomain.com
EMAIL_FROM_NAME=Your Restaurant
```

Optional Gmail (or other) failover uses `SMTP_FALLBACK_*` / `EMAIL_FALLBACK_FROM` - see **[0098-smtp-fallback-and-env.md](0098-smtp-fallback-and-env.md)**. Do not commit live passwords; use placeholders in docs and `config.env.example`.

**Pros:**
- Uses the real domain From address (better brand alignment than a free Gmail From)
- No per-message API vendor lock-in; same `SMTP_*` keys the app already uses
- Documented primary + fallback layout in ops

**Limitations:**
- Mailbox/provider sending limits apply (not a dedicated high-volume transactional API)
- Deliverability depends on domain DNS (SPF, DKIM, DMARC) and provider reputation
- No built-in SendGrid-style analytics/webhooks unless the panel adds them

### Option 3: SMTP with Gmail/Outlook

**Gmail SMTP:**
```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=<app_password>  # Not regular password!
SMTP_USE_TLS=true
```

**Limitations:**
- ⚠️ Gmail: 500 emails/day limit
- ⚠️ Requires app password (2FA needed)
- ⚠️ Can be marked as spam
- ⚠️ Not ideal as sole production primary (fine as optional `SMTP_FALLBACK_*`)

**Outlook SMTP:**
```env
SMTP_HOST=smtp-mail.outlook.com
SMTP_PORT=587
SMTP_USER=your-email@outlook.com
SMTP_PASSWORD=<password>
SMTP_USE_TLS=true
```

### Option 4: Self-Hosted SMTP (Postfix/Sendmail)

**Pros:**
- ✅ Full control
- ✅ No per-email costs
- ✅ Privacy

**Cons:**
- ❌ Complex setup
- ❌ Deliverability issues (spam filters)
- ❌ Maintenance required
- ❌ IP reputation management

**Not recommended** for production unless you have email expertise.

---

## Recommendation for POS2 System

### **For Development/Testing:**
Use **Gmail SMTP** (free, easy setup):
```env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASSWORD=<app_password>
EMAIL_FROM=your-email@gmail.com
```

### **For Production (current Satisfecho ops):**
Use **km0digital** domain mailbox SMTP as primary (`mail.km0digital.com:587`), with optional Gmail `SMTP_FALLBACK_*`. Details: **[0098-smtp-fallback-and-env.md](0098-smtp-fallback-and-env.md)**.

### **For Production (API vendors - research alternatives):**
Use **SendGrid** or **Resend** if you want analytics, webhooks, and higher volume without a domain mailbox panel:

**SendGrid:**
- Free tier: 100 emails/day
- Good for starting out
- Easy migration later

**Resend:**
- Free tier: 3,000 emails/month
- Modern API
- Better developer experience

### **If Privacy is Critical:**
Use **Proton Mail SMTP**:
- Requires paid plan (~€4-8/month)
- Requires custom domain setup
- More complex but privacy-focused

---

## Implementation Comparison

### Proton Mail SMTP
```python
# Using aiosmtplib
import aiosmtplib

await aiosmtplib.send(
    message,
    hostname="smtp.protonmail.ch",
    port=587,
    username="your-email@yourdomain.com",
    password="<smtp_token>",
    use_tls=True
)
```

### SendGrid API (Recommended)
```python
# Using sendgrid library
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail

message = Mail(
    from_email='noreply@yourdomain.com',
    to_emails='guest@yourrestaurant.com',
    subject='Verify your email',
    html_content='<p>Your verification code: 123456</p>'
)

sg = SendGridAPIClient(api_key=settings.sendgrid_api_key)
response = sg.send(message)
```

### Resend API
```python
# Using resend library
from resend import Resend

resend = Resend(api_key=settings.resend_api_key)

resend.emails.send({
    "from": "noreply@yourdomain.com",
    "to": "guest@yourrestaurant.com",
    "subject": "Verify your email",
    "html": "<p>Your verification code: 123456</p>"
})
```

---

## Cost Comparison

| Service | Free Tier | Paid (50k emails) | Best For |
|---------|-----------|-------------------|----------|
| **km0digital** | Included with domain mailbox | Mailbox plan | Current ops primary (domain From) |
| **SendGrid** | 100/day | $19.95/mo | Production, analytics |
| **Resend** | 3,000/mo | $20/mo | Modern apps |
| **Mailgun** | 1,000/mo | $35/mo | Developer-friendly |
| **AWS SES** | 62k/mo* | $5/mo | AWS users, scale |
| **Proton Mail** | None | €4-8/mo | Privacy-focused |
| **Gmail** | 500/day | Free | Dev / optional fallback |

*If running on EC2

---

## Decision Matrix

### Choose **km0digital** if:
- ✅ You already have a domain mailbox on km0digital (or similar)
- ✅ You want `EMAIL_FROM` on your own domain via SMTP
- ✅ You are fine with SMTP only (no vendor analytics API)
- ✅ You want the layout documented in **[0098](0098-smtp-fallback-and-env.md)** (primary + optional fallback)

### Choose **SendGrid/Resend** if:
- ✅ You want easy setup
- ✅ You need analytics
- ✅ You want reliable delivery at higher volume
- ✅ You prefer an API over a mailbox panel

### Choose **Proton Mail** if:
- ✅ Privacy is top priority
- ✅ You have custom domain
- ✅ You're okay with SMTP only
- ✅ You don't need high volume

### Choose **Gmail SMTP** if:
- ✅ Just for development/testing
- ✅ Low volume (< 500/day)
- ✅ Quick setup needed
- ✅ Or as optional `SMTP_FALLBACK_*` behind a domain primary

---

## Recommended Implementation Plan

### Phase 1: Development
```env
# config.env
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-dev-email@gmail.com
SMTP_PASSWORD=<gmail_app_password>
EMAIL_FROM=your-dev-email@gmail.com
```

### Phase 2: Production (Choose One)

**Option A: km0digital domain mailbox (current ops)**
```env
SMTP_HOST=mail.km0digital.com
SMTP_PORT=587
SMTP_USER=hello@yourdomain.com
SMTP_PASSWORD=<mailbox_app_password>
SMTP_USE_TLS=true
EMAIL_FROM=hello@yourdomain.com
EMAIL_FROM_NAME=POS2 System
# Optional failover - see 0098-smtp-fallback-and-env.md
# SMTP_FALLBACK_HOST=smtp.gmail.com
# SMTP_FALLBACK_PORT=587
# SMTP_FALLBACK_USER=your-fallback@gmail.com
# SMTP_FALLBACK_PASSWORD=<gmail_app_password>
# SMTP_FALLBACK_USE_TLS=true
```

**Option B: SendGrid**
```env
SENDGRID_API_KEY=SG.xxxxx
EMAIL_FROM=noreply@yourdomain.com
EMAIL_FROM_NAME=POS2 System
```

**Option C: Resend**
```env
RESEND_API_KEY=re_xxxxx
EMAIL_FROM=noreply@yourdomain.com
```

**Option D: Proton Mail**
```env
SMTP_HOST=smtp.protonmail.ch
SMTP_PORT=587
SMTP_USER=your-email@yourdomain.com
SMTP_PASSWORD=<proton_smtp_token>
EMAIL_FROM=noreply@yourdomain.com
```

---

## Questions for You

1. **Priority:**
   - [ ] Domain mailbox / current ops (choose km0digital + optional Gmail fallback)
   - [ ] Privacy (choose Proton Mail)
   - [ ] Ease of use / analytics (choose SendGrid/Resend)
   - [ ] Cost (choose AWS SES or Gmail for dev)

2. **Volume:**
   - [ ] Low (< 1,000/month) - Any service works
   - [ ] Medium (1,000-10,000/month) - km0digital or SendGrid/Resend
   - [ ] High (> 10,000/month) - AWS SES or a transactional API

3. **Custom Domain:**
   - [ ] Yes, have domain + mailbox - Prefer km0digital (or Proton)
   - [ ] No, need to set up - Use SendGrid/Resend first

4. **Analytics Needed:**
   - [ ] Yes - SendGrid/Resend
   - [ ] No - km0digital / Proton Mail OK

---

## Final Recommendation

**For POS2 System (aligned with current ops):**

1. **Production:** **km0digital** SMTP (`mail.km0digital.com:587`) as primary; optional Gmail `SMTP_FALLBACK_*` - see **[0098-smtp-fallback-and-env.md](0098-smtp-fallback-and-env.md)**
2. **Local development:** Gmail SMTP or the same km0digital credentials in private `config.env` (never commit secrets)
3. **If you need vendor analytics / very high volume:** evaluate SendGrid or Resend as an alternative primary (research options above; not a required migration)

This gives you:
- ✅ Domain-aligned From address
- ✅ Documented primary + fallback env layout
- ✅ Gmail still available for dev or failover
- ✅ Clear comparison if you later shop API vendors

---

Research options above are for comparison only. Day-to-day setup stays in **[0098](0098-smtp-fallback-and-env.md)** and **[0056](0056-gmail-setup.md)**.
