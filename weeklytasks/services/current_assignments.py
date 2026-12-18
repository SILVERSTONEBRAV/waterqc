"""Shared weekly task ownership and active Shift Control roster queries."""

from django.db.models import F
from django.utils import timezone


def current_shift_roster(*, treatment_plant_id, section_id, now=None):
    """Return the active SC shift, its roster date and present rostered staff."""
    from sc.models import ShiftAssignment, ShiftSectionRequirement
    from sc.services.shift_service import (
        get_active_shift_for_plant,
        get_roster_date_for_shift,
    )

    now = now or timezone.now()
    if timezone.is_naive(now):
        now = timezone.make_aware(now)
    now = timezone.localtime(now)

    shift = get_active_shift_for_plant(
        treatment_plant_id,
        section_id=section_id,
        now=now,
    )
    roster_date = get_roster_date_for_shift(shift, now=now) if shift else None
    if (
        shift is None
        or roster_date is None
        or not ShiftSectionRequirement.objects.filter(
            shift_id=shift.pk,
            section_id=section_id,
            section__is_active=True,
        ).exists()
    ):
        return {
            "now": now,
            "shift": None,
            "roster_date": None,
            "rostered_user_ids": (),
        }

    temporary_supervisor_ids = ShiftAssignment.objects.filter(
        shift_id=shift.pk,
        date=roster_date,
        is_deleted=False,
        temp_supervisor_id__isnull=False,
        temp_supervisor_start__lte=now,
        temp_supervisor_end__gt=now,
    ).values_list("temp_supervisor_id", flat=True)

    rostered_user_ids = (
        ShiftAssignment.objects.filter(
            shift_id=shift.pk,
            date=roster_date,
            is_deleted=False,
            shift__is_deleted=False,
            shift__treatment_plant_id=treatment_plant_id,
            staff__is_active=True,
            staff__assigned_treatment_plant_id=treatment_plant_id,
            staff__section_id=section_id,
            attendance_status__in=(
                ShiftAssignment.ATTENDANCE_PRESENT,
                ShiftAssignment.ATTENDANCE_LATE,
            ),
        )
        .exclude(staff_id__in=temporary_supervisor_ids)
        .values_list("staff_id", flat=True)
    )
    return {
        "now": now,
        "shift": shift,
        "roster_date": roster_date,
        "rostered_user_ids": rostered_user_ids,
    }


def current_weekly_task_assignments(
    *,
    treatment_plant_id,
    section_id,
    now=None,
    task=None,
    task_name=None,
):
    """Return owners of this week's tasks who are present on the active SC shift.

    A DailyTaskAssignment date is the shift anchor used when the weekly owner
    was selected. Ownership lasts for the complete DutyWeek, so current SC
    availability is checked independently against today's active shift.
    """
    from weeklytasks.models import DailyTaskAssignment, WeeklyDutyTask

    roster = current_shift_roster(
        treatment_plant_id=treatment_plant_id,
        section_id=section_id,
        now=now,
    )
    if roster["shift"] is None:
        return DailyTaskAssignment.objects.none()

    tasks = WeeklyDutyTask.objects.filter(
        task_template__is_active=True,
        treatment_plant_id=treatment_plant_id,
        section_id=section_id,
        week__start_date__lte=roster["roster_date"],
        week__end_date__gte=roster["roster_date"],
        week__schedule__treatment_plant_id=F("treatment_plant_id"),
        week__schedule__section_id=F("section_id"),
        section__is_active=True,
    )
    if task is not None:
        tasks = tasks.filter(pk=getattr(task, "pk", task))
    if task_name:
        tasks = tasks.filter(task_template__name__iexact=task_name)

    return (
        DailyTaskAssignment.objects.filter(
            task_id__in=tasks.values("pk"),
            date__gte=F("task__week__start_date"),
            date__lte=F("task__week__end_date"),
            user_id__in=roster["rostered_user_ids"],
            user__is_active=True,
            user__assigned_treatment_plant_id=treatment_plant_id,
            user__section_id=section_id,
        )
        .select_related(
            "task",
            "task__week",
            "task__task_template",
            "user",
            "shift",
        )
        .distinct()
        .order_by(
            "task_id",
            "user__last_name",
            "user__first_name",
            "user__username",
            "pk",
        )
    )
