# Rxify — Intelligent Healthcare & Prescription Ecosystem

<div align="center">

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.3-61DAFB?style=for-the-badge&logo=react&logoColor=black)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?style=for-the-badge&logo=typescript&logoColor=white)](https://www.typescriptlang.org)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org)
[![Google Gemini Vision](https://img.shields.io/badge/AI-Gemini%20Vision%20OCR-4285F4?style=for-the-badge&logo=google&logoColor=white)](https://aistudio.google.com)
[![RxNorm](https://img.shields.io/badge/Ontology-RxNorm%20Clinical-10B981?style=for-the-badge)](https://www.nlm.nih.gov/research/umls/rxnorm/)
[![License](https://img.shields.io/badge/License-MIT-blue?style=for-the-badge)](LICENSE)

<br/>

### **A Connected, Multimodal Clinical Ecosystem Uniting Patients, Physicians, Hospitals, and Dispensaries into an Auditable, Zero-Latency Healthcare Loop.**

[Executive Summary](#-executive-summary) • [The Clinical Crisis](#-the-clinical-crisis-in-prescription-delivery) • [System Architecture](#-system-architecture) • [Product Portals & Features](#-product-portals--feature-breakdown) • [Clinical AI & 5-Tier Drug Matcher](#-clinical-ai--5-tier-normalization-engine) • [Database Architecture](#-database-structure--relational-data-model) • [Safety & Security](#-clinical-safety--security-standards)

</div>

---

## 📋 Executive Summary

**Rxify** reimagines medical prescription delivery and clinical fulfillment from the ground up. In traditional healthcare systems, the transition between doctor consultation, paper prescription issuance, and pharmacy dispensing represents the single most vulnerable and fragmented touchpoint in medicine.

Rxify bridges this divide through an intelligent, interconnected suite of specialized clinical workspaces:
1. **Patient Care Portal**: Multimodal paper prescription digitizer (Vision AI), longitudinal medication vault, adherence schedule, live GPS pharmacy discovery, and cryptographic OTP pickup verification.
2. **Tactile Dispensary Workspace**: A specialized botanical glassmorphic command center for pharmacists, featuring real-time FIFO queue management, 4-point clinical verification, atomic row-locked stock allocation, and automated bioequivalent generic substitution.
3. **Doctor Clinical Station**: Fast digital prescription authoring, multi-doctor longitudinal patient timelines, and real-time clinical tele-consultation messaging.
4. **Hospital Enterprise Console**: Institutional staff provisioning, department structure management, and affiliated dispensary network governance.
5. **Self-Healing Clinical Engine**: A 5-tier drug normalization pipeline matching handwritten abbreviations to canonical RxNorm codes with strict dosage/form verification and dynamic catalog auto-registration.

---

## 🚨 The Clinical Crisis in Prescription Delivery

Modern healthcare delivery continues to suffer from severe data fragmentation. Outpatient and clinical workflows remain heavily reliant on handwritten paper slips, siloed hospital databases, and uncoordinated retail pharmacies.

<div align="center">
  <table>
    <tr>
      <td align="center" width="50%">
        <img src="https://images.unsplash.com/photo-1584515979956-d9f6e5d09982?auto=format&fit=crop&w=800&q=80" alt="Physician Writing Physical Medical Prescription" width="100%" />
        <br/>
        <em>Figure 1: Handwritten prescriptions prone to misinterpretation, unstandardized abbreviations, and dosing errors.</em>
      </td>
      <td align="center" width="50%">
        <img src="https://images.unsplash.com/photo-1587854692152-cbe660dbde88?auto=format&fit=crop&w=800&q=80" alt="Pharmacy Medicine Dispensing Counter" width="100%" />
        <br/>
        <em>Figure 2: Pharmacies operating without pre-arrival visibility, real-time inventory reservation, or clinical verification links.</em>
      </td>
    </tr>
  </table>
</div>

### 1. Illegible Handwriting & Preventable Adverse Drug Events (ADEs)
- **The Human Toll**: According to the *Institute of Medicine (IOM)* of the National Academies, preventable medication errors harm more than **1.5 million people every year**, contributing to over **7,000 to 9,000 deaths** in the United States alone.
- **Interpretation Errors**: Cryptic handwriting, non-standard Latin abbreviations, and sound-alike/look-alike drug names (SALADs) lead pharmacists to dispense incorrect formulations or toxic dosages (e.g., confusing `10mg` with `100mg` or mistaking once-daily `QD` for four-times-daily `QID`).
- **Global Economic Burden**: Morbidity and mortality resulting from prescription errors cost healthcare systems an estimated **$42 billion USD annually** (*World Health Organization*).

### 2. Disconnected Silos & Polypharmacy Blindspots
- Patients regularly consult multiple independent specialists, general practitioners, and emergency clinics.
- Because these facilities operate on isolated electronic health records (EHRs) or paper charts, **physicians have zero visibility into concurrent therapies, drug-drug interactions, or existing allergies**.

### 3. Pharmacy Counter Inefficiencies & Stock-Out Friction
- Patients leaving a clinic frequently endure an exhausting trial-and-error search across neighborhood pharmacies to find one stocking their exact prescribed brand.
- Dispensaries operate without advance digital notice. When an item is out of stock, patients are turned away or handed unvetted substitutions without physician coordination or safety checks.

### 4. Absence of True Patient Data Sovereignty
- Patients rarely possess an accessible, machine-readable history of their treatments.
- Sharing medical documents typically involves unencrypted photo messages or physical folders, violating Protected Health Information (PHI) privacy and exposing records to loss.

---

## 🏛️ System Architecture

Rxify is engineered as a high-throughput, event-driven multimodal platform. It cleanly isolates presentation, API gateway security, core clinical microservices, and high-integrity ACID database storage.

<div align="center">
  <img src="docs/assets/architecture.png" alt="Rxify End-to-End System Architecture" width="100%" />
  <p><em>Figure 3: High-level architectural overview of the Rxify platform.</em></p>
</div>

### Architecture Layer Breakdown

```text
┌───────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 1. PRESENTATION LAYER (React 18.3 • TypeScript 5.7 • Vite)                                           │
│ ┌───────────────────────┐ ┌───────────────────────┐ ┌───────────────────────┐ ┌─────────────────────┐ │
│ │ Patient Care Portal   │ │ Dispensary Workspace  │ │ Doctor Clinical Station│ │Hospital Admin Console│ │
│ └───────────────────────┘ └───────────────────────┘ └───────────────────────┘ └─────────────────────┘ │
└───────────────────────────────────────────────────┬───────────────────────────────────────────────────┘
                                                    │ HTTPS / WebSockets / JSON
                                                    ▼
┌───────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 2. API GATEWAY & SECURITY LAYER (FastAPI • Starlette • JWT RBAC)                                     │
│ • Role-Based Access Control (PATIENT, DOCTOR, DISPENSARY, HOSPITAL)                                   │
│ • Asynchronous Background Job Manager (FastAPI BackgroundTasks)                                      │
│ • Real-Time WebSocket Hub (Live Queue Status & Clinical Reconsultation Advisories)                   │
└───────────────────────────────────────────────────┬───────────────────────────────────────────────────┘
                                                    │
                                                    ▼
┌───────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 3. CLINICAL INTELLIGENCE & MICROSERVICES ENGINES                                                     │
│ ┌──────────────────────────────────────────────┐  ┌─────────────────────────────────────────────────┐ │
│ │ Multimodal Vision AI Pipeline                │  │ 5-Tier Drug Normalization & Resolution Engine   │ │
│ │ • Google Gemini Vision (Handwriting OCR)     │  │ • Tier 1: Alias Cache & RxNorm Matcher          │ │
│ │ • Dosage, Frequency & Duration Extractor     │  │ • Tier 2: Exact Canonical Catalog Verification  │ │
│ └──────────────────────┬───────────────────────┘  │ • Tier 3: SynonymBridge Active Ingredient Check │ │
│                        │                          │ • Tier 4: Trigram Fuzzy Matching (pg_trgm)      │ │
│                        ▼                          │ • Tier 5: Dynamic AI Fallback & Self-Healing Reg │ │
│ ┌──────────────────────────────────────────────┐  └────────────────────────┬────────────────────────┘ │
│ │ Geospatial Discovery & Scoring Engine        │                           │                          │
│ │ • Haversine Great-Circle Distance (km)       │                           │                          │
│ │ • Real-Time Stock Availability Matrix        │                           │                          │
│ │ • Weighted Multi-Factor Recommendation Score │                           │                          │
│ └──────────────────────┬───────────────────────┘                           │                          │
│                        │                                                   │                          │
│                        ▼                                                   ▼                          │
│ ┌───────────────────────────────────────────────────────────────────────────────────────────────────┐ │
│ │ Atomic Fulfillment & Inventory Engine                                                             │ │
│ │ • Row-Locked Stock Allocation (PostgreSQL SELECT ... FOR UPDATE)                                  │ │
│ │ • Automated Bioequivalent Generic Substitution                                                    │ │
│ │ • Cryptographic 6-Digit Handover Verification & QR Token Generation                               │ │
│ │ • Clinical Reconsultation Loop & Automated Stock Unfreezing                                       │ │
│ └──────────────────────────────────────────────────┬────────────────────────────────────────────────┘ │
└───────────────────────────────────────────────────┼───────────────────────────────────────────────────┘
                                                    │
                                                    ▼
┌───────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ 4. HIGH-INTEGRITY DATA PERSISTENCE LAYER (PostgreSQL 16)                                             │
│ • Relational ACID Data Engine with Cascading Constraints & Foreign Key Integrity                      │
│ • pg_trgm GIN Trigram Indexes for Sub-Millisecond Fuzzy Drug Name Retrieval                           │
│ • Normalized RxNorm Clinical Drug Dictionaries & Regional Trade Aliases                              │
│ • Immutable Double-Entry Audit Ledgers (inventory_transaction & audit_log)                           │
└───────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

---

## 🌟 Product Portals & Feature Breakdown

Rxify delivers specialized, role-tailored software experiences designed around the real-world operational workflows of patients, pharmacists, clinicians, and hospital administrators.

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              THE RXIFY CLINICAL JOURNEY                                │
│                                                                                        │
│   [ Patient Ingestion ]        [ Geospatial Routing ]       [ Dispensary Fulfillment ] │
│   Upload Rx Image (Paper) ──►  Find Nearest Pharmacy  ──►   Pharmacist 4-Point Review  │
│   Gemini Vision AI OCR         Stock Availability Check     Row-Locked Allocation      │
│   Standardize with RxNorm      Multi-Factor Score Match     Automated Substitution     │
│             │                                                         │                │
│             ▼                                                         ▼                │
│   [ Patient Portal ]           [ Reconsultation Alert ]     [ Secure Handover ]        │
│   Adherence Regimen Timeline ◄── Pharmacist Flags Risk ──►  6-Digit OTP / QR Token     │
│   Digital Sharing Link         1-Click Doctor Reconnect     Inventory Deducted         │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

### 1. 📱 Patient Care Portal & Digital Health Vault

The Patient Portal empowers individuals to take full ownership of their medication lifecycle, removing friction from prescription capture to doorstep pickup.

<div align="center">
  <table>
    <tr>
      <td width="33%"><b>Multimodal Prescription Ingestion</b><br/>Patients photograph or upload paper prescriptions. The Gemini Vision OCR engine extracts medications, dosages, directions, and prescribing doctor information in seconds.</td>
      <td width="33%"><b>Geospatial Pharmacy Discovery</b><br/>An interactive map reveals nearby accredited dispensaries, ranked by real-time shelf stock availability and Haversine distance from the patient's GPS coordinates.</td>
      <td width="33%"><b>Cryptographic 6-Digit OTP Handover</b><br/>Every routed prescription generates a cryptographically random pickup code and dynamic QR token, preventing unauthorized counter handovers.</td>
    </tr>
    <tr>
      <td width="33%"><b>Active Adherence & Regimen Timeline</b><br/>A visual daily medication tracker organizes active regimens by intake time (Morning, Afternoon, Evening, Night) with countdown timers.</td>
      <td width="33%"><b>Clinical Reconsultation Alerting</b><br/>If a pharmacist flags a safety hazard or stockout, the patient receives an instant high-visibility banner with 1-click doctor chat or instant pharmacy re-routing.</td>
      <td width="33%"><b>Tokenized Prescription Sharing</b><br/>Enables patients to generate time-limited, encrypted share links for family members or consulting specialists without revealing account credentials.</td>
    </tr>
  </table>
</div>

---

### 2. 🌿 Tactile Dispensary Workspace

Engineered for busy retail and hospital pharmacies, the Dispensary Workspace combines an ergonomic **dark botanical glassmorphism UI** (`#04120D`, `#0A2A20`, `#0F3A2C`) with enterprise-grade clinical safety controls.

<div align="center">
  <table>
    <tr>
      <td width="33%"><b>Real-Time Live FIFO Queue</b><br/>Orders arrive dynamically via WebSockets, organized by priority and SLA countdown timers. Pharmacists process tickets through a streamlined tactile slip interface.</td>
      <td width="33%"><b>Omni-Barcode & QR Scanner</b><br/>An integrated scanner recognizes patient cards (<code>RXF-P-...</code>), physical prescription barcodes (<code>RXF-RX-...</code>), and order tickets instantly.</td>
      <td width="33%"><b>4-Point Clinical Sign-Off</b><br/>Mandatory safety validation verifying Patient Identity, Dosage Validity, Contraindications, and Regulatory Schedule before dispensing.</td>
    </tr>
    <tr>
      <td width="33%"><b>Atomic Stock Reservation</b><br/>Utilizes PostgreSQL <code>SELECT ... FOR UPDATE</code> row locks during order confirmation, eliminating inventory race conditions and double-dispensing.</td>
      <td width="33%"><b>Automated Bioequivalent Substitution</b><br/>When a prescribed trade brand is out of stock, the system automatically checks for bioequivalent generic formulations with identical salt, strength, and form.</td>
      <td width="33%"><b>Reconsultation Escalation Workflow</b><br/>If an adverse safety risk is identified, the pharmacist can pause the ticket, automatically releasing reserved stock and alerting the patient and prescribing doctor.</td>
    </tr>
  </table>
</div>

---

### 3. 🩺 Doctor Clinical Station

Designed for outpatient clinics and hospital doctors, this station provides a frictionless environment for authoring prescriptions and managing consultations.

- **Intelligent Prescription Authoring**: Fast medication lookup linked to the canonical RxNorm catalog, with pre-configured clinical dosage templates, duration pickers, and administration route defaults.
- **Unified Patient Longitudinal Record**: A complete chronological view of a patient’s multi-provider prescription history, surfacing concurrent medications to prevent polypharmacy and duplicate therapies.
- **In-App Clinical Tele-Consultation**: Direct real-time messaging channel connecting physicians directly with their patients and dispensing pharmacists for swift clarification of dosages or substitutions.
- **Intake Scanner & Scheduling**: Quick patient check-in via QR badge scanning and appointment slot management.

---

### 4. 🏥 Hospital Enterprise Console

Provides hospital networks and healthcare enterprise administrators with centralized governance and transparency.

- **Staff & Department Provisioning**: Centralized onboarding and credentialing of physicians, clinical specialists, and hospital pharmacy staff across distinct clinical departments.
- **Affiliated Dispensary Network Oversight**: Real-time visibility into the fulfillment throughput, stock levels, and queue health of hospital-operated outpatient dispensaries.
- **Immutable Enterprise Audit Trail**: Comprehensive logging of clinical actions, prescription status changes, and inventory adjustments for regulatory compliance and accreditation audits.

---

## 🧠 Clinical AI & 5-Tier Normalization Engine

A core innovation of Rxify is its **5-Tier Clinical Drug Normalization and Self-Healing Pipeline**. When handwritten or typed prescription text is extracted via OCR, raw brand names, typographical quirks, and Latin abbreviations are resolved into validated clinical catalog records.

```text
 ┌────────────────────────────────────────────────────────────────────────┐
 │                   RAW EXTRACTED MEDICATION STRING                      │
 │                   Example: "Augmentin 625mg Tab 1 tab BD"              │
 └───────────────────────────────────┬────────────────────────────────────┘
                                     │
                                     ▼
 ┌────────────────────────────────────────────────────────────────────────┐
 │ Tier 1: Canonical Alias Cache Lookup                                   │
 │ Checks exact verified alias table for known brand-to-generic mappings   │
 └───────────────────┬────────────────────────────────┬───────────────────┘
                     │ Matched                        │ No Match
                     ▼                                ▼
              [ Return Match ]       ┌────────────────────────────────────┐
                                     │ Tier 2: Exact Catalog Search       │
                                     │ Query canonical medicine database   │
                                     └────────┬───────────────────┬───────┘
                                              │ Matched           │ No Match
                                              ▼                   ▼
                                       [ Return Match ]  ┌────────────────┐
                                                         │ Tier 3: Bridge │
                                                         └────────┬───────┘
                                                                  │
                     ┌────────────────────────────────────────────┴───────┐
                     ▼                                                    ▼
 ┌───────────────────────────────────────┐  ┌─────────────────────────────────────┐
 │ Tier 4: pg_trgm Trigram Fuzzy Search  │  │ Tier 5: Self-Healing AI Registrar   │
 │ GIN indexed trigram similarity search │  │ Fallback AI resolution with dynamic │
 │ with dosage & form equivalence checks │  │ catalog insertion & sequence sync   │
 └───────────────────┬───────────────────┘  └──────────────────┬──────────────────┘
                     │                                         │
                     └────────────────────┬────────────────────┘
                                          │
                                          ▼
                      ┌───────────────────────────────────────┐
                      │ CANONICAL RxNorm MEDICINE RECORD      │
                      │ ID: 9000607 • Strength: 500mg/125mg   │
                      │ Generic: Amoxicillin + Clavulanate    │
                      └───────────────────────────────────────┘
```

### The 5 Resolution Tiers

| Tier | Engine Mechanism | Clinical Safety Verification |
| :--- | :--- | :--- |
| **Tier 1: Alias Cache** | Instant lookup in `medicine_alias` table containing pre-computed regional trade names and validated OCR variations. | Sub-millisecond direct index match; bypasses expensive database queries. |
| **Tier 2: Exact Catalog** | Matches normalized drug name directly against the canonical `medicine` database. | Enforces exact string matching on brand or generic identity. |
| **Tier 3: SynonymBridge** | Cross-references active pharmacological salts and multi-salt combo keys (e.g., *Amoxicillin + Potassium Clavulanate*). | Resolves trade-to-generic formulation equivalence. |
| **Tier 4: Trigram Fuzzy Search** | Leverages PostgreSQL `pg_trgm` GIN indexes (`similarity() > 0.45`) to tolerate minor OCR misspellings and noise. | **Strict Dosage & Form Guard**: Only accepts fuzzy candidates whose dosage and dosage form match within $10^{-4}$ tolerance. |
| **Tier 5: Self-Healing AI Registrar** | Dispatches uncataloged novel drugs to an AI resolution engine that identifies active salts, classifies therapeutic groups, and auto-registers the medication. | Dynamically provisions a verified `medicine_id` and caches the synonym for all future platform requests. |

---

## 🗄️ Database Structure & Relational Data Model

Rxify is backed by a relational **PostgreSQL 16** schema built for clinical integrity, concurrency isolation, and complete auditability.

<div align="center">
  <img src="docs/assets/database_structure.png" alt="Rxify Relational Database Entity-Relationship Diagram" width="100%" />
  <p><em>Figure 4: Entity-Relationship Diagram (ERD) detailing entities, primary/foreign keys, and relational cardinality.</em></p>
</div>

### Relational Schema Overview

```text
   [ users ] (Authentication & Base Roles: PATIENT, DOCTOR, DISPENSARY, HOSPITAL)
      │
      ├── (1:1) ──► [ patient ] ────── (1:N) ──► [ prescription ] ── (1:N) ──► [ prescription_medicine ]
      │                                                │                                  │
      ├── (1:1) ──► [ doctor ] ◄──────── (1:N) ────────┘                                  │
      │                ▲                                                                  │
      │                │ (N:1)                                                            ▼
      │        [ hospital_doctor ]                                             [ dispensary_request_item ]
      │                │                                                                  ▲
      │                ▼ (N:1)                                                            │ (1:N)
      └── (1:1) ──► [ hospital ] ──── (1:N) ──► [ dispensary ] ── (1:N) ──► [ dispensary_request ]
                                                    │
                                                    ▼ (1:N)
                                         [ inventory_dispensary_stock ] ── (1:N) ──► [ inventory_transaction ]
                                                    │
                                                    ▼ (N:1)
                                                [ medicine ] ◄── (1:N) ── [ medicine_alias ]
```

### Core Data Domains

#### 1. Identity & Role-Based Access Control (IAM)
- **`users`**: Base authentication table storing credential hashes, active status, and primary role (`PATIENT`, `DOCTOR`, `DISPENSARY`, `HOSPITAL`).
- **`patient`**: Links to `users` via `user_id`. Manages unique patient identification codes (`RXF-P-XXXXX`), date of birth, gender, blood group, and emergency contact details.
- **`doctor`**: Clinician profiles containing medical license numbers, clinical specializations, qualifications, and consultation availability.
- **`hospital`**: Healthcare facilities and hospital networks managing clinical operations, department trees, and licensed facilities.
- **`hospital_doctor`**: Relational junction affiliating physicians to specific hospital departments with consultation parameters.
- **`dispensary`**: Accredited retail and hospital pharmacies with geographic coordinates (`latitude`, `longitude`), operating schedules, and average prep times.

#### 2. Clinical Prescriptions & Drug Ontology
- **`prescription`**: Digital prescription record issued by an authenticated physician or generated via Vision OCR ingestion. Stores diagnosis, clinical notes, and issuance dates.
- **`prescription_medicine`**: Individual medication order lines linking to the canonical `medicine` record, specifying dosage, intake frequency, course duration, and administration instructions.
- **`medicine`**: Canonical clinical drug catalog containing generic names, trade names, active pharmacological strengths, pharmaceutical dosage forms (Tablet, Syrup, Capsule), and RxNorm RxCUI codes.
- **`medicine_alias`**: Synonym bridge mapping brand trade names, common colloquial abbreviations, and historical OCR variants to canonical medicine records.

#### 3. Fulfillment, Inventory & Audit Ledgers
- **`dispensary_request`**: The core fulfillment ticket orchestrating the pharmacy workflow. Governed by a Finite State Machine:
  $$\text{PENDING} \longrightarrow \text{CONFIRMED} \longrightarrow \text{READY} \longrightarrow \text{DISPENSED} \quad (\text{or } \text{RECONSULT} / \text{CANCELLED})$$
- **`dispensary_request_item`**: Granular item-level fulfillment decisions (`FULFILL`, `SUBSTITUTE`, `PARTIAL`, `UNAVAILABLE`) with references to substitute medicines.
- **`inventory_dispensary_stock`**: Physical stock levels per pharmacy and medication, partitioned into `available_quantity` and `reserved_quantity`. Concurrency-safe via row-level locks.
- **`inventory_transaction`**: Immutable ledger recording every inventory event (Restock, Reserve, Release, Dispense, Adjustment) with reference IDs and timestamps.
- **`audit_log`**: System-wide compliance ledger tracking security events, role elevations, and record modifications.

---

## 🔒 Clinical Safety & Security Standards

Rxify implements strict healthcare data protection and safety controls across every tier of the application.

```text
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                               CLINICAL SAFETY CONTROLS                                 │
├──────────────────────────┬─────────────────────────────┬───────────────────────────────┤
│    Zero Race Conditions  │   Mandatory Verification    │     Cryptographic Handover    │
│  PostgreSQL row locks    │ 4-point clinical checklist  │  6-digit OTP & QR token       │
│  prevent double-selling  │ with pharmacist signature   │  prevents pickup theft        │
├──────────────────────────┼─────────────────────────────┼───────────────────────────────┤
│   Strict Strength Guard  │   Stock Protection Loop     │     Data Privacy (RBAC)       │
│  1e-4 dosing tolerance   │ Auto-unfreezes stock on     │  Strict token partitioning    │
│  blocks incorrect dose   │ clinical reconsultation     │  for HIPAA/GDPR readiness     │
└──────────────────────────┴─────────────────────────────┴───────────────────────────────┘
```

1. **Anti-Collision Concurrency Guard**: Real-time inventory operations use row-level locking (`SELECT ... FOR UPDATE`), ensuring multiple patients or dispensers cannot create phantom stock allocations or negative inventory balances.
2. **Strict Strength & Dosage Form Verification**: The normalization pipeline rejects fuzzy candidates if their dosage strength deviates beyond a strict $10^{-4}$ numerical tolerance or if their physical dosage forms conflict (e.g., refusing to substitute an oral tablet for an injectable solution).
3. **Dual-Factor Pickup Validation**: Medications are disbursed only upon presentation and pharmacist validation of the cryptographically generated 6-digit OTP or dynamic QR token.
4. **Reconsultation Stock Protection**: Whenever a pharmacist triggers a reconsultation advisory, any inventory reserved for that ticket is instantly unlocked and restored to free stock, preventing inventory lockups.
5. **Auditable Ledger Immutability**: All stock transitions and clinical decisions produce permanent ledger entries with actor IDs and timestamps, creating a tamper-evident audit trail for clinical governance.

---

## 👥 Product Roles & Demonstrations

| User Persona | Primary Portal | Key Features Highlighted in Product Demo |
| :--- | :--- | :--- |
| **Patient** | `/auth` or `/` | • Photograph paper prescription and view instant multimodal AI extraction<br/>• Discover nearest pharmacies with live stock availability and distance badges<br/>• Track active medication schedule and display 6-digit pickup QR code<br/>• Receive real-time clinical reconsultation alerts |
| **Pharmacist** | `/dispensary` | • Manage live incoming FIFO fulfillment queue in dark botanical glassmorphism<br/>• Scan patient/prescription barcodes with webcam QR scanner<br/>• Complete 4-point clinical verification checklist<br/>• Execute automated bioequivalent substitution or trigger reconsultation loop |
| **Doctor** | `/doctor/dashboard` | • Review incoming patient consults and historical prescription timelines<br/>• Author standardized digital prescriptions linked to canonical drug catalogs<br/>• Chat in real time with patients and dispensing pharmacists |
| **Hospital Admin** | `/hospital/auth` | • Manage medical staff credentials, department rosters, and affiliated pharmacies<br/>• Inspect system-wide audit logs and fulfillment metrics |

---

## 📄 License & Intellectual Property

This project is licensed under the **MIT License**. See the [LICENSE](LICENSE) file for complete terms.
