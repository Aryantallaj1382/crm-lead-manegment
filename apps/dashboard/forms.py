
from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError

User = get_user_model()


class SalesExpertCreateForm(forms.Form):
    first_name = forms.CharField(
        label="نام",
        max_length=150,
    )

    last_name = forms.CharField(
        label="نام خانوادگی",
        max_length=150,
    )

    username = forms.CharField(
        label="نام کاربری",
        max_length=150,
    )

    email = forms.EmailField(
        label="ایمیل",
        required=False,
    )

    phone = forms.CharField(
        label="شماره موبایل",
        max_length=20,
        required=False,
    )

    password1 = forms.CharField(
        label="رمز عبور",
        widget=forms.PasswordInput,
    )

    password2 = forms.CharField(
        label="تکرار رمز عبور",
        widget=forms.PasswordInput,
    )

    def clean_username(self):
        username = self.cleaned_data["username"].strip()

        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("این نام کاربری قبلاً ثبت شده است.")

        return username

    def clean_phone(self):
        phone = self.cleaned_data.get("phone", "").strip()

        if phone and User.objects.filter(phone=phone).exists():
            raise ValidationError("این شماره موبایل قبلاً ثبت شده است.")

        return phone

    def clean(self):
        cleaned_data = super().clean()

        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")

        if password1 and password2 and password1 != password2:
            self.add_error("password2", "تکرار رمز عبور مطابقت ندارد.")

        if password1:
            try:
                password_validation.validate_password(
                    password1,
                    User(username=cleaned_data.get("username", "")),
                )
            except ValidationError as error:
                self.add_error("password1", error)

        return cleaned_data











from django import forms

from apps.accounts.models import User


class SalesExpertUpdateForm(forms.ModelForm):

    password1 = forms.CharField(
        label="رمز عبور جدید",
        required=False,
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "autocomplete": "new-password",
            }
        ),
    )

    password2 = forms.CharField(
        label="تکرار رمز عبور جدید",
        required=False,
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-control",
                "autocomplete": "new-password",
            }
        ),
    )

    class Meta:
        model = User
        fields = [
            "username",
            "first_name",
            "last_name",
            "email",
            "phone",
        ]

        labels = {
            "username": "نام کاربری",
            "first_name": "نام",
            "last_name": "نام خانوادگی",
            "email": "ایمیل",
            "phone": "شماره تلفن",
        }

        widgets = {
            "username": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "dir": "ltr",
                }
            ),
            "first_name": forms.TextInput(
                attrs={"class": "form-control"}
            ),
            "last_name": forms.TextInput(
                attrs={"class": "form-control"}
            ),
            "email": forms.EmailInput(
                attrs={
                    "class": "form-control",
                    "dir": "ltr",
                }
            ),
            "phone": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "dir": "ltr",
                }
            ),
        }

    def clean_phone(self):
        return self.cleaned_data.get("phone") or None

    def clean(self):
        cleaned_data = super().clean()

        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")

        if password1 or password2:
            if password1 != password2:
                self.add_error(
                    "password2",
                    "رمزهای عبور یکسان نیستند.",
                )
            elif password1:
                from django.contrib.auth.password_validation import (
                    validate_password,
                )
                from django.core.exceptions import ValidationError

                for field_name in ("username", "first_name", "last_name", "email"):
                    setattr(
                        self.instance,
                        field_name,
                        cleaned_data.get(field_name, getattr(self.instance, field_name)),
                    )

                try:
                    validate_password(
                        password1,
                        user=self.instance,
                    )
                except ValidationError as error:
                    self.add_error("password1", error)

        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)

        password = self.cleaned_data.get("password1")

        if password:
            user.set_password(password)

        if commit:
            user.save()
            self.save_m2m()

        return user