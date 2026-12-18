# Stage 1 — Research and planning

## Status

This is a product hypothesis and validation plan for a **bottle/packaging manufacturing SME**, the target segment selected for the project. It is not evidence from customer interviews. The factory pain points, budget, systems, and buying process below must be validated with real operators before the product is positioned as a customer solution.

## Problem hypothesis

Small bottle and packaging plants may have separate manual workflows for visual quality checks, shift production counts, rejects, and machine downtime. A local dashboard that brings inspection support and shift summaries together may help supervisors spot recurring problems sooner. The current demo does not connect to production equipment, verify actual defects, or prove that it improves output or cost.

## Proposed users to interview

- **Quality lead / inspector:** current inspection steps, defect categories, sampling frequency, false-reject costs, and how a finding is confirmed.
- **Production supervisor:** shift reporting, line changes, planned time, downtime definitions, and handover routines.
- **Maintenance lead / technician:** failure labels, maintenance records, sensor availability, and alert follow-up.
- **Plant owner / operations manager:** decision process, system access, acceptable pilot scope, and evidence required before purchase.

## Interview plan and questions

Conduct separate 30–45 minute interviews with at least two people in each role across three or more independent bottle/packaging SMEs. Ask for a recent example and observe the workflow where possible; do not lead with the proposed AI solution.

1. Walk me through the last shift where a defect or stoppage caused a problem.
2. How is the issue found, recorded, escalated, and resolved today?
3. What categories and counts are recorded, by whom, and in which system or document?
4. How do you distinguish planned stops, unplanned downtime, startup waste, and rejected units?
5. Which figures do you trust in a shift report, and where do they disagree with reality?
6. What decisions would you make differently if these figures were available sooner?
7. What camera, PLC, MES/ERP, CMMS, or spreadsheet data is available, and who can approve access?
8. What would make a pilot unsafe, too disruptive, or not worth the effort?
9. What measurable result would justify a follow-up pilot, and over what period?
10. Who owns the budget and who can stop a pilot?

Record anonymized observations, evidence, counterexamples, and open questions. Do not collect customer images or machine data until permission, privacy, retention, and licensing are agreed.

## Requirements hypothesis for the first pilot

- Keep inference and records on the local machine until a plant explicitly approves a data flow.
- Present model outputs as suggestions requiring a human decision; store the human-confirmed outcome separately from a model prediction.
- Capture production totals and downtime from a defined source, with units, shift, line/machine, timestamps, and correction history.
- Let a supervisor compare like-for-like lines and shifts over a chosen period and export the underlying records.
- Show metric definitions and missing/invalid data; do not infer missing production facts.
- Make an integration read-only first, with explicit access limits and an operator-approved fallback.

## Current architecture and gap

The existing prototype is a local React/TypeScript UI, FastAPI backend, PostgreSQL history, a YOLO bottle detector, and a scikit-learn AI4I benchmark model. Stage 5 now adds a manual shift-record path and OEE-style summaries. There is no plant integration, authentication, deployment hardening, or customer-validated requirements yet.

## Stage 1 exit criteria

Stage 1 should be called customer-validated only after interview notes support or revise the problem hypothesis, the first user and workflow are named, required data sources and permissions are confirmed, success measures are agreed, and a pilot boundary is approved. Until then, the prototype is a learning/demo project rather than a validated product plan.
