"""Validation dynamique des formulaires de demande de service."""
from django.utils import timezone


def _is_empty(value):
    return value in (None, "") or (isinstance(value, str) and not value.strip())


def validate_service_data(service, raw_data):
    """Valide et nettoie les valeurs saisies pour les champs du service.

    Retourne un dict ne contenant que les clés déclarées dans le formulaire.
    """
    from rest_framework.exceptions import ValidationError

    if raw_data in (None, ""):
        raw_data = {}
    if not isinstance(raw_data, dict):
        raise ValidationError({"service_data": "Objet JSON attendu pour les champs du service."})

    cleaned = {}
    errors = {}
    for field in service.fields.all():
        value = raw_data.get(field.key)
        if field.field_type == "checkbox":
            if value is None:
                value = False
            value = bool(value)
        elif _is_empty(value):
            if field.required:
                errors[field.key] = f"Le champ « {field.label} » est obligatoire."
            continue
        else:
            if field.field_type == "number":
                try:
                    number = float(value)
                    value = int(number) if number.is_integer() else number
                except (TypeError, ValueError):
                    errors[field.key] = f"« {field.label} » doit être un nombre."
                    continue
            elif field.field_type == "email":
                value = str(value).strip()
                if "@" not in value or "." not in value.split("@")[-1]:
                    errors[field.key] = f"« {field.label} » doit être une adresse email valide."
                    continue
            elif field.field_type == "date":
                value = str(value).strip()[:10]
                try:
                    timezone.datetime.strptime(value, "%Y-%m-%d")
                except ValueError:
                    errors[field.key] = f"« {field.label} » doit être une date (AAAA-MM-JJ)."
                    continue
            elif field.field_type == "select":
                value = str(value).strip()
                options = field.options if isinstance(field.options, list) else []
                if options and value not in [str(o) for o in options]:
                    errors[field.key] = f"Valeur invalide pour « {field.label} »."
                    continue
            else:
                value = str(value).strip()
                if len(value) > 4000:
                    errors[field.key] = f"« {field.label} » dépasse la taille maximale."
                    continue
        if not field.required and field.field_type != "checkbox" and _is_empty(value):
            continue
        cleaned[field.key] = value
    if errors:
        raise ValidationError({"service_data": errors})
    return cleaned
