from django.contrib import admin
from .models import InterviewSession, InterviewQuestion, InterviewEvaluation, InterviewTemplate


@admin.register(InterviewTemplate)
class InterviewTemplateAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'target_role', 'interview_type', 'difficulty', 'is_active', 'created_by', 'created_at')
    list_filter = ('interview_type', 'difficulty', 'is_active')
    search_fields = ('title', 'target_role', 'created_by__username')


class InterviewQuestionInline(admin.TabularInline):
    model = InterviewQuestion
    extra = 0
    fields = ('order', 'question_text', 'question_type', 'difficulty', 'status', 'time_taken_seconds')
    readonly_fields = ('order', 'question_text', 'question_type', 'difficulty', 'time_taken_seconds')


@admin.register(InterviewSession)
class InterviewSessionAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'candidate',
        'target_role',
        'interview_type',
        'difficulty',
        'status',
        'total_questions',
        'created_at'
    )
    list_filter = ('interview_type', 'difficulty', 'status', 'created_at')
    search_fields = ('candidate__username', 'candidate__email', 'target_role')
    inlines = [InterviewQuestionInline]


@admin.register(InterviewQuestion)
class InterviewQuestionAdmin(admin.ModelAdmin):
    list_display = ('id', 'session', 'order', 'question_type', 'difficulty', 'status', 'time_taken_seconds')
    list_filter = ('question_type', 'difficulty', 'status')
    search_fields = ('question_text', 'session__candidate__username')


@admin.register(InterviewEvaluation)
class InterviewEvaluationAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'session',
        'overall_score',
        'performance_rating',
        'communication_score',
        'confidence_score',
        'technical_relevance_score',
        'professionalism_score',
        'evaluated_at',
    )
    list_filter = ('performance_rating', 'evaluated_at')
    search_fields = ('session__candidate__username', 'session__target_role')
