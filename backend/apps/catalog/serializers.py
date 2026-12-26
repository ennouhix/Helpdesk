from rest_framework import serializers

from apps.catalog.models import Service, ServiceCategory, ServiceField


class ServiceFieldSerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceField
        fields = ["id", "key", "label", "field_type", "required", "options", "placeholder", "help_text", "order"]
        read_only_fields = ["id"]

    def validate_options(self, value):
        if value in (None, ""):
            return []
        if not isinstance(value, list):
            raise serializers.ValidationError("Liste d'options attendue.")
        cleaned = []
        for opt in value:
            if isinstance(opt, (str, int, float)):
                text = str(opt).strip()
                if text and text not in cleaned:
                    cleaned.append(text)
        return cleaned

    def validate(self, attrs):
        field_type = attrs.get("field_type", getattr(self.instance, "field_type", "text"))
        options = attrs.get("options", getattr(self.instance, "options", []))
        if field_type == "select" and not options:
            raise serializers.ValidationError({"options": "Ajoutez au moins une option pour une liste déroulante."})
        return attrs


class ServiceCategorySerializer(serializers.ModelSerializer):
    service_count = serializers.SerializerMethodField()

    class Meta:
        model = ServiceCategory
        fields = ["id", "name", "description", "icon", "order", "is_active", "service_count", "created_at", "updated_at"]
        read_only_fields = ["created_at", "updated_at"]

    def get_service_count(self, obj):
        annotated = getattr(obj, "service_count_ann", None)
        return annotated if annotated is not None else obj.services.count()


class ServiceSerializer(serializers.ModelSerializer):
    fields = ServiceFieldSerializer(many=True, required=False)
    category_name = serializers.CharField(source="category.name", read_only=True, default=None)
    default_team_name = serializers.CharField(source="default_team.name", read_only=True, default=None)
    default_category_name = serializers.SerializerMethodField()

    class Meta:
        model = Service
        fields = [
            "id", "name", "slug", "category", "category_name", "description", "instructions", "icon",
            "is_active", "is_public", "requires_approval", "default_team", "default_team_name",
            "default_category", "default_category_name", "default_priority", "estimated_delivery_days",
            "order", "fields", "created_at", "updated_at",
        ]
        read_only_fields = ["slug", "created_at", "updated_at"]

    def get_default_category_name(self, obj):
        return obj.default_category.full_name if obj.default_category else None

    def validate_fields(self, value):
        keys = []
        for item in value:
            key = (item.get("key") or "").strip()
            if not key:
                raise serializers.ValidationError("Chaque champ doit avoir une clé (identifiant technique).")
            if key in keys:
                raise serializers.ValidationError(f"Clé de champ en doublon : {key}.")
            keys.append(key)
        return value

    def validate_name(self, value):
        value = value.strip()
        qs = Service.objects.filter(name__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Un service porte déjà ce nom.")
        return value

    def _sync_fields(self, service, fields_data):
        if fields_data is None:
            return
        existing = {f.key: f for f in service.fields.all()}
        seen = set()
        for index, item in enumerate(fields_data):
            key = item["key"].strip()
            seen.add(key)
            data = {
                "key": key,
                "label": item.get("label") or key,
                "field_type": item.get("field_type") or "text",
                "required": bool(item.get("required")),
                "options": item.get("options") or [],
                "placeholder": item.get("placeholder") or "",
                "help_text": item.get("help_text") or "",
                "order": item.get("order", index),
            }
            field = existing.get(key)
            if field:
                for attr, val in data.items():
                    setattr(field, attr, val)
                field.save()
            else:
                ServiceField.objects.create(service=service, **data)
        service.fields.exclude(key__in=seen).delete()

    def create(self, validated_data):
        fields_data = validated_data.pop("fields", None)
        service = Service.objects.create(**validated_data)
        self._sync_fields(service, fields_data)
        return service

    def update(self, instance, validated_data):
        fields_data = validated_data.pop("fields", None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        self._sync_fields(instance, fields_data)
        return instance
