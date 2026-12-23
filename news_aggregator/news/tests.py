from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .feeds import FeedError, import_source
from .models import News, Topic, UserNews


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class PortalTests(TestCase):
    def setUp(self):
        self.writer = User.objects.create_user("writer")
        self.editor = User.objects.create_superuser("editor")
        self.other = User.objects.create_user("reader")
        self.story = News.objects.create(
            title="Спутник", topic=Topic.SCIENCE, full_text="Ракета вышла на орбиту"
        )
        self.detail = reverse("news_detail", args=[self.story.pk])
        self.submission = UserNews.objects.create(
            user=self.writer,
            title="Секрет черновика",
            full_text="Содержание",
            topic=Topic.TECHNOLOGY,
        )
        self.approve = {"user_news_id": self.submission.pk, "moderation_decision": "approve"}

    def test_public_pages(self):
        for name in [
            "home",
            "index",
            "login",
            "registration",
            "binf_information",
            "binf_client",
            "binf_advertisement",
            "binf_partnership",
        ]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        self.assertContains(self.client.get(self.detail), "Ракета вышла")
        self.assertNotContains(self.client.get("/"), self.submission.title)
        self.assertEqual(self.client.get("/news/999/").status_code, 404)

    def test_search_title_body_and_topic(self):
        for query in ["спУТник", "РАКЕТА", "орбиту"]:
            result = self.client.get("/", {"q": query, "topic": "science"})
            self.assertContains(result, self.story.title)
            self.assertNotContains(
                self.client.get("/", {"q": query, "topic": "world"}), self.story.title
            )
        self.assertContains(self.client.get("/", {"q": "Луна"}), "ничего не найдено")

    def test_pagination_keeps_filters(self):
        for index in range(12):
            News.objects.create(title=f"Обзор {index}", topic=Topic.SCIENCE)
        first = self.client.get("/?q=Обзор&topic=science")
        self.assertEqual(len(first.context["page"]), 10)
        self.assertContains(first, "topic=science&amp;page=2")
        self.assertEqual(len(self.client.get("/?q=Обзор&topic=science&page=2").context["page"]), 2)

    def test_registration_login_and_logout(self):
        form = {"username": "First", "email": "user@example.org", "password": "temp-88-Forest-047"}
        self.assertRedirects(self.client.post("/registration/", form), "/")
        self.assertTrue(User.objects.get(username="first").check_password(form["password"]))
        self.assertEqual(self.client.get("/logout/").status_code, 405)
        self.client.post("/logout/")
        result = self.client.post("/registration/", {**form, "username": "second"})
        self.assertContains(result, "уже зарегистрирована")
        self.assertRedirects(self.client.post("/login/?next=https://example.org/", form), "/")
        self.client.post("/logout/")
        self.assertRedirects(self.client.post("/login/?next=/saved/", form), "/saved/")

    def test_bad_credentials_and_invalid_email(self):
        self.assertEqual(self.client.post("/login/", {}).status_code, 200)
        self.client.post("/registration/", {"username": "bob", "email": "a", "password": "123"})
        self.assertFalse(User.objects.filter(username="bob").exists())

    def test_submission_then_publication(self):
        payload = {"title": "Энергия", "topic": "economy", "full_text": "Парк у реки"}
        self.assertEqual(self.client.post("/create_post/", payload).status_code, 302)
        self.client.force_login(self.writer)
        self.assertRedirects(self.client.post("/create_post/", payload), "/profile/")
        post = UserNews.objects.get(title="Энергия")
        self.assertEqual(post.user, self.writer)
        self.assertNotContains(self.client.get("/"), post.title)
        self.client.force_login(self.editor)
        self.assertContains(self.client.get("/moder_post/"), post.title)
        self.client.post("/moder_post/", {**self.approve, "user_news_id": post.pk})
        post.refresh_from_db()
        self.assertEqual(post.article.topic, "economy")
        self.assertContains(self.client.get("/"), post.title)
        self.client.force_login(self.writer)
        self.assertContains(self.client.get("/profile/"), "Одобрено")

    def test_moderator_only(self):
        for user in [self.writer, self.other]:
            self.client.force_login(user)
            self.assertEqual(self.client.get("/moder_post/").status_code, 302)
            self.client.post("/moder_post/", self.approve)
        self.submission.refresh_from_db()
        self.assertFalse(self.submission.moderated)
        self.assertNotContains(self.client.get("/profile/"), self.submission.title)

    def test_moderation_idempotence(self):
        self.client.force_login(self.editor)
        for _ in range(2):
            self.client.post("/moder_post/", self.approve)
        self.assertEqual(News.objects.filter(title=self.submission.title).count(), 1)
        self.assertNotContains(self.client.get("/moder_post/"), self.submission.title)

    def test_publish_rolls_back_if_article_save_fails(self):
        self.client.force_login(self.editor)
        with patch("news.views.News.objects.create", side_effect=RuntimeError("save failed")):
            with self.assertRaises(RuntimeError):
                self.client.post("/moder_post/", self.approve)
        self.submission.refresh_from_db()
        self.assertFalse(self.submission.moderated)

    def test_reject_requires_private_feedback(self):
        self.client.force_login(self.editor)
        decision = {**self.approve, "moderation_decision": "reject"}
        self.assertContains(
            self.client.post("/moder_post/", decision, follow=True), "Укажите причину"
        )
        self.submission.refresh_from_db()
        self.assertFalse(self.submission.moderated)
        self.client.post("/moder_post/", {**decision, "comment": "Добавьте источник"})
        self.client.post("/moder_post/", self.approve)
        self.assertFalse(News.objects.filter(title=self.submission.title).exists())
        self.client.force_login(self.writer)
        self.assertContains(self.client.get("/profile/"), "Добавьте источник")
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get("/profile/"), "Добавьте источник")

    def test_bad_moderation_input(self):
        self.client.force_login(self.editor)
        for pk in ["bad", 98765, 2**65]:
            response = self.client.post(
                "/moder_post/", {**self.approve, "user_news_id": pk}, follow=True
            )
            self.assertEqual(response.status_code, 200)
        self.assertEqual(News.objects.count(), 1)

    def test_bookmarks_are_private(self):
        url = reverse("bookmark", args=[self.story.pk])
        self.assertEqual(self.client.post(url).status_code, 302)
        self.client.force_login(self.writer)
        self.assertEqual(self.client.get(url).status_code, 405)
        for _ in range(2):
            self.client.post(url)
        self.assertEqual(self.writer.saved_news.count(), 1)
        self.assertContains(self.client.get("/saved/"), self.story.title)
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get("/saved/"), self.story.title)
        self.client.force_login(self.writer)
        self.client.post(url, {"action": "remove"})
        self.assertEqual(self.writer.saved_news.count(), 0)

    def test_csrf_on_writes(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.editor)
        self.assertEqual(client.post("/moder_post/", self.approve).status_code, 403)

    def test_image_validation_and_text_escaping(self):
        self.client.force_login(self.writer)
        self.client.post(
            "/create_post/",
            {"title": "Bad", "image_url": "ftp://example.org/photo", "full_text": "bad"},
        )
        self.assertFalse(UserNews.objects.filter(title="Bad").exists())
        self.story.full_text = "<b>test</b>"
        self.story.save()
        self.assertContains(self.client.get(self.detail), "&lt;b&gt;test&lt;/b&gt;")

    def test_delete_permission_and_confirmation(self):
        self.client.force_login(self.writer)
        self.client.post(self.detail, {"confirm_delete": "yes"})
        self.client.force_login(self.editor)
        self.assertContains(self.client.post(self.detail, {"delete": ""}), "Да, удалить")
        self.assertTrue(News.objects.filter(pk=self.story.pk).exists())
        self.client.post(self.detail, {"confirm_delete": "yes"})
        self.assertFalse(News.objects.filter(pk=self.story.pk).exists())

    def test_demo_is_repeatable(self):
        for _ in range(2):
            call_command("seed_demo", stdout=StringIO())
        self.assertEqual(News.objects.count(), 12)
        self.assertTrue(News.objects.filter(pk=self.story.pk).exists())


