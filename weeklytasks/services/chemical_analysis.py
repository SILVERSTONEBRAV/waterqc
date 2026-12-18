"""Queries for current weekly Chemical Analysis owners."""

from weeklytasks.services.current_assignments import current_weekly_task_assignments


WATER_TREATMENT_CHEMICAL_ANALYSIS = "Water Treatment Chemical Analysis"


def current_chemical_analysis_task_assignments(
    *,
    treatment_plant_id,
    section_id=None,
    now=None,
    task=None,
):
    """Return Chemical Analysis task owners who also meet the active SC roster."""
    from ca.analyst_eligibility import laboratory_section_for_plant
    from weeklytasks.models import DailyTaskAssignment

    if section_id is None:
        section = laboratory_section_for_plant(treatment_plant_id)
        if section is None:
            return DailyTaskAssignment.objects.none()
        section_id = section.pk

    return current_weekly_task_assignments(
        treatment_plant_id=treatment_plant_id,
        section_id=section_id,
        now=now,
        task=task,
        task_name=WATER_TREATMENT_CHEMICAL_ANALYSIS,
    )
