from django.conf import settings
from django.db import models
from django.utils import timezone


class Topic(models.TextChoices):
    WORLD = "world", "В мире"
    SOCIETY = "society", "Общество"
    TECHNOLOGY = "tech", "Технологии"
    SCIENCE = "science", "Наука"
    ECONOMY = "economy", "Экономика"
    SPORT = "sport", "Спорт"
    POLITICS = "politics", "Политика"
    FINANCE = "finance", "Финансы"


class News(models.Model):
    title = models.CharField(max_length=255)
    url = models.URLField(max_length=1024, blank=True)
    image_url = models.URLField(max_length=1024, blank=True)
    full_text = models.TextField(blank=True)
    published_date = models.DateTimeField(default=timezone.now, db_index=True)
    topic = models.CharField(
        max_length=16, choices=Topic.choices, default=Topic.SOCIETY, db_index=True
    )
    source = models.CharField(max_length=80, blank=True)
    # Null for existing rows and submissions. Concurrent imports share a unique key.
    import_key = models.CharField(
        max_length=1024, null=True, blank=True, unique=True, editable=False
    )
    saved_by = models.ManyToManyField(
        settings.AUTH_USER_MODEL, related_name="saved_news", blank=True
    )

    def __str__(self):
        return self.title

    @property
    def is_demo(self):
        return bool(self.import_key and self.import_key.startswith("demo:"))

    @property
    def cover(self):
        if self.is_demo:
            from django.templatetags.static import static

            return static("images/demo/" + self.import_key[5:] + ".jpg")
        return self.image_url if self.image_url.startswith(("https://", "http://")) else ""

    @property
    def source_link(self):
        return self.url if self.url.startswith(("https://", "http://")) else ""


class UserNews(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    topic = models.CharField(max_length=16, choices=Topic.choices, default=Topic.SOCIETY)
    image_url = models.URLField(max_length=1024, blank=True)
    full_text = models.TextField()
    moderated = models.BooleanField(default=False)
    published_date = models.DateTimeField(auto_now_add=True)
    comment = models.TextField(blank=True, null=True)
    article = models.OneToOneField(News, blank=True, null=True, on_delete=models.SET_NULL)

    def __str__(self):
        return self.title

    @property
    def status(self):
        if not self.moderated:
            return "На проверке"
        return "Отклонено" if self.comment else "Одобрено"
