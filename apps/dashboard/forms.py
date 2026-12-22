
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
