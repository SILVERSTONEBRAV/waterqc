"""Shared permission and Laboratory scope for Chemical Analysis analysts."""

from django.contrib.auth import get_user_model
from django.db.models import Exists, OuterRef, Q


ANALYST_PERMISSION_CODENAMES = (
    "start_chemical_analysis",
    "record_chemical_result",
    "complete_receiving_checklist",
    "complete_chemical_analysis",
)
LABORATORY_SECTION_NAME = "Laboratory"


def laboratory_section_for_plant(treatment_plant_id):
    if not treatment_plant_id:
        return None
    from core.models import Section

    return Section.objects.filter(
        treatment_plant_id=treatment_plant_id,
        name__iexact=LABORATORY_SECTION_NAME,
        is_active=True,
    ).order_by("pk").first()


def eligible_chemical_analysts(queryset=None, *, treatment_plant_id=None):
    User = get_user_model()
    queryset = (queryset if queryset is not None else User.objects.all()).filter(
        is_active=True,
    )
    if treatment_plant_id:
        section = laboratory_section_for_plant(treatment_plant_id)
        if section is None:
            return queryset.none()
        queryset = queryset.filter(
            assigned_treatment_plant_id=treatment_plant_id,
            section_id=section.pk,
        )

    for codename in ANALYST_PERMISSION_CODENAMES:
        grant = User.objects.filter(pk=OuterRef("pk")).filter(
            Q(
                groups__permissions__content_type__app_label="ca",
                groups__permissions__codename=codename,
            )
            | Q(
                user_permissions__content_type__app_label="ca",
                user_permissions__codename=codename,
            )
        )
        queryset = queryset.filter(Q(is_superuser=True) | Exists(grant))
    return queryset.distinct()
