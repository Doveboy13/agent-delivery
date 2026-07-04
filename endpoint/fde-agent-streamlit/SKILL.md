---
name: fde-agent-streamlit-demo
description: FDE Agent hackathon demo component contract for Streamlit delivery.
version: 0.1.0
source_html: ../fde-agent-client-v7-6-skill-evolution-workbench-demo-2026-07-04.html
---

# FDE Agent Streamlit Demo

This package turns the single-file FDE Agent HTML demo into reusable HTML components
that can be rendered by a Streamlit backend.

## Runtime Boundary

- Streamlit owns state, file upload, AI calls, skill calls, and navigation.
- HTML components own visual layout only.
- Components use `{{placeholder}}` tokens. `app.py` replaces tokens before render.
- CSS and JavaScript are shared by all components through `frontend/assets/`.
- No API keys, credentials, or model calls are stored in HTML.

## Shared State

```json
{
  "workspace_id": "clawhunt-demo",
  "stage": "setup | workbench | evolution | dashboard",
  "setup_step": 1,
  "company_profile": {},
  "uploaded_files": [],
  "analysis_status": {},
  "knowledge_pack": {},
  "published": false,
  "active_skill": "voc_review_insight",
  "chat_messages": [],
  "voc_result": {},
  "feedback_queue": [],
  "skill_versions": {}
}
```

## Components

| Component | Purpose | Inputs | Output/Event |
|---|---|---|---|
| `header.html` | Global nav, current package status, quick actions | `stage`, `published`, `current_step_label` | `goto:<stage>` |
| `global_chat_drawer.html` | Persistent FDE Agent chat panel | `chat_messages`, `company_name`, `available_skills` | `chat:send`, `skill:run` |
| `step_1_mode_select.html` | Choose industry/company demo mode | `selected_industry`, `custom_industry` | `setup:set_mode` |
| `step_2_company_info.html` | Confirm company info and AI understanding seed | `company_profile` | `setup:update_company` |
| `step_3_upload_docs.html` | Upload or select internal files | `uploaded_files`, `mock_files` | `file:upload`, `file:select_mock` |
| `step_4_ai_parse.html` | Show dynamic AI parsing steps | `analysis_status`, `analysis_logs` | `analysis:start` |
| `step_5_confirm_understanding.html` | Expand/edit AI understanding cards | `company_understanding` | `understanding:update` |
| `step_6_generate_package.html` | Show generated enterprise AI rollout package | `knowledge_pack`, `skills` | `package:generate` |
| `step_7_publish_confirm.html` | Confirm publish scope and workspace release | `roles`, `permissions`, `published` | `package:publish` |
| `workbench_skill_catalog.html` | Digital employee and skill list | `roles`, `skills`, `connectors` | `skill:select` |
| `workbench_skill_detail.html` | Current skill details and role scope | `active_skill`, `role_context` | `skill:open_runner` |
| `voc_skill_runner.html` | Direct employee-facing VOC skill use | `voc_input`, `voc_result` | `skill:voc_run` |
| `voc_report.html` | VOC HTML report | `voc_result` | `report:feedback` |
| `evolution_station.html` | Feedback queue and skill version upgrade | `feedback_queue`, `skill_versions` | `feedback:accept` |

## Event Handling In Streamlit

Streamlit does not receive browser DOM events from `components.html` by default.
For the hackathon MVP, `app.py` mirrors component actions with Streamlit buttons
next to each rendered component. A future React/Streamlit custom component can
replace this with a direct JavaScript event bridge.

