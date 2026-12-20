# GridPilot — Product & Engineering Specification (`spec.md`)

**Version:** 1.0.0  
**Status:** Draft (Pre-Scaffold)  
**Domain:** Energy Economics, Tariff Optimization & Smart-Meter Analytics  
**Target Users:** Indian households, PGs/hostels, apartment RWAs, and small commercial establishments (SMEs)

---

## 1. Problem Statement

Electricity consumers regularly overpay because utility billing combines progressive tiered slabs, fixed demand charges, fuel adjustment surcharges, taxes, and Time-of-Day (ToD) multipliers. Most users cannot answer four concrete questions:

1. *Why* did this month's bill jump compared to last month?
2. Which specific appliances or idle overnight loads are pushing consumption into higher billing slabs?
3. How much money can be saved by shifting flexible loads (EV charging, water pumps, washing machines, geysers) into off-peak or solar-generation hours?
4. Given roof area, budget, and actual consumption curves, does a rooftop solar + battery system pay back—and under what sensitivity assumptions?

**GridPilot** solves this with a deterministic billing, anomaly, and scheduling engine paired with strict data-provenance tracking and grounded multilingual action plans.

---

## 2. Core Principles & Non-Goals

### Design Principles
- **Math Before Language:** Every rupee figure, kWh projection, payback period, and slab boundary is computed by deterministic, unit-tested code. LLMs never calculate or invent numbers.
- **Radical Provenance:** Every numeric metric rendered in the UI carries an explicit provenance badge distinguishing verified tariff schedules, deterministic computations, model estimates, and user-supplied assumptions.
- **Configurable Regions (No Hardcoded Tariffs):** Utility tariffs change regularly and vary by state/DISCOM. Rates live in versioned, date-stamped JSON tariff packs with source URLs—not hardcoded constants.
- **Actionable Over Raw Charts:** Outputs translate complex load curves into ranked rupee-saving actions with effort level and confidence ranges.

### Explicit Non-Goals (MVP)
- Not an IoT hardware/smart-plug manufacturer (works with CSV meter exports, manual bill inputs, and appliance profiles).
- Not a live grid trading or automated relay control platform (human-in-the-loop recommendations only).
- Not a general-purpose energy chatbot.

---

## 3. High-Level Architecture

```text
[ User Inputs: Bill Values / Meter CSV / Appliance Profiles / Roof Area ]
                                    │
                                    ▼
[ Ingestion & Validation Layer ] ──(Schema Validation + Unit Normalization)
                                    │
        ┌───────────────────────────┼───────────────────────────┐
        ▼                           ▼                           ▼
[ Tariff & Billing Engine ]  [ Anomaly Detector ]     [ Solar & ROI Engine ]
(Versioned JSON Slab Packs)  (Rolling Median / Z-Score) (Hourly Irradiance + Net Metering)
        │                           │                           │
        └───────────────────────────┼───────────────────────────┘
                                    ▼
                 [ Constraint-Based Load Scheduler ]
                 (Peak/Off-Peak Shifting + User Windows)
                                    │
                                    ▼
              [ Provenance Ledger + Evidence Pack Builder ]
       (Every value tagged: VERIFIED | COMPUTED | ESTIMATE | USER_INPUT)
                                    │
                                    ▼
               [ Grounded Multilingual Advisory Service ]
         (Reads ONLY Evidence Pack -> EN / HI / KN / MR Action Briefs)
                                    │
                                    ▼
            [ Interactive Dashboard & Exportable Savings Report ]