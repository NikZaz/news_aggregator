from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password

from .models import Topic, UserNews


class RegistrationForm(forms.ModelForm):
    email = forms.EmailField(label="Почта", max_length=254)
    password = forms.CharField(
        label="Пароль",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="Минимум 8 символов. Избегайте простых сочетаний и своего логина.",
    )

    class Meta:
        model = User
        fields = ("username", "email")
        labels = {"username": "Имя пользователя"}
        help_texts = {"username": ""}

    def clean_username(self):
        username = self.cleaned_data["username"].lower()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Это имя уже занято.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Эта почта уже зарегистрирована.")
        return email

    def clean_password(self):
        password = self.cleaned_data["password"]
        validate_password(
            password,
            user=User(
                username=self.cleaned_data.get("username", ""),
                email=self.cleaned_data.get("email", ""),
            ),
        )
        return password


class LoginForm(AuthenticationForm):
    def clean_username(self):
        name = self.cleaned_data["username"]
        return name if User.objects.filter(username=name).exists() else name.lower()


class CreatePostForm(forms.ModelForm):
    image_url = forms.URLField(
        label="Ссылка на обложку",
        max_length=1024,
        assume_scheme="https",
        required=False,
        widget=forms.URLInput(attrs={"placeholder": "https://…"}),
    )
    full_text = forms.CharField(
        label="Текст новости", max_length=30000, widget=forms.Textarea(attrs={"rows": 9})
    )
    topic = forms.ChoiceField(
        choices=Topic.choices, label="Рубрика", required=False, initial=Topic.SOCIETY
    )

    class Meta:
        model = UserNews
        fields = ("title", "topic", "image_url", "full_text")
        labels = {"title": "Заголовок"}

    def clean_topic(self):
        return self.cleaned_data["topic"] or Topic.SOCIETY

    def clean_image_url(self):
        url = self.cleaned_data["image_url"]
        if url and not url.startswith("https://"):
            raise forms.ValidationError("Укажите HTTPS-ссылку на изображение.")
        return url


class ModerationForm(forms.Form):
    user_news_id = forms.IntegerField(min_value=1, max_value=2**63 - 1)
    moderation_decision = forms.ChoiceField(
        choices=[("approve", "Принять"), ("reject", "Отклонить")]
    )
    comment = forms.CharField(required=False, max_length=2000)

    def clean(self):
        data = super().clean()
        if data.get("moderation_decision") == "reject" and not data.get("comment"):
            raise forms.ValidationError("Укажите причину отказа для автора.")
        return data
