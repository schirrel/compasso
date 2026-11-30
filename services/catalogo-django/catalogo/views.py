from rest_framework import mixins, viewsets
from rest_framework.permissions import IsAuthenticated

from .models import Studio, Lesson, LessonSession
from .serializers import (
    StudioSerializer,
    LessonSerializer,
    StudioManageSerializer,
    LessonManageSerializer,
    LessonSessionManageSerializer,
)
from .core.events import (
    publish_event,
    publish_lesson_published,
    publish_lesson_updated,
    session_canceled_payload,
    publish_session_canceled
)

# Public apis
class StudioViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = StudioSerializer

    def get_queryset(self):
        return Studio.objects.filter(approved=True)


class LessonViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = LessonSerializer

    def get_queryset(self):
        return (
            Lesson.objects.filter(published=True, studio__approved=True)
            .select_related("studio")
            .prefetch_related("sessions")
        )

# Partner API: authenticated, limited to the caller's own records.
class ManageViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [IsAuthenticated]

class ManageStudioViewSet(ManageViewSet):
    serializer_class = StudioManageSerializer

    def get_queryset(self):
        return Studio.objects.filter(owner_id = self.request.user.id)

    def perform_create(self, serializer):
        serializer.save(owner_id = self.request.user.id, created_by = self.request.user.id)

    def get(self, request, pk):
        return self.retrieve(request, pk)

class ManageLessonViewSet(ManageViewSet):
    serializer_class = LessonManageSerializer

    def get_queryset(self):
        return Lesson.objects.filter(studio__owner_id = self.request.user.id).select_related("studio", "instructor")

    def perform_create(self, serializer):
        lesson = serializer.save(created_by=self.request.user.id, updated_by=self.request.user.id)
        if lesson.published:
            publish_lesson_published(lesson)

    def perform_update(self, serializer):
        was_published = serializer.instance.published
        lesson = serializer.save(updated_by=self.request.user.id)
        if lesson.published and not was_published:
            publish_lesson_published(lesson)
        elif lesson.published or was_published:
            publish_lesson_updated(lesson)

class ManageLessonSessionViewSet(mixins.DestroyModelMixin, ManageViewSet):
    serializer_class = LessonSessionManageSerializer

    def get_queryset(self):
        return (
            LessonSession.objects.filter(lesson__studio__owner_id=self.request.user.id)
            .select_related("lesson", "lesson__studio")
        )

    def perform_create(self, serializer):
        session = serializer.save(created_by=self.request.user.id, updated_by=self.request.user.id)
        publish_lesson_updated(session.lesson)

    def perform_update(self, serializer):
        session = serializer.save(updated_by=self.request.user.id)
        publish_lesson_updated(session.lesson)

    def perform_destroy(self, instance):
        instance.delete()
        publish_session_canceled(instance)
