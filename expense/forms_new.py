from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Transaction, Category, UserPreference
from datetime import date

class UserRegistrationForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control'})
    )
    username = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    password1 = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )
    password2 = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )

    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2')

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError('This email is already registered.')
        return email

class UserLoginForm(forms.Form):
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )

class UserPreferenceForm(forms.ModelForm):
    class Meta:
        model = UserPreference
        fields = ['default_currency', 'monthly_budget', 'email_notifications']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Import here to avoid circular import
        from .utils import get_supported_currencies
        
        try:
            # Get currency choices
            currencies = get_supported_currencies()
            if currencies:
                print(f"Setting {len(currencies)} currencies in form")
                self.fields['default_currency'].choices = currencies
            else:
                print("No currencies returned from API")
                self.fields['default_currency'].choices = [
                    ('USD', 'USD - US Dollar'),
                    ('EUR', 'EUR - Euro'),
                    ('GBP', 'GBP - British Pound'),
                    ('JPY', 'JPY - Japanese Yen'),
                    ('CNY', 'CNY - Chinese Yuan'),
                    ('INR', 'INR - Indian Rupee')
                ]
        except Exception as e:
            print(f"Error in UserPreferenceForm: {str(e)}")
            self.fields['default_currency'].choices = [
                ('USD', 'USD - US Dollar'),
                ('EUR', 'EUR - Euro'),
                ('GBP', 'GBP - British Pound'),
                ('JPY', 'JPY - Japanese Yen'),
                ('CNY', 'CNY - Chinese Yuan'),
                ('INR', 'INR - Indian Rupee')
            ]
        
        # Add Bootstrap classes
        self.fields['default_currency'].widget.attrs.update({
            'class': 'form-select',
            'aria-label': 'Select your preferred currency'
        })
        self.fields['monthly_budget'].widget.attrs.update({
            'class': 'form-control',
            'min': '0',
            'step': '0.01',
            'placeholder': 'Enter your monthly budget'
        })
        self.fields['email_notifications'].widget.attrs.update({
            'class': 'form-check-input',
            'role': 'switch'
        })