@patch("news.feeds.requests.get")
class FeedTests(TestCase):
    rss = """<rss><channel>
        <item><title>Example</title><link>https://lenta.ru/news/one</link>
        <category>Спорт</category><description><![CDATA[<p>Текст</p>]]></description>
        <pubDate>Wed, 14 Oct 2026 12:00:00 +0300</pubDate>
        <enclosure url="https://images.example.org/one.jpg"/></item>
        <item><title>Invalid</title><link>https://example.org/</link></item>
        <item><title>Empty</title></item>
        </channel></rss>""".encode()

    def test_import_summary_and_skip_duplicates(self, get):
        get.return_value.__enter__.return_value.iter_content.return_value = [self.rss]
        self.assertEqual(import_source("lenta"), 1)
        self.assertEqual(import_source("lenta"), 0)
        item = News.objects.get()
        self.assertEqual(item.full_text, "Текст")
        self.assertEqual(item.topic, "sport")
        self.assertEqual(item.published_date.hour, 9)
        self.assertEqual(item.image_url, "https://images.example.org/one.jpg")
        self.assertIn("timeout", get.call_args.kwargs)

    def test_preexisting_url(self, get):
        News.objects.create(url="https://lenta.ru/news/one", title="Старая новость")
        get.return_value.__enter__.return_value.iter_content.return_value = [self.rss]
        self.assertEqual(import_source("lenta"), 0)

    def test_invalid_feed(self, get):
        for content in [b"<html/>", b"broken", b"x" * (4 * 1024 * 1024 + 1)]:
            get.return_value.__enter__.return_value.iter_content.return_value = [content]
            with self.assertRaises(FeedError):
                import_source("bbc")
        self.assertEqual(News.objects.count(), 0)
