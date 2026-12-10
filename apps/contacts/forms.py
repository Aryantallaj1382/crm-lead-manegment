
from django import forms

from .models import Contact


class ContactForm(forms.ModelForm):

    class Meta:
        model = Contact

        fields = [
            "first_name",
            "last_name",
            "phone",
            "email",
            "company_name",
            "job_title",
            "description",
        ]

        widgets = {
            "first_name": forms.TextInput(attrs={
                "class": "w-full rounded-xl border border-gray-300 px-4 py-3 focus:border-blue-500 focus:ring-2 focus:ring-blue-100",
                "placeholder": "نام",
            }),
            "last_name": forms.TextInput(attrs={
                "class": "w-full rounded-xl border border-gray-300 px-4 py-3 focus:border-blue-500 focus:ring-2 focus:ring-blue-100",
                "placeholder": "نام خانوادگی",
            }),
            "phone": forms.TextInput(attrs={
                "class": "w-full rounded-xl border border-gray-300 px-4 py-3 focus:border-blue-500 focus:ring-2 focus:ring-blue-100",
                "placeholder": "شماره موبایل",
                "dir": "ltr",
            }),
            "email": forms.EmailInput(attrs={
                "class": "w-full rounded-xl border border-gray-300 px-4 py-3 focus:border-blue-500 focus:ring-2 focus:ring-blue-100",
                "placeholder": "ایمیل",
                "dir": "ltr",
            }),
            "company_name": forms.TextInput(attrs={
                "class": "w-full rounded-xl border border-gray-300 px-4 py-3 focus:border-blue-500 focus:ring-2 focus:ring-blue-100",
                "placeholder": "نام شرکت",
            }),
            "job_title": forms.TextInput(attrs={
                "class": "w-full rounded-xl border border-gray-300 px-4 py-3 focus:border-blue-500 focus:ring-2 focus:ring-blue-100",
                "placeholder": "سمت شغلی",
            }),
            "description": forms.Textarea(attrs={
                "class": "w-full rounded-xl border border-gray-300 px-4 py-3 focus:border-blue-500 focus:ring-2 focus:ring-blue-100",
                "placeholder": "توضیحات تکمیلی درباره مخاطب",
                "rows": 4,
            }),
        }

        labels = {
            "first_name": "نام",
            "last_name": "نام خانوادگی",
            "phone": "شماره موبایل",
            "email": "ایمیل",
            "company_name": "نام شرکت",
            "job_title": "سمت شغلی",
            "description": "توضیحات",
        }

    def __init__(self, *args, organization=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.organization = organization

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()

        queryset = Contact.objects.filter(
            organization=self.organization,
            phone=phone,
        )

        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)

        if queryset.exists():
            raise forms.ValidationError(
                "این شماره موبایل قبلاً در مخاطبین این سازمان ثبت شده است."
            )

        return phone

    def save(self, commit=True):
        contact = super().save(commit=False)

        if self.organization:
            contact.organization = self.organization

        if commit:
            contact.full_clean()
            contact.save()

        return contact
