from django.contrib import admin

from .models import News, UserNews


@admin.register(News)
class NewsAdmin(admin.ModelAdmin):
    list_display = ("title", "topic", "source", "published_date")
    list_filter = ("topic", "source")
    search_fields = ("title", "full_text")
    exclude = ("saved_by",)


@admin.register(UserNews)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "moderated", "published_date")
    list_filter = ("moderated",)
    readonly_fields = ("moderated", "article", "comment")
    search_fields = ("title", "user__username")
