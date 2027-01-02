from django.conf import settings
from django.contrib.auth import authenticate, password_validation
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.tokens import RefreshToken

from academics.models import College, Course, Regulation, Semester, Subject, University
from .models import EmailVerificationToken, StudentProfile, User


class StudentProfileSerializer(serializers.ModelSerializer):
    university_name = serializers.CharField(source="university.short_name", read_only=True)
    regulation_code = serializers.CharField(source="regulation.code", read_only=True)
    course_name = serializers.SerializerMethodField()
    semester_name = serializers.CharField(source="current_semester.name", read_only=True)

    def get_course_name(self, obj: StudentProfile) -> str | None:
        return str(obj.course) if obj.course else None
    preferred_subject_ids = serializers.PrimaryKeyRelatedField(
        source="preferred_subjects",
        queryset=Subject.objects.all(),
        many=True,
        required=False,
    )

    class Meta:
        model = StudentProfile
        fields = [
            "id",
            "university",
            "university_name",
            "regulation",
            "regulation_code",
            "college",
            "college_name",
            "course",
            "course_name",
            "current_semester",
            "semester_name",
            "semester_number",
            "enrollment_id",
            "preferred_subject_ids",
            "updated_at",
        ]
        read_only_fields = ["id", "updated_at"]


class UserSerializer(serializers.ModelSerializer):
    profile = StudentProfileSerializer(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "role",
            "is_email_verified",
            "email_verified_at",
            "dpdp_consent_accepted",
            "dpdp_consent_at",
            "privacy_notice_version",
            "is_adult_attested",
            "date_joined",
            "profile",
        ]
        read_only_fields = [
            "id",
            "email",
            "role",
            "is_email_verified",
            "email_verified_at",
            "dpdp_consent_accepted",
            "dpdp_consent_at",
            "privacy_notice_version",
            "is_adult_attested",
            "date_joined",
        ]


class RegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True, required=False)
    college_name = serializers.CharField(max_length=255)
    university = serializers.UUIDField(required=False, allow_null=True)
    university_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    regulation = serializers.UUIDField(required=False, allow_null=True)
    course = serializers.UUIDField(required=False, allow_null=True)
    course_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    current_semester = serializers.UUIDField(required=False, allow_null=True)
    semester_number = serializers.IntegerField(min_value=1, max_value=12, required=False, default=1)
    enrollment_id = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")
    dpdp_consent_accepted = serializers.BooleanField(required=False, default=True)
    is_adult_attested = serializers.BooleanField(required=False, default=True)

    def validate_email(self, value: str) -> str:
        normalized = value.strip().lower()
        if User.objects.filter(email=normalized).exists():
            raise serializers.ValidationError("A user with this email address is already registered.")
        return normalized

    def validate(self, attrs):
        password = attrs["password"]
        confirm = attrs.get("confirm_password")
        if confirm is not None and password != confirm:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})

        if attrs.get("dpdp_consent_accepted") is False:
            raise serializers.ValidationError(
                {"dpdp_consent_accepted": "DPDP data processing consent is required to register."}
            )
        if attrs.get("is_adult_attested") is False:
            raise serializers.ValidationError(
                {"is_adult_attested": "You must confirm you meet the minimum age (18+) requirement."}
            )

        temp_user = User(email=attrs.get("email", ""), full_name=attrs.get("full_name", ""))
        password_validation.validate_password(password, user=temp_user)
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        university_obj = None
        if validated_data.get("university"):
            university_obj = University.objects.filter(id=validated_data["university"]).first()
        elif validated_data.get("university_name"):
            uni_query = validated_data["university_name"].strip()
            university_obj = (
                University.objects.filter(short_name__iexact=uni_query).first()
                or University.objects.filter(name__icontains=uni_query).first()
            )
        if university_obj is None:
            university_obj = University.objects.filter(code="MAKAUT").first()

        regulation_obj = None
        if validated_data.get("regulation"):
            regulation_obj = Regulation.objects.filter(id=validated_data["regulation"]).first()

        course_obj = None
        if validated_data.get("course"):
            course_obj = Course.objects.filter(id=validated_data["course"]).first()
        elif validated_data.get("course_name"):
            course_query = validated_data["course_name"].strip()
            course_obj = (
                Course.objects.filter(code__iexact=course_query).first()
                or Course.objects.filter(name__icontains=course_query).first()
            )

        if regulation_obj is None and course_obj and course_obj.regulation_id:
            regulation_obj = course_obj.regulation

        semester_obj = None
        sem_number = validated_data.get("semester_number", 1)
        if validated_data.get("current_semester"):
            semester_obj = Semester.objects.filter(id=validated_data["current_semester"]).first()
            if semester_obj:
                sem_number = semester_obj.number
        elif course_obj:
            semester_obj = Semester.objects.filter(course=course_obj, number=sem_number).first()

        college_name = validated_data["college_name"].strip()
        college_obj = None
        if university_obj and college_name:
            college_obj = College.objects.filter(
                university=university_obj,
                name__iexact=college_name,
            ).first()

        now = timezone.now()
        notice_version = getattr(settings, "DPDP_PRIVACY_NOTICE_VERSION", "2026-12-v2")
        user = User.objects.create_user(
            email=validated_data["email"],
            password=validated_data["password"],
            full_name=validated_data["full_name"].strip(),
            role=User.Role.STUDENT,
            dpdp_consent_accepted=bool(validated_data.get("dpdp_consent_accepted", True)),
            dpdp_consent_at=now,
            privacy_notice_version=notice_version,
            is_adult_attested=bool(validated_data.get("is_adult_attested", True)),
            terms_accepted_at=now,
        )

        StudentProfile.objects.create(
            user=user,
            university=university_obj,
            regulation=regulation_obj,
            college=college_obj,
            college_name=college_name,
            course=course_obj,
            current_semester=semester_obj,
            semester_number=sem_number,
            enrollment_id=validated_data.get("enrollment_id", "").strip(),
        )
        EmailVerificationToken.issue_for_user(user)
        return user


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        email = attrs["email"].strip().lower()
        password = attrs["password"]
        user = authenticate(request=self.context.get("request"), username=email, password=password)
        if not user:
            raise serializers.ValidationError("Invalid email address or password.")
        if not user.is_active:
            raise serializers.ValidationError("This account has been deactivated.")

        refresh = RefreshToken.for_user(user)
        return {
            "user": user,
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        }


class ProfileUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, required=False)
    college_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
    university = serializers.UUIDField(required=False, allow_null=True)
    regulation = serializers.UUIDField(required=False, allow_null=True)
    college = serializers.UUIDField(required=False, allow_null=True)
    course = serializers.UUIDField(required=False, allow_null=True)
    current_semester = serializers.UUIDField(required=False, allow_null=True)
    semester_number = serializers.IntegerField(min_value=1, max_value=12, required=False)
    enrollment_id = serializers.CharField(max_length=64, required=False, allow_blank=True)
    preferred_subject_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
    )

    @transaction.atomic
    def update(self, instance: User, validated_data):
        if "full_name" in validated_data:
            instance.full_name = validated_data["full_name"].strip()
            instance.save(update_fields=["full_name"])

        profile, _ = StudentProfile.objects.get_or_create(user=instance)
        if "college_name" in validated_data:
            profile.college_name = validated_data["college_name"].strip()
        if "university" in validated_data:
            profile.university = (
                University.objects.filter(id=validated_data["university"]).first()
                if validated_data["university"]
                else None
            )
        if "regulation" in validated_data:
            profile.regulation = (
                Regulation.objects.filter(id=validated_data["regulation"]).first()
                if validated_data["regulation"]
                else None
            )
        if "college" in validated_data:
            profile.college = (
                College.objects.filter(id=validated_data["college"]).first()
                if validated_data["college"]
                else None
            )
        if "course" in validated_data:
            profile.course = (
                Course.objects.filter(id=validated_data["course"]).first()
                if validated_data["course"]
                else None
            )
        if "current_semester" in validated_data:
            sem = (
                Semester.objects.filter(id=validated_data["current_semester"]).first()
                if validated_data["current_semester"]
                else None
            )
            profile.current_semester = sem
            if sem:
                profile.semester_number = sem.number
        elif "semester_number" in validated_data:
            profile.semester_number = validated_data["semester_number"]
            if profile.course:
                matched = Semester.objects.filter(
                    course=profile.course,
                    number=validated_data["semester_number"],
                ).first()
                if matched:
                    profile.current_semester = matched

        if "enrollment_id" in validated_data:
            profile.enrollment_id = validated_data["enrollment_id"].strip()

        profile.save()

        if "preferred_subject_ids" in validated_data:
            subjects = Subject.objects.filter(id__in=validated_data["preferred_subject_ids"])
            profile.preferred_subjects.set(subjects)

        return instance


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True, required=False)

    def validate(self, attrs):
        user = self.context["request"].user
        if not user.check_password(attrs["old_password"]):
            raise serializers.ValidationError({"old_password": "Current password is incorrect."})

        confirm = attrs.get("confirm_password")
        if confirm is not None and attrs["new_password"] != confirm:
            raise serializers.ValidationError({"confirm_password": "New passwords do not match."})

        password_validation.validate_password(attrs["new_password"], user=user)
        return attrs


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class VerifyEmailSerializer(serializers.Serializer):
    token = serializers.CharField(min_length=8)


class AccountDeleteSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True)
