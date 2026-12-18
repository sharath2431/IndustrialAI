from __future__ import annotations

from typing import Any


def build_recommendation(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Return a conservative, explainable rule result for one filtered Stage 5 scope."""
    records = snapshot.get("recent_records", [])
    totals = snapshot.get("totals", {})
    result = {
        "status": "insufficient_data",
        "title": "Not enough data for a recommendation",
        "observation": "No shift records match this scope.",
        "evidence": [],
        "limitation": "There are no matching records to support an observation.",
        "next_action": "Choose a scope with saved shift records, or record a completed shift first.",
        "owner": "Plant manager",
        "follow_up_kpi": "Comparable shifts recorded",
        "record_refs": [],
    }
    if not records:
        return result

    downtime_records = [row for row in records if float(row.get("downtime_minutes") or 0) > 0]
    if downtime_records and any(
        str(row.get("downtime_reason", "")).strip().casefold() in {"not recorded", "", "unknown"}
        for row in downtime_records
    ):
        result.update({
            "status": "matched",
            "title": "Improve downtime reason logging",
            "observation": "Downtime is present, but at least one stop has no usable reason code.",
            "evidence": [f"{len(downtime_records)} matching shift(s) include downtime; a reason is missing or marked unknown."],
            "limitation": "The available data cannot identify why the stops occurred or whether they repeat.",
            "next_action": "Ask the shift lead to record a consistent reason, station, start and stop time, and operator note for each stop.",
            "owner": "Shift lead",
            "follow_up_kpi": "Share of downtime minutes with a usable reason code",
            "record_refs": [row.get("id") for row in downtime_records],
        })
        return result

    equipment_faults = [
        row for row in downtime_records
        if str(row.get("downtime_reason", "")).strip().casefold() == "equipment fault"
    ]
    if equipment_faults:
        refs = [row.get("id") for row in equipment_faults]
        is_demo = bool(snapshot.get("demo_data"))
        source = snapshot.get("source")
        evidence = [
            f"{row.get('production_date')} · {row.get('line_name')} · {row.get('shift_name')} · {row.get('product_name')}: "
            f"{float(row.get('downtime_minutes') or 0):g} of {float(row.get('planned_minutes') or 0):g} planned minutes logged as Equipment fault."
            for row in equipment_faults
        ]
        if len(records) == 1 and is_demo and source == "entered":
            observation = "One matching test shift logged Equipment fault downtime."
            limitation = "This is one manually entered demo shift. It is not a diagnosis, evidence of a recurring fault, or proof of achievable savings."
        elif len(records) == 1 and source == "sample":
            observation = "One matching synthetic sample shift logged Equipment fault downtime."
            limitation = "This is one invented sample record. It is not a diagnosis, evidence of a real factory event, a recurring fault, or proof of achievable savings."
        elif len(records) == 1:
            observation = "One matching manually entered shift logged Equipment fault downtime."
            limitation = "This is one manually entered shift. It is not independently verified, a diagnosis, evidence of a recurring fault, or proof of achievable savings."
        elif source == "sample":
            observation = f"{len(equipment_faults)} matching synthetic sample shift(s) logged Equipment fault downtime."
            limitation = "These are invented sample records, not real factory events. They do not establish a real-world root cause, recurring issue, or proof of achievable savings."
        else:
            observation = f"{len(equipment_faults)} matching shift(s) logged Equipment fault downtime."
            limitation = "These selected records do not establish a root cause, a recurring issue, or proof of achievable savings. Verify them before proposing a fix."
        result.update({
            "status": "matched",
            "title": "Verify the logged equipment stop",
            "observation": observation,
            "evidence": evidence + [
                f"Availability {totals.get('availability_pct')}% · Performance {totals.get('performance_pct')}% · "
                f"Quality {totals.get('quality_pct')}% · OEE {totals.get('oee_pct')}%."
            ],
            "limitation": limitation,
            "next_action": "Ask the shift lead and maintenance lead to compare stop timestamps with operator notes and work orders. Record the station, alarm code, duration, and action for repeat stops across the next 10 comparable shifts before choosing a fix.",
            "owner": "Shift lead, with maintenance lead",
            "follow_up_kpi": "Fault minutes per comparable shift; review again after 10 comparable shifts",
            "record_refs": refs,
        })
        return result

    result.update({
        "status": "no_rule",
        "title": "No recommendation rule matched",
        "observation": "The selected records do not contain a qualifying equipment fault or missing downtime reason.",
        "evidence": [f"{snapshot.get('record_count', len(records))} shift record(s) in this scope."],
        "limitation": "Rules cover only a small set of explicit data patterns; this result does not mean the process has no opportunity.",
        "next_action": "Review the Stage 5 dashboard and choose a question that can be checked against recorded shift evidence.",
        "owner": "Plant manager",
        "follow_up_kpi": "KPI selected for the next review",
        "record_refs": [row.get("id") for row in records],
    })
    return result


def calculate_roi(payload: dict[str, float]) -> dict[str, Any]:
    base = payload["recovered_minutes_per_shift"]
    shifts = payload["comparable_shifts_per_month"]
    hourly_value = payload["value_per_recovered_hour"]
    setup = payload["one_time_cost"]
    running = payload["monthly_running_cost"]
    ceiling = payload["maximum_recoverable_minutes"]
    scenario_minutes = {
        "Low": min(base * 0.4, ceiling),
        "Base": base,
        "High": min(base * 1.6, ceiling),
    }
    scenarios = []
    for label, minutes in scenario_minutes.items():
        gross = minutes * shifts / 60 * hourly_value
        net = gross - running
        scenarios.append({
            "label": label,
            "recovered_minutes_per_shift": round(minutes, 2),
            "gross_monthly_benefit": round(gross, 2),
            "net_monthly_benefit": round(net, 2),
            "payback_months": round(setup / net, 1) if net > 0 else None,
            "simple_first_year_roi_pct": round((12 * net - setup) / setup * 100, 1) if setup > 0 else None,
        })
    return {
        "assumptions": payload,
        "scenarios": scenarios,
        "note": "Estimated scenarios only. The recovered time and hourly value are assumptions, not measured savings.",
    }


ASSESSMENT = [
    {
        "area": "Production data capture",
        "known": "Stage 5 can store a shift date, line, product, planned time, output, and downtime.",
        "unknown": "Whether the SME captures every shift consistently and reconciles entries with production records is unknown.",
        "verify": "Compare a sample of entered shifts with the shift report and counter readings.",
        "ask": "Plant manager and shift lead",
    },
    {
        "area": "Maintenance logs",
        "known": "Stage 5 stores downtime duration and a manually entered reason for each saved shift.",
        "unknown": "Stop timestamps, station, alarm code, work order, and repeat history are not established by the shift entry.",
        "verify": "Compare stop timestamps with operator notes, alarms, and work orders across comparable shifts.",
        "ask": "Shift lead and maintenance lead",
    },
    {
        "area": "Quality and reject coding",
        "known": "Stage 5 stores total and rejected units for entered shifts.",
        "unknown": "Reject types and whether rejects are associated with any stop are unknown.",
        "verify": "Review QA defect classifications and timing independently from the downtime event.",
        "ask": "QA lead",
    },
    {
        "area": "Review and follow-up ownership",
        "known": "The prototype can show an owner and follow-up KPI with a recommendation.",
        "unknown": "The SME's actual escalation, approval, and follow-up process is not established by demo data.",
        "verify": "Confirm who reviews stops, approves maintenance work, and closes actions onsite.",
        "ask": "Plant manager",
    },
]
