from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password

from .models import Interview

User = get_user_model()
CV_LIMIT = 3 * 1024 * 1024


class SignUpForm(forms.ModelForm):
    first_name = forms.CharField(label='First name', max_length=150)
    email = forms.EmailField(label='Email')
    password = forms.CharField(
        label='Password', help_text='At least 8 characters',
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )

    class Meta:
        model = User
        fields = ['first_name', 'email']

    def clean_email(self):
        email = self.cleaned_data['email'].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('There is already an account with this email. Sign in instead.')
        return email

    def _post_clean(self):
        super()._post_clean()
        password = self.cleaned_data.get('password')
        if password:
            try:
                validate_password(password, self.instance)
            except forms.ValidationError as error:
                self.add_error('password', error)

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = user.email
        user.set_password(self.cleaned_data['password'])
        if commit:
            user.save()
        return user


class SignInForm(AuthenticationForm):
    username = forms.EmailField(label='Email', widget=forms.EmailInput(attrs={'autocomplete': 'email', 'autofocus': True}))
    error_messages = {
        'invalid_login': 'That email and password don’t match an account.',
        'inactive': 'This account is turned off.',
    }

    def clean_username(self):
        account = User.objects.filter(email__iexact=self.cleaned_data['username']).first()
        return account.username if account else self.cleaned_data['username'].lower()


class InterviewForm(forms.ModelForm):
    cv = forms.FileField(
        label='Your CV', required=False, help_text='A PDF up to 3 MB. It’s read once and never saved.',
        widget=forms.ClearableFileInput(attrs={'accept': 'application/pdf'}),
    )

    class Meta:
        model = Interview
        fields = ['role', 'level', 'kind', 'length', 'company', 'focus']
        widgets = {
            'role': forms.TextInput(attrs={'placeholder': 'Backend developer intern', 'autofocus': True}),
            'focus': forms.TextInput(attrs={'placeholder': 'Django, SQL, working in a team'}),
        }

    def clean_cv(self):
        cv = self.cleaned_data.get('cv')
        if not cv:
            return None
        if cv.size > CV_LIMIT:
            raise forms.ValidationError('That file is over 3 MB. Save a smaller PDF and try again.')
        data = cv.read()
        if not data.startswith(b'%PDF'):
            raise forms.ValidationError('Choose a PDF file.')
        return data
