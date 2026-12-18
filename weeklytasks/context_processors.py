from __future__ import annotations

from django.utils import timezone

from .models import WeeklyDutyTask
from .services.current_assignments import (
    current_shift_roster,
    current_weekly_task_assignments,
)
from .services.chemical_analysis import (
    WATER_TREATMENT_CHEMICAL_ANALYSIS,
    current_chemical_analysis_task_assignments,
)


def _empty_context():
    return {
        "weekly_tasks_current_shift": None,
        "weekly_tasks_current_roster_date": None,
        "weekly_tasks_current_assignments": [],
        "weekly_tasks_current_task_analysts": {},
        "water_treatment_chemical_analysis": None,
        "water_treatment_chemical_analysis_task": None,
        "water_treatment_chemical_analysis_analysts": [],
        "water_treatment_chemical_analysis_shift": None,
        "water_treatment_chemical_analysis_roster_date": None,
    }


def water_treatment_chemical_analysis_context(request):
    """Expose current owners only when weekly ownership and SC roster agree."""
    context = _empty_context()
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return context

    # sc.context_processors.shift_context runs first and publishes the plant
    # and active shift it resolved. The shared resolver below is also used by
    # SC, so the weekly ownership query cannot fall back to a different shift.
    shift_data = getattr(request, "_sc_shift_context", {}) or {}
    plant = shift_data.get("plant")
    treatment_plant_id = getattr(plant, "pk", None) or getattr(
        user,
        "assigned_treatment_plant_id",
        None,
    )
    section_id = getattr(user, "section_id", None)
    now = shift_data.get("now") or timezone.localtime()

    if treatment_plant_id and section_id:
        roster = current_shift_roster(
            treatment_plant_id=treatment_plant_id,
            section_id=section_id,
            now=now,
        )
        if roster["shift"]:
            assignments = list(current_weekly_task_assignments(
                treatment_plant_id=treatment_plant_id,
                section_id=section_id,
                now=now,
            ))
            analysts_by_task = {}
            for assignment in assignments:
                analysts_by_task.setdefault(assignment.task_id, []).append(
                    assignment.user
                )
            context.update({
                "weekly_tasks_current_shift": roster["shift"],
                "weekly_tasks_current_roster_date": roster["roster_date"],
                "weekly_tasks_current_assignments": assignments,
                "weekly_tasks_current_task_analysts": analysts_by_task,
            })

    if not treatment_plant_id:
        return context

    from ca.analyst_eligibility import (
        eligible_chemical_analysts,
        laboratory_section_for_plant,
    )

    laboratory_section = laboratory_section_for_plant(treatment_plant_id)
    if laboratory_section is None:
        return context

    laboratory_roster = current_shift_roster(
        treatment_plant_id=treatment_plant_id,
        section_id=laboratory_section.pk,
        now=now,
    )
    active_shift = laboratory_roster["shift"]
    roster_date = laboratory_roster["roster_date"]
    if active_shift is None:
        return context

    task = (
        WeeklyDutyTask.objects
        .select_related(
            "week",
            "week__schedule",
            "task_template",
            "treatment_plant",
            "section",
        )
        .filter(
            task_template__name__iexact=WATER_TREATMENT_CHEMICAL_ANALYSIS,
            task_template__is_active=True,
            treatment_plant_id=treatment_plant_id,
            section_id=laboratory_section.pk,
            week__start_date__lte=roster_date,
            week__end_date__gte=roster_date,
            week__schedule__treatment_plant_id=treatment_plant_id,
            week__schedule__section_id=laboratory_section.pk,
            section__is_active=True,
        )
        .order_by("-week__start_date", "-created_at")
        .first()
    )
    if task is None:
        return context

    assignments = current_chemical_analysis_task_assignments(
        treatment_plant_id=treatment_plant_id,
        section_id=laboratory_section.pk,
        now=now,
        task=task,
    )
    eligible_ids = eligible_chemical_analysts(
        treatment_plant_id=treatment_plant_id,
    ).values("pk")
    analysts = [
        assignment.user
        for assignment in assignments.filter(user_id__in=eligible_ids)
    ]
    context.update({
        "water_treatment_chemical_analysis": {
            "task": task,
            "analysts": analysts,
            "analyst_count": len(analysts),
            "active": bool(analysts),
        },
        "water_treatment_chemical_analysis_task": task,
        "water_treatment_chemical_analysis_analysts": analysts,
        "water_treatment_chemical_analysis_shift": active_shift,
        "water_treatment_chemical_analysis_roster_date": roster_date,
    })
    return context
