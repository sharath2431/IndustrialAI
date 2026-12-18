# IndustrialAI Stage 6 consulting report

**Demo report · 18 December 2026**  
**Scope:** Test Bottle Line · Day shift · 500 mL PET Bottle  
**Evidence source:** One manually entered Stage 5 test fixture. It is not verified factory data.

## Summary

The selected test shift recorded 10 minutes of downtime in 60 planned minutes under the reason “Equipment fault.” Availability was 83.33%; performance was 100%; quality was 80%; and OEE was 66.67%. Ask the shift lead and maintenance lead to compare stop timestamps with operator notes and work orders. The entry does not diagnose a fault, establish a recurring issue, connect the downtime to the 20 rejected units, or prove that any savings can be achieved.

## Evidence snapshot

| Date | Line | Shift | Product | Planned | Downtime | Reason | Run time | Total | Rejects | Good | Availability | Performance | Quality | OEE |
| --- | --- | --- | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-12-18 | Test Bottle Line | Day | 500 mL PET Bottle | 60 min | 10 min | Equipment fault | 50 min | 100 | 20 | 80 | 83.33% | 100% | 80% | 66.67% |

Stage 5 record reference: `#1` in the isolated browser-check database. The source summary/export filters were one day, the test line, and the test product. The associated source CSV is [`industrialai-production-entered-2026-12-01-to-2026-12-18.csv`](industrialai-production-entered-2026-12-01-to-2026-12-18.csv).

## Recommendation

**Observation:** One matching test shift logged Equipment fault downtime.

**Next action:** Ask the shift lead and maintenance lead to compare stop timestamps with operator notes and work orders. Record station, alarm code, duration, and action for repeat stops across the next 10 comparable shifts before choosing a fix.

**Owner:** Shift lead, with maintenance lead.  
**Follow-up KPI:** Fault minutes per comparable shift; review after 10 comparable shifts.

This is a verification prompt, not a diagnosis or claim of a trend.

## Ranked actions

1. **First to try — verify the stop evidence.** Compare stop timestamps with operator notes and work orders; record station, alarm code, duration, and action for 10 comparable shifts. Owner: shift lead and maintenance lead.
2. **Then — decide whether a pilot is justified.** Only proceed if comparable records verify a repeat issue; maintenance approves one safe, line-specific change. Owner: maintenance lead.
3. **In parallel — classify the rejects.** QA reviews the 20 rejected units independently; this shift does not show that the stop caused them. Owner: QA lead.

## Ranked actions

1. **First to try — verify the stop evidence.** Compare stop timestamps with operator notes and work orders; record station, alarm code, duration, and action for 10 comparable shifts. Owner: shift lead and maintenance lead.
2. **Then — decide whether a pilot is justified.** Only proceed if comparable records verify a repeat issue; maintenance approves one safe, line-specific change. Owner: maintenance lead.
3. **In parallel — classify the rejects.** QA reviews the 20 rejected units independently; this shift does not show that the stop caused them. Owner: QA lead.

## SME process assessment

| Area | Known from the prototype | Unknown | Verify onsite | Ask |
| --- | --- | --- | --- | --- |
| Production data capture | Stage 5 stores date, line, product, planned time, output, and downtime. | Whether every shift is captured and reconciled with production records. | Compare entries with shift reports and counter readings. | Plant manager and shift lead |
| Maintenance logs | Stage 5 stores downtime duration and a manually entered reason. | Stop timestamps, station, alarm code, work order, and repeat history. | Compare notes, alarms, and work orders across comparable shifts. | Shift lead and maintenance lead |
| Quality and reject coding | Stage 5 stores total and rejected units. | Reject categories and any relation to the stop. | Review QA defect classifications and timing independently. | QA lead |
| Review and follow-up | The prototype can display an owner and KPI. | The SME’s real escalation, approval, and action-close process. | Confirm ownership and approvals onsite. | Plant manager |

No maturity score is inferred from this test record.

## Editable ROI assumptions and scenarios

Assumptions: 40 comparable shifts per month; €120 potential value per recovered line-hour; €1,000 one-time cost; €50 monthly running cost. The base assumption is 5 recovered minutes per shift, bounded by the fixture’s 10 logged Equipment fault minutes. The estimate assumes recovered capacity can be used or valued at the agreed hourly rate. Do not count extra output and avoided cost for the same time.

| Scenario | Minutes recovered / shift | Gross / month | Net / month | Payback | Simple first-year ROI |
| --- | ---: | ---: | ---: | ---: | ---: |
| Low | 2 | €160 | €110 | 9.1 months | 32% |
| Base | 5 | €400 | €350 | 2.9 months | 320% |
| High | 8 | €640 | €590 | 1.7 months | 608% |

These are assumption-based estimates, not measured savings, a quotation, or a commitment. The first-year calculation assumes 12 full months at the stated run rate, before tax, discounting, and ramp-up.

## Pilot plan

1. **Baseline the next 10 comparable shifts.** The shift lead records stop timestamps, reasons, station, and notes. The maintenance lead compares work orders. Track fault minutes per comparable shift and reason-code completeness.
2. **Verify and approve one fix.** Only after a repeat issue is verified, the maintenance lead proposes one safe change on one line. Agree a pilot window with the plant manager; confirm setup and running costs, safety review, and operational risks.
3. **Compare like-for-like shifts.** The plant manager compares downtime, availability, and rejects before and after the pilot. Expand only if downtime improves, quality and safety do not worsen, and measured benefit supports cost. Otherwise revise or stop.

## Limitations

One test fixture cannot establish a recurring fault, root cause, causal connection to rejects, or achievable savings. The printed in-app report uses the current Stage 5 filters and the ROI values calculated for that same view. Factory interviews, logs, costs, and approvals are still needed before treating this as a client assessment.
