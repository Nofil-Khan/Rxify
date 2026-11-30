"""
Rxify Diagram Generator
Generates high-resolution, presentation-grade diagram images for:
1. System Architecture (docs/assets/architecture.png)
2. Database Schema / ERD (docs/assets/database_structure.png)
"""

import os
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch, ArrowStyle, FancyArrowPatch
import matplotlib.lines as mlines

os.makedirs("docs/assets", exist_ok=True)

# -----------------------------------------------------------------------------
# 1. GENERATE SYSTEM ARCHITECTURE DIAGRAM
# -----------------------------------------------------------------------------
def generate_architecture():
    fig = plt.figure(figsize=(24, 14), dpi=200)
    ax = fig.add_subplot(111)
    ax.set_facecolor("#0B1120")
    fig.patch.set_facecolor("#0B1120")
    
    # Hide axes
    ax.set_xlim(0, 240)
    ax.set_ylim(0, 140)
    ax.axis("off")
    
    # Title & Subtitle Banner
    ax.text(120, 134, "Rxify Platform — End-to-End System Architecture", 
            fontsize=26, fontweight='bold', color="#F8FAFC", ha="center", va="center", family='sans-serif')
    ax.text(120, 128.5, "Event-Driven Multimodal Clinical Ecosystem: Computer Vision OCR • 5-Tier Drug Matcher • Atomic Fulfillment • Live Reconsultation", 
            fontsize=12, color="#94A3B8", ha="center", va="center", family='sans-serif')

    # Helper function to draw rounded cards
    def draw_card(x, y, w, h, bg_color, border_color, title, title_color="#FFFFFF", title_bg=None, corner_rad=2.0):
        # Card container
        box = FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0.0,rounding_size={corner_rad}",
                             facecolor=bg_color, edgecolor=border_color, linewidth=1.5, zorder=2)
        ax.add_patch(box)
        
        # Header banner if title_bg is specified
        if title_bg:
            header_h = 4.2
            header_box = FancyBboxPatch((x, y + h - header_h), w, header_h, 
                                        boxstyle=f"round,pad=0.0,rounding_size={corner_rad}",
                                        facecolor=title_bg, edgecolor=border_color, linewidth=1.0, zorder=3)
            ax.add_patch(header_box)
            # Patch bottom corners of header to make it flush
            ax.text(x + w/2, y + h - header_h/2, title, fontsize=11, fontweight='bold', 
                    color=title_color, ha="center", va="center", zorder=4, family='sans-serif')
        else:
            ax.text(x + 3, y + h - 3, title, fontsize=12, fontweight='bold', 
                    color=title_color, ha="left", va="center", zorder=4, family='sans-serif')

    # Helper function to draw sub-blocks inside cards
    def draw_subblock(x, y, w, h, bg_color, border_color, title, subtitle, badge="", z=3):
        box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.0,rounding_size=1.2",
                             facecolor=bg_color, edgecolor=border_color, linewidth=1.0, zorder=z)
        ax.add_patch(box)
        ax.text(x + 2, y + h - 2.2, title, fontsize=9.5, fontweight='bold', color="#F1F5F9", ha="left", va="center", zorder=z+1, family='sans-serif')
        ax.text(x + 2, y + 2.2, subtitle, fontsize=8, color="#94A3B8", ha="left", va="center", zorder=z+1, family='sans-serif')
        if badge:
            badge_box = FancyBboxPatch((x + w - 16, y + h - 3.2), 14.5, 2.2, boxstyle="round,pad=0.0,rounding_size=0.6",
                                       facecolor="#1E293B", edgecolor=border_color, linewidth=0.8, zorder=z+1)
            ax.add_patch(badge_box)
            ax.text(x + w - 8.75, y + h - 2.1, badge, fontsize=7, fontweight='bold', color="#38BDF8", ha="center", va="center", zorder=z+2, family='sans-serif')

    # ----------------- TIER 1: CLIENT APPLICATIONS (TOP LAYER) -----------------
    draw_card(10, 88, 220, 34, "#0F172A", "#334155", "CLIENT PRESENTATION & WORKSPACE LAYER (REACT 18.3 • TYPESCRIPT 5.7 • VITE)", "#38BDF8", "#1E293B")
    
    # 4 Client Portals
    # Portal 1: Patient Care Portal
    draw_subblock(15, 92, 49, 24, "#0B192C", "#10B981", "1. Patient Care Portal", 
                  "• Multimodal Camera & Scan OCR Vault\n• Haversine GPS Pharmacy Discovery\n• Live Prescription Adherence Regimen\n• 6-Digit Cryptographic Handover OTP", "PATIENT", 5)
    
    # Portal 2: Tactile Dispensary Workspace
    draw_subblock(69, 92, 49, 24, "#042F2E", "#14B8A6", "2. Dispensary Workspace", 
                  "• Dark Glassmorphic Real-Time Queue\n• 4-Point Clinical Verification Check\n• Row-Locked Stock Allocation\n• Bioequivalent Generic Substitution", "PHARMACY", 5)

    # Portal 3: Doctor Clinical Station
    draw_subblock(123, 92, 49, 24, "#1E1B4B", "#818CF8", "3. Doctor Clinical Station", 
                  "• High-Speed Digital Rx Authoring\n• Multi-Doctor Patient Timeline\n• Tele-Consultation Messaging\n• Patient Intake QR Scanning", "CLINICIAN", 5)

    # Portal 4: Hospital Enterprise Console
    draw_subblock(177, 92, 49, 24, "#1F1538", "#C084FC", "4. Hospital Enterprise Console", 
                  "• Department & Clinical Staff Provisioning\n• Affiliated Dispensary Network\n• Appointment Booking Scheduling\n• System-Wide Audit & Activity Logs", "ENTERPRISE", 5)

    # ----------------- TIER 2: API GATEWAY & SECURITY LAYER -----------------
    draw_card(10, 67, 220, 16, "#0F172A", "#38BDF8", "API GATEWAY & SECURE INGESTION LAYER (FASTAPI • STARLETTE • JWT RBAC)", "#38BDF8", "#0369A1")
    
    draw_subblock(15, 69.5, 49, 10, "#082F49", "#0284C7", "OAuth2 / JWT Security Guard", "Strict RBAC token isolation across 4 roles")
    draw_subblock(69, 69.5, 49, 10, "#082F49", "#0284C7", "Asynchronous Background Jobs", "BackgroundTasks worker for heavy OCR & AI")
    draw_subblock(123, 69.5, 49, 10, "#082F49", "#0284C7", "WebSocket Live Event Hub", "Real-time queue & advisory dispatching")
    draw_subblock(177, 69.5, 49, 10, "#082F49", "#0284C7", "CORS & Rate-Limit Middleware", "Origin isolation, security headers & sanitization")

    # ----------------- TIER 3: CLINICAL INTELLIGENCE & MICROSERVICES -----------------
    draw_card(10, 29, 220, 33, "#0F172A", "#6366F1", "CORE MICROSERVICES & CLINICAL INTELLIGENCE ENGINES", "#818CF8", "#312E81")

    # Service 1: 5-Tier Drug Matcher
    draw_subblock(15, 33, 49, 24, "#18181B", "#10B981", "5-Tier Normalization Engine", 
                  "• Tier 1: Canonical Cache & RxNorm Match\n• Tier 2: SynonymBridge Active Ingredients\n• Tier 3: Trigram pg_trgm Fuzzy Matching\n• Tier 4: Self-Healing AI Drug Registrar\n• Tier 5: Strength & Form Strict Guard", "RxNorm", 5)

    # Service 2: Multimodal Vision OCR
    draw_subblock(69, 33, 49, 24, "#18181B", "#06B6D4", "Multimodal Vision OCR Engine", 
                  "• Google Gemini 1.5 Pro / Flash Vision\n• Handwriting & Latin Shorthand Parser\n• Clinical Extraction: Dose, Freq, Form\n• Direct Medication Schema Mapping", "GEMINI AI", 5)

    # Service 3: Atomic Inventory & Handover
    draw_subblock(123, 33, 49, 24, "#18181B", "#F59E0B", "Fulfillment & Stock Engine", 
                  "• Row-Locked Reservation (FOR UPDATE)\n• Bioequivalent Generic Substitution\n• Automated Dual-SKU Bridging\n• Cryptographic 6-Digit OTP Handover", "FULFILLMENT", 5)

    # Service 4: Geospatial & Safety Loop
    draw_subblock(177, 33, 49, 24, "#18181B", "#EC4899", "Geospatial & Safety Loop", 
                  "• Haversine Proximity Ranking (km)\n• Real-Time Stock Availability Matrix\n• Clinical Reconsultation Advisory Alert\n• 1-Click Physician Escalation", "DISCOVERY", 5)

    # ----------------- TIER 4: DATA & PERSISTENCE LAYER -----------------
    draw_card(10, 4, 220, 20, "#0F172A", "#10B981", "DATA PERSISTENCE, SEARCH & AUDIT REPOSITORY", "#34D399", "#064E3B")

    draw_subblock(15, 7, 49, 13, "#022C22", "#059669", "PostgreSQL 16 Relational Engine", "ACID transactions, Row-locking, Foreign Keys,\nIdentity, Dispensary, Prescription models", "DATABASE")
    draw_subblock(69, 7, 49, 13, "#022C22", "#059669", "pg_trgm Fuzzy GIN Indexes", "Sub-millisecond trigram indexing on drug\ntrade names, active salt, & alias dictionaries", "INDEXING")
    draw_subblock(123, 7, 49, 13, "#022C22", "#059669", "RxNorm Clinical Drug Ontology", "Standardized ingredients, clinical formulations,\nRxCUI codes, brand synonym mappings", "KNOWLEDGE")
    draw_subblock(177, 7, 49, 13, "#022C22", "#059669", "Immutable Audit Ledger", "Comprehensive audit_log & inventory_transaction\nverifiable trace for every prescription action", "AUDIT")

    # Connectors & Directional Flow Arrows
    def draw_arrow(x1, y1, x2, y2, color="#64748B", style="-|>", lw=1.8, curved=0):
        connectionstyle = f"arc3,rad={curved}" if curved != 0 else "arc3,rad=0"
        arrow = FancyArrowPatch((x1, y1), (x2, y2),
                                connectionstyle=connectionstyle,
                                arrowstyle=f"{style},head_length=4,head_width=3",
                                color=color, linewidth=lw, zorder=6)
        ax.add_patch(arrow)

    # From Portals to Gateway
    draw_arrow(39.5, 92, 39.5, 83, "#38BDF8")
    draw_arrow(93.5, 92, 93.5, 83, "#38BDF8")
    draw_arrow(147.5, 92, 147.5, 83, "#38BDF8")
    draw_arrow(201.5, 92, 201.5, 83, "#38BDF8")

    # From Gateway to Microservices
    draw_arrow(39.5, 67, 39.5, 57, "#818CF8")
    draw_arrow(93.5, 67, 93.5, 57, "#818CF8")
    draw_arrow(147.5, 67, 147.5, 57, "#818CF8")
    draw_arrow(201.5, 67, 201.5, 57, "#818CF8")

    # From Microservices to Database Layer
    draw_arrow(39.5, 29, 39.5, 20, "#34D399")
    draw_arrow(93.5, 29, 93.5, 20, "#34D399")
    draw_arrow(147.5, 29, 147.5, 20, "#34D399")
    draw_arrow(201.5, 29, 201.5, 20, "#34D399")

    # Cross-Engine Arrows (Horizontal flow)
    # Vision OCR -> 5-Tier Normalizer
    draw_arrow(69, 45, 64, 45, "#38BDF8", lw=2.0)
    ax.text(66.5, 47, "Medication\nJSON", fontsize=7.5, color="#38BDF8", ha="center", va="center", fontweight='bold')

    # 5-Tier Normalizer -> Fulfillment Engine
    draw_arrow(64, 40, 123, 40, "#10B981", lw=1.6, curved=-0.15)
    
    # Fulfillment -> Discovery / Advisory
    draw_arrow(172, 45, 177, 45, "#F59E0B", lw=2.0)
    ax.text(174.5, 47.5, "Reconsult\nAdvisory", fontsize=7.5, color="#F59E0B", ha="center", va="center", fontweight='bold')

    plt.tight_layout()
    output_path = "docs/assets/architecture.png"
    plt.savefig(output_path, dpi=200, bbox_inches='tight', facecolor=fig.get_facecolor(), edgecolor='none')
    plt.close()
    print(f"Generated {output_path} successfully.")


