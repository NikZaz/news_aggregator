from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.db.models.functions import Lower
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import CreatePostForm, LoginForm, ModerationForm, RegistrationForm
from .models import News, Topic, UserNews


class SearchLower(Lower):
    def as_sqlite(self, compiler, connection, **extra):
        return self.as_sql(compiler, connection, function="news_lower", **extra)


def index_view(request, saved=False):
    query = request.GET.get("q", "").strip()[:100]
    topic = request.GET.get("topic", "")
    if topic not in Topic.values:
        topic = ""
    items = request.user.saved_news.all() if saved else News.objects.all()
    if topic:
        items = items.filter(topic=topic)
    if query:
        items = items.alias(head=SearchLower("title"), body=SearchLower("full_text")).filter(
            Q(head__contains=query.lower()) | Q(body__contains=query.lower())
        )
    page = Paginator(items.order_by("-published_date", "-pk"), 10).get_page(request.GET.get("page"))
    stories = list(page)
    return render(
        request,
        "index.html",
        {
            "page": page,
            "q": query,
            "topic": topic,
            "topics": Topic.choices,
            "saved": saved,
            "featured": stories[0] if stories else None,
            "latest": stories[1:5],
            "more": stories[5:],
            "feed_url": "saved" if saved else "home",
        },
    )


@login_required
def saved_view(request):
    return index_view(request, saved=True)


@require_POST
@login_required
def bookmark(request, news_id):
    item = get_object_or_404(News, pk=news_id)
    if request.POST.get("action") == "remove":
        item.saved_by.remove(request.user)
    else:
        item.saved_by.add(request.user)
    return redirect("news_detail", news_id=news_id)


def registration_view(request):
    form = RegistrationForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        user = form.save(commit=False)
        user.set_password(form.cleaned_data["password"])
        try:
            with transaction.atomic():
                user.save()
        except IntegrityError:
            form.add_error("username", "Это имя уже занято.")
        else:
            login(request, user)
            return redirect("home")
    return render(request, "registration.html", {"form": form})


def login_view(request):
    form = LoginForm(request, data=request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        login(request, form.get_user())
        target = request.GET.get("next", "")
        if url_has_allowed_host_and_scheme(
            target, {request.get_host()}, require_https=request.is_secure()
        ):
            return redirect(target)
        return redirect("home")
    return render(request, "login.html", {"form": form})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("home")


def news_detail(request, news_id):
    news = get_object_or_404(News, pk=news_id)
    can_delete = request.user.is_superuser
    if request.method == "POST" and can_delete and request.POST.get("confirm_delete") == "yes":
        news.delete()
        messages.success(request, "Новость удалена.")
        return redirect("home")
    return render(
        request,
        "news_detail.html",
        {
            "news": news,
            "can_delete": can_delete,
            "confirm_delete": can_delete and "delete" in request.POST,
            "bookmarked": request.user.is_authenticated
            and news.saved_by.filter(pk=request.user.pk).exists(),
            "related": News.objects.filter(topic=news.topic)
            .exclude(pk=news.pk)
            .order_by("-published_date")[:3],
        },
    )


@login_required
def create_post_view(request):
    form = CreatePostForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        submission = form.save(commit=False)
        submission.user = request.user
        submission.save()
        messages.success(request, "Новость отправлена на проверку. Следите за статусом в профиле.")
        return redirect("profile")
    return render(request, "create_post.html", {"form": form})


@user_passes_test(lambda u: u.is_superuser)
def moder_post_view(request):
    if request.method == "POST":
        form = ModerationForm(request.POST)
        if not form.is_valid():
            messages.error(
                request, next(iter(form.non_field_errors()), "Проверьте решение и комментарий.")
            )
            return redirect("moder_post")
        info = form.cleaned_data
        approve = info["moderation_decision"] == "approve"
        pk = info["user_news_id"]
        with transaction.atomic():
            # Only the transaction that changes the pending flag may publish.
            claimed = UserNews.objects.filter(pk=pk, moderated=False).update(
                moderated=True, comment="" if approve else info["comment"]
            )
            if not claimed:
                messages.info(request, "Заявка уже обработана или удалена.")
            elif approve:
                post = UserNews.objects.get(pk=pk)
                post.article = News.objects.create(
                    title=post.title,
                    image_url=post.image_url,
                    topic=post.topic,
                    full_text=post.full_text,
                    source="Читатели БИНФ",
                )
                post.save(update_fields=["article"])
                messages.success(request, "Новость опубликована.")
            else:
                messages.success(request, "Автор увидит причину отказа в профиле.")
        return redirect("moder_post")
    queue = (
        UserNews.objects.filter(moderated=False)
        .select_related("user")
        .order_by("published_date", "pk")
    )
    return render(
        request, "moder_post.html", {"queue": Paginator(queue, 8).get_page(request.GET.get("page"))}
    )


@login_required
def profile_view(request):
    if request.user.is_superuser:
        return redirect("profile_admin")
    return _profile(request)


@login_required
def profile_admin_view(request):
    if not request.user.is_superuser:
        return redirect("profile")
    return _profile(request)


def _profile(request):
    posts = UserNews.objects.filter(user=request.user).order_by("-published_date")
    return render(
        request,
        "profile.html",
        {
            "posts": Paginator(posts, 10).get_page(request.GET.get("page")),
            "pending": UserNews.objects.filter(moderated=False).count()
            if request.user.is_superuser
            else 0,
        },
    )


def information(request, section):
    return render(request, f"BINF_{section}.html")
