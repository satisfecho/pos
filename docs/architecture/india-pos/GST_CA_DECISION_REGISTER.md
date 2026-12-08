# GST CA Decision Register

**Purpose:** Record written Chartered Accountant approvals required before M3 implementation begins.
**Status:** Awaiting CA responses
**Date:** 2026-12-09
**Branch:** `india-pos-development`

---

## Pilot-Blocking Questions (Must Have Written Answers)

The following five questions **block all GST implementation**. No tax invoice may be issued until written CA evidence is recorded.

| ID | Question | Why It Blocks | Required Evidence Format | Status |
|----|----------|---------------|--------------------------|--------|
| **GST-01** | What is the applicable GST rate for the restaurant's food and beverage service, including whether ITC is claimed? | Wrong rate on every invoice; calculator cannot compute | Rate schedule with SAC code, effective date, ITC position (claimed/not claimed), CA signature + registration number | ⏳ Pending |
| **GST-02** | What are the correct SAC or HSN codes for prepared food, beverages, and any packaged goods sold? | Wrong classification in HSN reports; rate bundle mapping fails | SAC for restaurant service + HSN list for packaged goods (if any), with rate % for each, CA signature | ⏳ Pending |
| **GST-03** | What is the place of supply for dine-in, takeaway, and delivery in the restaurant's state? | Wrong CGST/SGST vs IGST split on every invoice | Written confirmation of intra-state treatment for stated service types (dine-in, takeaway, delivery), CA signature | ⏳ Pending |
| **GST-04** | What invoice series and numbering format is compliant, and is the POS receipt the tax invoice? | Invalid invoices; numbering may be rejected by authorities | Approved number format (prefix/FY/width), FY label convention, statement that POS receipt = tax invoice, CA signature | ⏳ Pending |
| **GST-08** | How are discounts treated: pre-supply (reduce taxable value) vs post-supply (credit note)? | Wrong taxable value; credit note reporting period errors | Rule for pre-supply vs post-supply discounts, credit-note reporting period rule, CA signature | ⏳ Pending |

---

## Feature-Blocking Questions (Can Proceed With Feature Disabled)

These questions block specific features. The core pilot can proceed with the feature explicitly disabled.

| ID | Question | Feature Blocked | Can Exclude? | Required Evidence | Status |
|----|----------|-----------------|--------------|-------------------|--------|
| **GST-05** | Is a dynamic or static B2C QR required at the restaurant's turnover? | Receipt QR block | Yes -- with written confirmation not required at this turnover | Turnover threshold applicability statement, CA signature | ⏳ Pending |
| **GST-06** | Is the restaurant eligible for composition scheme, and must it be blocked? | Composition mode | Yes -- pilot supports regular scheme only | Confirmation restaurant is not/will not be in composition during pilot, CA signature | ⏳ Pending |
| **GST-07** | Is a service charge levied, and what is its GST treatment? | Service charge line | Yes -- service charge disabled | Statement on applicability and tax base if applicable, CA signature | ⏳ Pending |
| **GST-09** | Is per-invoice rupee round-off acceptable? | Document round-off | Yes -- if CA accepts per-invoice round-off | Written acceptance of per-invoice rupee round-off, CA signature | ⏳ Pending |
| **GST-10** | What is the e-invoice threshold and timeline for this restaurant? | E-invoice submission | Yes -- no e-invoice code in pilot | Threshold and timeline statement, CA signature | ⏳ Pending |
| **GST-11** | What is the record retention period and format? | Retention policy | Yes -- operator policy, not code | Retention period and acceptable format, CA signature | ⏳ Pending |
| **GST-12** | How are tips, delivery fees, and packaging charges treated for tax? | Charges model | Yes -- disabled or untaxed per answer | Tax-base statement per charge type, CA signature | ⏳ Pending |
| **GST-13** | Is split-bill per-leg invoicing acceptable, or is one invoice per order required? | Per-leg invoicing | Yes -- one invoice per order is pilot default | Statement on split-bill invoicing, CA signature | ⏳ Pending |
| **GST-14** | What are the credit note time limits and reporting period rules? | Credit-note reporting | Partly -- pilot can restrict cancellation to same business day/period | Time limit and reporting-period rule, CA signature | ⏳ Pending |

---

## Evidence Requirements