# -----------------------------------------------------------------------------
# 2. GENERATE DATABASE SCHEMA & ERD DIAGRAM
# -----------------------------------------------------------------------------
def generate_database_schema():
    fig = plt.figure(figsize=(26, 16), dpi=200)
    ax = fig.add_subplot(111)
    ax.set_facecolor("#090D16")
    fig.patch.set_facecolor("#090D16")
    
    ax.set_xlim(0, 260)
    ax.set_ylim(0, 160)
    ax.axis("off")

    # Title & Subtitle Banner
    ax.text(130, 154, "Rxify Relational Database Entity-Relationship Diagram (ERD)", 
            fontsize=26, fontweight='bold', color="#F8FAFC", ha="center", va="center", family='sans-serif')
    ax.text(130, 148, "PostgreSQL 16 High-Integrity Schema: RBAC Auth • Clinical Prescriptions • Atomic Dispensary Inventory • Audit Trails", 
            fontsize=12, color="#94A3B8", ha="center", va="center", family='sans-serif')

    # Helper function to render database tables as cards
    def draw_table(x, y, w, h, table_name, schema_type, columns, header_color="#1E293B", badge_color="#38BDF8"):
        # Card container
        box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.0,rounding_size=1.8",
                             facecolor="#0F172A", edgecolor="#334155", linewidth=1.4, zorder=2)
        ax.add_patch(box)
        
        # Header banner
        header_h = 3.6
        header_box = FancyBboxPatch((x, y + h - header_h), w, header_h, 
                                    boxstyle="round,pad=0.0,rounding_size=1.8",
                                    facecolor=header_color, edgecolor="#334155", linewidth=0.8, zorder=3)
        ax.add_patch(header_box)
        
        # Header Text
        ax.text(x + 2, y + h - header_h/2, table_name, fontsize=10.5, fontweight='bold', 
                color="#FFFFFF", ha="left", va="center", zorder=4, family='sans-serif')
        
        # Category Badge
        badge_w = len(schema_type) * 1.0 + 3.0
        badge_box = FancyBboxPatch((x + w - badge_w - 1.5, y + h - header_h + 0.8), badge_w, 2.0, 
                                   boxstyle="round,pad=0.0,rounding_size=0.5",
                                   facecolor="#0B1120", edgecolor=badge_color, linewidth=0.8, zorder=4)
        ax.add_patch(badge_box)
        ax.text(x + w - 1.5 - badge_w/2, y + h - header_h + 1.8, schema_type, fontsize=6.8, 
                fontweight='bold', color=badge_color, ha="center", va="center", zorder=5, family='sans-serif')
        
        # Render columns
        col_y = y + h - header_h - 2.0
        for col_name, col_type, key_type in columns:
            # Key indicator pill
            if key_type == "PK":
                k_bg, k_fg = "#991B1B", "#FCA5A5"
            elif key_type == "FK":
                k_bg, k_fg = "#1E3A8A", "#93C5FD"
            elif key_type == "UQ":
                k_bg, k_fg = "#78350F", "#FCD34D"
            else:
                k_bg, k_fg = "#1E293B", "#64748B"
                
            k_box = FancyBboxPatch((x + 1.5, col_y - 0.9), 4.2, 1.8, boxstyle="round,pad=0.0,rounding_size=0.4",
                                   facecolor=k_bg, edgecolor="none", zorder=4)
            ax.add_patch(k_box)
            ax.text(x + 3.6, col_y, key_type, fontsize=6.5, fontweight='bold', color=k_fg, ha="center", va="center", zorder=5, family='sans-serif')
            
            # Column Name
            ax.text(x + 6.8, col_y, col_name, fontsize=8.2, color="#E2E8F0", ha="left", va="center", zorder=4, family='sans-serif')
            # Column Type
            ax.text(x + w - 2, col_y, col_type, fontsize=7.5, color="#94A3B8", ha="right", va="center", zorder=4, family='monospace')
            col_y -= 2.2

    # Draw Relation Lines with Cardinalities
    def draw_relation(x1, y1, x2, y2, color="#38BDF8", card_src="1", card_dst="N", rad=0.0):
        conn = FancyArrowPatch((x1, y1), (x2, y2),
                                connectionstyle=f"arc3,rad={rad}",
                                arrowstyle="->,head_length=3.5,head_width=2.5",
                                color=color, linewidth=1.4, linestyle="--", zorder=1)
        ax.add_patch(conn)
        # Cardinality labels
        ax.text(x1 + (2 if x2>x1 else -2), y1 + 1, card_src, fontsize=7.5, fontweight='bold', color=color, zorder=6)
        ax.text(x2 + (-2 if x2>x1 else 2), y2 + 1, card_dst, fontsize=7.5, fontweight='bold', color=color, zorder=6)

    # ---------------- 1. AUTH & ACTORS (TOP LEFT) ----------------
    draw_table(10, 106, 44, 32, "users", "AUTH / IAM", [
        ("user_id", "SERIAL", "PK"),
        ("email", "VARCHAR(255)", "UQ"),
        ("hashed_password", "VARCHAR(255)", "•"),
        ("role", "user_role", "•"),
        ("phone", "VARCHAR(30)", "•"),
        ("is_active", "BOOLEAN", "•"),
        ("created_at", "TIMESTAMPTZ", "•"),
    ], header_color="#0F766E", badge_color="#2DD4BF")

    draw_table(65, 120, 48, 24, "patient", "PATIENT", [
        ("patient_id", "SERIAL", "PK"),
        ("user_id", "INTEGER", "FK"),
        ("patient_code", "VARCHAR(30)", "UQ"),
        ("dob", "DATE", "•"),
        ("gender", "VARCHAR(20)", "•"),
        ("blood_group", "VARCHAR(10)", "•"),
        ("allergies", "TEXT[]", "•"),
    ], header_color="#0D9488", badge_color="#5EEAD4")

    draw_table(65, 90, 48, 24, "doctor", "CLINICIAN", [
        ("doctor_id", "SERIAL", "PK"),
        ("user_id", "INTEGER", "FK"),
        ("license_number", "VARCHAR(50)", "UQ"),
        ("specialization", "VARCHAR(100)", "•"),
        ("qualification", "VARCHAR(100)", "•"),
        ("is_available", "BOOLEAN", "•"),
    ], header_color="#4338CA", badge_color="#A5B4FC")

    draw_table(10, 62, 44, 26, "hospital", "FACILITY", [
        ("hospital_id", "SERIAL", "PK"),
        ("name", "VARCHAR(200)", "•"),
        ("registration_number", "VARCHAR(100)", "UQ"),
        ("address", "TEXT", "•"),
        ("city", "VARCHAR(100)", "•"),
        ("status", "VARCHAR(30)", "•"),
    ], header_color="#6D28D9", badge_color="#C084FC")

    draw_table(65, 62, 48, 22, "hospital_doctor", "AFFILIATION", [
        ("id", "SERIAL", "PK"),
        ("hospital_id", "INTEGER", "FK"),
        ("doctor_id", "INTEGER", "FK"),
        ("department", "VARCHAR(100)", "•"),
        ("consultation_fee", "NUMERIC(10,2)", "•"),
    ], header_color="#5B21B6", badge_color="#DDD6FE")

    # ---------------- 2. CLINICAL & PRESCRIPTION DATA (CENTER) ----------------
    draw_table(124, 110, 56, 34, "prescription", "CLINICAL RX", [
        ("prescription_id", "SERIAL", "PK"),
        ("patient_id", "INTEGER", "FK"),
        ("doctor_id", "INTEGER", "FK"),
        ("hospital_id", "INTEGER", "FK"),
        ("diagnosis", "TEXT", "•"),
        ("issue_date", "DATE", "•"),
        ("notes", "TEXT", "•"),
        ("extracted_text", "TEXT", "•"),
        ("raw_image_url", "TEXT", "•"),
        ("status", "VARCHAR(30)", "•"),
    ], header_color="#0369A1", badge_color="#38BDF8")

    draw_table(190, 110, 60, 34, "prescription_medicine", "ORDER LINES", [
        ("presc_med_id", "SERIAL", "PK"),
        ("prescription_id", "INTEGER", "FK"),
        ("medicine_id", "INTEGER", "FK"),
        ("dosage", "VARCHAR(100)", "•"),
        ("frequency", "VARCHAR(100)", "•"),
        ("duration_days", "INTEGER", "•"),
        ("instructions", "TEXT", "•"),
        ("dispensing_status", "VARCHAR(30)", "•"),
    ], header_color="#0284C7", badge_color="#7DD3FC")

    # Medicine Catalog & Aliases
    draw_table(190, 62, 60, 36, "medicine", "CATALOG (RxNorm)", [
        ("medicine_id", "SERIAL", "PK"),
        ("name", "VARCHAR(255)", "•"),
        ("generic_name", "VARCHAR(255)", "•"),
        ("strength", "VARCHAR(100)", "•"),
        ("form", "VARCHAR(100)", "•"),
        ("therapeutic_class", "VARCHAR(150)", "•"),
        ("manufacturer", "VARCHAR(200)", "•"),
        ("rxcui", "VARCHAR(30)", "•"),
        ("synonym_bridge_key", "VARCHAR(255)", "•"),
        ("is_active", "BOOLEAN", "•"),
    ], header_color="#15803D", badge_color="#4ADE80")

    draw_table(190, 18, 60, 26, "medicine_alias", "SYNONYMS & OCR", [
        ("alias_id", "SERIAL", "PK"),
        ("medicine_id", "INTEGER", "FK"),
        ("alias_name", "VARCHAR(255)", "•"),
        ("alias_type", "VARCHAR(50)", "•"),
        ("notes", "TEXT", "•"),
        ("created_at", "TIMESTAMPTZ", "•"),
    ], header_color="#166534", badge_color="#86EFAC")

    # ---------------- 3. DISPENSARY & FULFILLMENT CORE (BOTTOM LEFT / CENTER) ----------------
    draw_table(10, 10, 48, 38, "dispensary", "PHARMACY", [
        ("dispensary_id", "SERIAL", "PK"),
        ("hospital_id", "INTEGER", "FK"),
        ("name", "VARCHAR(200)", "•"),
        ("license_number", "VARCHAR(100)", "UQ"),
        ("latitude", "NUMERIC(10,7)", "•"),
        ("longitude", "NUMERIC(10,7)", "•"),
        ("address", "TEXT", "•"),
        ("avg_prep_minutes", "INTEGER", "•"),
        ("is_24x7", "BOOLEAN", "•"),
        ("is_active", "BOOLEAN", "•"),
    ], header_color="#B45309", badge_color="#FBBF24")

    draw_table(68, 10, 52, 40, "dispensary_request", "FULFILLMENT QUEUE", [
        ("request_id", "SERIAL", "PK"),
        ("prescription_id", "INTEGER", "FK"),
        ("dispensary_id", "INTEGER", "FK"),
        ("patient_id", "INTEGER", "FK"),
        ("pickup_code", "VARCHAR(10)", "•"),
        ("status", "request_status", "•"),
        ("verification_signature", "VARCHAR(100)", "•"),
        ("reconsult_reason", "TEXT", "•"),
        ("verified_at", "TIMESTAMPTZ", "•"),
        ("dispensed_at", "TIMESTAMPTZ", "•"),
    ], header_color="#C2410C", badge_color="#FB923C")

    draw_table(126, 62, 54, 34, "dispensary_request_item", "DISPENSE ITEMS", [
        ("item_id", "SERIAL", "PK"),
        ("request_id", "INTEGER", "FK"),
        ("medicine_id", "INTEGER", "FK"),
        ("quantity", "INTEGER", "•"),
        ("decision", "dispense_decision", "•"),
        ("substitute_medicine_id", "INTEGER", "FK"),
        ("pharmacist_notes", "TEXT", "•"),
    ], header_color="#EA580C", badge_color="#FDBA74")

    draw_table(126, 10, 54, 38, "inventory_dispensary_stock", "ATOMIC INVENTORY", [
        ("inventory_id", "SERIAL", "PK"),
        ("dispensary_id", "INTEGER", "FK"),
        ("medicine_id", "INTEGER", "FK"),
        ("available_quantity", "INTEGER", "•"),
        ("reserved_quantity", "INTEGER", "•"),
        ("unit_price", "NUMERIC(10,2)", "•"),
        ("batch_number", "VARCHAR(50)", "•"),
        ("expiry_date", "DATE", "•"),
        ("reorder_threshold", "INTEGER", "•"),
        ("last_restocked_at", "TIMESTAMPTZ", "•"),
    ], header_color="#9A3412", badge_color="#F97316")

    # Connectors
    # users -> patient / doctor
    draw_relation(32, 138, 65, 132, color="#2DD4BF", card_src="1", card_dst="1")
    draw_relation(32, 106, 65, 102, color="#A5B4FC", card_src="1", card_dst="1")

    # hospital -> hospital_doctor / dispensary
    draw_relation(32, 62, 65, 73, color="#DDD6FE", card_src="1", card_dst="N")
    draw_relation(25, 62, 25, 48, color="#FBBF24", card_src="1", card_dst="N")

    # doctor -> hospital_doctor
    draw_relation(85, 90, 85, 84, color="#DDD6FE", card_src="1", card_dst="N")

    # patient -> prescription
    draw_relation(113, 132, 124, 132, color="#5EEAD4", card_src="1", card_dst="N")

    # doctor -> prescription
    draw_relation(113, 102, 124, 118, color="#A5B4FC", card_src="1", card_dst="N")

    # prescription -> prescription_medicine
    draw_relation(180, 127, 190, 127, color="#38BDF8", card_src="1", card_dst="N")

    # medicine -> prescription_medicine
    draw_relation(220, 98, 220, 110, color="#4ADE80", card_src="1", card_dst="N")

    # medicine -> medicine_alias
    draw_relation(220, 62, 220, 44, color="#4ADE80", card_src="1", card_dst="N")

    # prescription -> dispensary_request
    draw_relation(140, 110, 105, 50, color="#38BDF8", card_src="1", card_dst="N", rad=-0.1)

    # dispensary -> dispensary_request
    draw_relation(58, 25, 68, 25, color="#FBBF24", card_src="1", card_dst="N")

    # dispensary_request -> dispensary_request_item
    draw_relation(105, 50, 126, 75, color="#FB923C", card_src="1", card_dst="N")

    # dispensary -> inventory_dispensary_stock
    draw_relation(40, 10, 126, 20, color="#FBBF24", card_src="1", card_dst="N", rad=-0.2)

    # medicine -> inventory_dispensary_stock
    draw_relation(190, 75, 170, 48, color="#4ADE80", card_src="1", card_dst="N", rad=-0.1)

    # Legend at top right
    leg_box = FancyBboxPatch((210, 142), 40, 12, boxstyle="round,pad=0.0,rounding_size=1.0",
                             facecolor="#0B1120", edgecolor="#334155", linewidth=1.0, zorder=10)
    ax.add_patch(leg_box)
    ax.text(230, 151, "Schema Legend", fontsize=8.5, fontweight='bold', color="#F1F5F9", ha="center", va="center", zorder=11)
    
    # Legend keys
    def draw_legend_item(x, y, bg, fg, txt, desc):
        p_box = FancyBboxPatch((x, y - 0.7), 3.2, 1.4, boxstyle="round,pad=0.0,rounding_size=0.3",
                               facecolor=bg, edgecolor="none", zorder=11)
        ax.add_patch(p_box)
        ax.text(x + 1.6, y, txt, fontsize=5.5, fontweight='bold', color=fg, ha="center", va="center", zorder=12)
        ax.text(x + 4.5, y, desc, fontsize=7, color="#94A3B8", ha="left", va="center", zorder=11)

    draw_legend_item(212, 147.5, "#991B1B", "#FCA5A5", "PK", "Primary Key")
    draw_legend_item(212, 145.0, "#1E3A8A", "#93C5FD", "FK", "Foreign Key Reference")
    draw_legend_item(230, 147.5, "#78350F", "#FCD34D", "UQ", "Unique Constraint")
    draw_legend_item(230, 145.0, "#1E293B", "#64748B", "•", "Standard Field")

    plt.tight_layout()
    output_path = "docs/assets/database_structure.png"
    plt.savefig(output_path, dpi=200, bbox_inches='tight', facecolor=fig.get_facecolor(), edgecolor='none')
    plt.close()
    print(f"Generated {output_path} successfully.")


if __name__ == "__main__":
    generate_architecture()
    generate_database_schema()

