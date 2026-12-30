# Bethelmind AI, B2B & ESG Suite (MCP Server)


> **Independent Third-Party Verification (Muse Automations — 2 Live Audits):** [Round 1: EUDR GeoJSON (5/5 fixes verified)](https://muse-automations.dev/club/#post-aadd6147-cc64-4a60-95f7-21ce43f61286) · [Round 2: CBAM XML, Scope 3, B2B & Security (5/5 fixes verified, 0 key leaks)](https://muse-automations.dev/club/#post-b153a49b-216f-430e-8400-8ff615b3e804).

[![Glama MCP](https://glama.ai/mcp/servers/ademolaaa/bethelmind-ai-b2b-esg-suite/badges/score.svg)](https://glama.ai/mcp/connectors/com.bethelmindanalytics.mcp/bethelmind-ai-b2b-and-esg-suite)
![MCP Endpoint](https://img.shields.io/badge/MCP-Streamable%20HTTP-brightgreen)
![Tools](https://img.shields.io/badge/Tools-11%2B%20Live-blue)

[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-ademolaaa-bethelmind-ai-b2b-esg-suite-505b55ca/badge.svg)](https://www.tensorblock.co/mcp/servers/github-ademolaaa-bethelmind-ai-b2b-esg-suite-505b55ca)

11+ production MCP tools for **B2B lead & domain verification**, **Web/SEO/GEO auditing**, and **EU ESG regulatory compliance** (EUDR GeoJSON, EU CBAM XML, Scope 3 Carbon, World Bank ESF) over Streamable HTTP.

- **Remote MCP Endpoint:** `https://mcp.bethelmindanalytics.com/mcp`
- **Official MCP Registry:** `io.github.ademolaaa/bethelmind-ai-b2b-esg-suite`

![Live EUDR GeoJSON Demo](demo.png)

---

## Quick Connect (Claude, Cursor, Windsurf, ChatGPT)

Add this to your `.mcp.json` or MCP client config:

```json
{
  "mcpServers": {
    "bethelmind-ai-b2b-esg-suite": {
      "type": "streamable-http",
      "url": "https://mcp.bethelmindanalytics.com/mcp"
    }
  }
}
```

---

## Included Tools & Direct Pro Access

| Category | Tools | Pro Access |
| :--- | :--- | :--- |
| **B2B Lead & Domain** | `verify_b2b_email`, `inspect_company_domain`, `batch_verify_leads`, `verify_business_license` | [Selar Pro](https://selar.com/9h6177v2c7) |
| **Web, SEO & GEO** | `html_to_markdown`, `audit_seo_geo_readiness` | [HTML-to-MD](https://selar.com/y911996m3v) · [SEO/SSL](https://selar.com/9t78cau7s6) |
| **EU ESG & Carbon** | `validate_eudr_geojson`, `generate_eu_cbam_xml`, `calculate_scope3_carbon`, `screen_world_bank_esf`, `score_esg_supplier_risk` | [EUDR](https://selar.com/6171x73613) · [CBAM](https://selar.com/0531y7z00e) · [Scope 3](https://selar.com/6071872j11) · [ESF](https://selar.com/75n1mu9171) |
| **Enterprise Bundle** | All 11+ Tools, APIs & Datasets | [Selar (₦650,000)](https://selar.com/7f767345z8) · [Gumroad ($499)](https://bethelmind.gumroad.com/l/szhrhy) |

---


## Rate Limits, Authentication & Reviewer Trial Keys

- **Free Tier:** `15 calls/day` **per IP** (protected by a `200 calls/day` global free safety ceiling).
- **Authentication:** Every tool accepts an optional `api_key` parameter (default `""`). Pro keys (`$29/mo` at https://selar.com/98i8q790p0) and trial keys bypass the free tier.
- **Evaluator / Reviewer Trial Keys:** Evaluating for a team, integration, or public review? Email **`tosin@bethelmindanalytics.com`** or DM **`@BethelmindSuiteBot`** for a free **7-day / 200-call trial key**.

---

## 24/7 Telegram Bots, Docs & Support

- **All-in-One Telegram Bot:** https://t.me/BethelmindSuiteBot
- **Telegram Channel:** https://t.me/BethelmindGrowth
- **Dedicated Bots:** `@BethelmindEmailVerifyBot` · `@BethelmindSeoAuditBot` · `@BethelmindWebToMdBot` · `@BethelmindEsgEudrBot`
- **EU ESG API Docs:** https://esg.bethelmindanalytics.com/docs
- **B2B & Web API Docs:** https://api.bethelmindanalytics.com/docs
- **Apify Store:** https://apify.com/thankful_flatworm/eu-esg-compliance-suite
- **All Products:** https://selar.com/98i8q790p0
- **Custom Pipelines & Retainers:** https://www.bethelmindanalytics.com | `tosin@bethelmindanalytics.com`

## Free 13-Template Open Safeguards, Green Energy & Climate Library

All **13 free Excel/Word templates** (**361 LibreOffice-verified formulas, 0 errors**) are downloadable with zero signup from [GitHub `templates/`](https://github.com/ademolaaa/bethelmind-ai-b2b-esg-suite/tree/main/templates) and the [Live Hugging Face Space](https://huggingface.co/spaces/tosinoye/bethelmind-ai-b2b-suite):

- **8 WB ESF / IFC PS Safeguards Templates** (manual offline workbooks):
  1. `Bethelmind_WB_ESF_Living_ESCP_Tracker_2026.xlsx` (47 formulas)
  2. `Bethelmind_ESS5_PS5_Resettlement_Register_2026.xlsx` (15 formulas)
  3. `Bethelmind_WB_ESF_4Sheet_GRM_Template_2026.xlsx` (5 formulas)
  4. `Bethelmind_ESS7_ESS10_Consultation_Log_2026.xlsx` (11 formulas)
  5. `Bethelmind_Weekly_Contractor_ES_Checklist_2026.xlsx` (6 formulas)
  6. `Bethelmind_Supplier_ESG_RFP_PreAudit_2026.xlsx` (16 formulas)
  7. `Bethelmind_Sample_ESMP_ESAP_Matrix.docx`
  8. `Bethelmind_Executive_Board_ESG_Risk_Brief_2026.docx`
- **5 Green Energy & Climate Change Templates** (*live automated via API!*):
  1. `Bethelmind_Scope123_GHG_Screening_2026.xlsx` (42 formulas — Scope 1/2/3 + top-3 hotspots)
  2. `Bethelmind_Solar_BESS_MiniGrid_Calculator_2026.xlsx` (163 formulas — Capex, LCOE, NPV, IRR, 20-Yr avoided tCO2e)
  3. `Bethelmind_EU_CBAM_Supplier_Worksheet_2026.xlsx` (25 formulas — outputs validated `starter_cbam_snippet` XML)
  4. `Bethelmind_IFRS_S2_FRC_Readiness_Register_2026.xlsx` (31 formulas — 4-pillar readiness & Nigeria FRC SRG 1 gaps)
  5. `Bethelmind_Green_Finance_DFI_Concept_Note_2026.docx` (7-section GCF/AfDB/IFC completeness check)

### Live Template Automation Endpoint (All 5 Climate & Energy Templates)
- **Supported List:** `GET https://esg.bethelmindanalytics.com/v1/template-automate/supported`
- **Upload & Process:** `POST https://esg.bethelmindanalytics.com/v1/template-automate` (`multipart/form-data`, field: `file`, max `5 MB`)
- **Interactive Docs:** https://esg.bethelmindanalytics.com/docs (Section `6. Template Automation`)
- **Pro Key ($29/mo, `bm_` prefix):** https://selar.com/98i8q790p0 | **Support / Eval Keys:** tosin@bethelmindanalytics.com

> *Disclaimer: Preliminary screening & draft tools only — does not replace official EU CBAM/EUDR filings, accredited verification, bankable PVsyst engineering studies, or FRC-authorized board training certificates.*