For each answer, the following must be provided in writing (email or letter):

1. **CA Identification** -- Full name, firm name, ICAI registration number
2. **Client Identification** -- Restaurant legal name, GSTIN, state
3. **Question Reference** -- GST-XX ID from this register
4. **Clear Answer** -- Unambiguous statement addressing the specific question
5. **Effective Date** -- Date from which the answer applies
6. **CA Signature** -- Digital or physical signature with date
7. **Supporting References** -- Relevant GST Act section, notification, or circular number where applicable

---

## Recording Format

⚠️ **IMPORTANT:** The examples below are **illustrative only** -- they show the expected answer format for the CA. They are **NOT authoritative defaults** and **MUST NOT** be copied into `config.env` or any production configuration unless explicitly confirmed by signed CA evidence.

Answers will be recorded in the installation's `config.env` (or a dedicated `gst_ca_decisions.json`):

```env
# GST CA Decisions (populated from written evidence ONLY)
# ⚠️ DO NOT UNCOMMENT UNLESS SUPPORTED BY SIGNED CA EVIDENCE
# GST_CA_GST01_RATE_SCHEDULE="5% food, 18% beverages; ITC claimed; eff 2026-04-01; CA: [Name], Reg#[XXXXX]"
# GST_CA_GST02_HSN_SAC="SAC 996331 restaurant service 5%; HSN 2106 beverages 18%; CA: [Name], Reg#[XXXXX]"
# GST_CA_GST03_PLACE_OF_SUPPLY="Dine-in & takeaway: intra-state (restaurant location); Delivery: intra-state (delivery address); CA: [Name], Reg#[XXXXX]"
# GST_CA_GST04_INVOICE_FORMAT="INV/YYYY-YYYY/NNNN (4-digit); FY Apr-Mar; POS receipt = tax invoice; CA: [Name], Reg#[XXXXX]"
# GST_CA_GST08_DISCOUNT_TREATMENT="Pre-supply discounts reduce taxable value; post-supply = credit note in same period; CA: [Name], Reg#[XXXXX]"
```

And for feature-blocking questions (if excluded):

```env
# GST_CA_GST05_B2C_QR="Not required below ₹50Cr turnover; CA: [Name], Reg#[XXXXX]"
# GST_CA_GST06_COMPOSITION="Not eligible / not opted; CA: [Name], Reg#[XXXXX]"
# GST_CA_GST07_SERVICE_CHARGE="Not levied; CA: [Name], Reg#[XXXXX]"
# GST_CA_GST09_ROUND_OFF="Per-invoice rupee round-off accepted; CA: [Name], Reg#[XXXXX]"
# GST_CA_GST10_EINVOICE="Threshold ₹100Cr; not applicable; CA: [Name], Reg#[XXXXX]"
# GST_CA_GST11_RETENTION="8 years from end of FY; digital + physical; CA: [Name], Reg#[XXXXX]"
# GST_CA_GST12_CHARGES="Tips not taxable; delivery fees taxable; packaging bundled; CA: [Name], Reg#[XXXXX]"
# GST_CA_GST13_SPLIT_BILL="One invoice per order required; CA: [Name], Reg#[XXXXX]"
# GST_CA_GST14_CREDIT_NOTE="Time limit: same FY; reporting period = issue period; CA: [Name], Reg#[XXXXX]"
```

---

## Validation Checklist

Before M3 implementation begins, verify:

- [ ] All 5 pilot-blocking questions have recorded answers
- [ ] Each answer includes CA name, firm, ICAI registration number
- [ ] Each answer includes effective date
- [ ] Each answer is signed (digital or physical)
- [ ] Answers are stored in installation configuration
- [ ] Feature-blocking questions have explicit "excluded" or "answered" status recorded
- [ ] No unresolved assumption is implemented silently

---

## Escalation Path

If CA cannot provide an answer:

1. Document the reason (e.g., "ambiguous in law," "requires advance ruling")
2. Record the feature as explicitly excluded from pilot
3. Implement explicit "not enabled for this installation" response
4. Revisit in post-pilot phase

**Never** implement a guessed calculation for a blocked feature.

---

**Prepared by:** Senior Software Engineer / Technical Lead  
**CA Contact:** [To be filled]  
**Last Updated:** 2026-12-09