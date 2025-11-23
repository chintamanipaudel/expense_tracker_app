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
    # Explicitly define default_currency as a ChoiceField
    default_currency = forms.ChoiceField(
        choices=[],  # Will be populated in __init__
        widget=forms.Select(attrs={
            'class': 'form-select form-select-lg',
            'data-live-search': 'true',  # Enable search functionality in select
            'data-style': 'btn-outline-primary',
        })
    )
    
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

class TransactionForm(forms.ModelForm):
    category = forms.ModelChoiceField(
        queryset=Category.objects.none(),  # Will be set in __init__
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    
    # Explicitly define original_currency as a ChoiceField
    original_currency = forms.ChoiceField(
        choices=[],  # Will be populated in __init__
        widget=forms.Select(attrs={
            'class': 'form-select',
            'data-live-search': 'true',  # Enable search functionality in select
        })
    )
    
    def __init__(self, user=None, *args, **kwargs):
        # Extract data if provided separately
        data = kwargs.pop('data', None)
        
        # Initialize form with or without data
        if data:
            super().__init__(data=data, *args, **kwargs)
        else:
            super().__init__(*args, **kwargs)
        
        # Set up currency choices using API currencies
        from .utils import get_supported_currencies
        try:
            currencies = get_supported_currencies()
            if currencies:
                self.fields['original_currency'].choices = currencies
                print(f"Loaded {len(currencies)} currencies for transaction form")
            else:
                # Fallback currencies
                self.fields['original_currency'].choices = [
                    ('USD', 'USD - US Dollar'),
                    ('EUR', 'EUR - Euro'),
                    ('GBP', 'GBP - British Pound'),
                    ('JPY', 'JPY - Japanese Yen'),
                    ('CNY', 'CNY - Chinese Yuan'),
                    ('INR', 'INR - Indian Rupee')
                ]
                print("Using fallback currency list")
        except Exception as e:
            print(f"Error loading currencies in TransactionForm: {str(e)}")
            # Set fallback currencies
            self.fields['original_currency'].choices = [
                ('USD', 'USD - US Dollar'),
                ('EUR', 'EUR - Euro'),
                ('GBP', 'GBP - British Pound'),
                ('JPY', 'JPY - Japanese Yen'),
                ('CNY', 'CNY - Chinese Yuan'),
                ('INR', 'INR - Indian Rupee')
            ]
        
        # Set up field attributes
        field_classes = {
            'amount': {'class': 'form-control'},
            'date': {'class': 'form-control', 'type': 'date'},
            'description': {'class': 'form-control'},
            'transaction_type': {'class': 'form-select'},
        }
        
        for field_name, attrs in field_classes.items():
            if field_name in self.fields:
                self.fields[field_name].widget.attrs.update(attrs)
        
        # Filter categories by user if user is provided
        if user:
            print(f"Setting categories for user: {user.username}")
            self.fields['category'].queryset = Category.objects.filter(user=user)
            self.fields['category'].widget.attrs.update({'class': 'form-select'})
        else:
            print("No user provided for TransactionForm")
            # Set an empty queryset if no user is provided
            self.fields['category'].queryset = Category.objects.none()

    class Meta:
        model = Transaction
        fields = ['description', 'amount', 'original_currency', 'category', 'date', 
                 'transaction_type']
        widgets = {
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Enter transaction description'
            }),
            'amount': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0.01',
                'data-bs-toggle': 'tooltip',
                'title': 'Enter the transaction amount'
            }),
            'original_currency': forms.Select(attrs={
                'class': 'form-select',
                'data-bs-toggle': 'tooltip',
                'title': 'Select the currency for this transaction'
            }),
            'category': forms.Select(attrs={
                'class': 'form-control',
                'data-bs-toggle': 'tooltip',
                'title': 'Choose a category for the transaction'
            }),
            'date': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
                'data-bs-toggle': 'tooltip',
                'title': 'Select the transaction date'
            }),
            'transaction_type': forms.Select(attrs={
                'class': 'form-control',
                'data-bs-toggle': 'tooltip',
                'title': 'Select whether this is an expense or income'
            })
        }

class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ['name']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter category name'
            })
        }

class UserProfileForm(forms.ModelForm):
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control'})
    )
    first_name = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    last_name = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']
        
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['first_name'].widget.attrs.update({
            'placeholder': 'Enter your first name'
        })
        self.fields['last_name'].widget.attrs.update({
            'placeholder': 'Enter your last name'
        })
        self.fields['email'].widget.attrs.update({
            'placeholder': 'Enter your email'
        })
        
    def clean_email(self):
        email = self.cleaned_data.get('email')
        user_id = self.instance.id if self.instance else None
        
        # Check if this email is already in use by another user
        if User.objects.filter(email=email).exclude(id=user_id).exists():
            raise forms.ValidationError('This email is already registered to another account.')
        
        return email


class TransactionFilterForm(forms.Form):
    SORT_CHOICES = [
        ('', 'Sort by'),
        ('-date', 'Date (Newest First)'),
        ('date', 'Date (Oldest First)'),
        ('-amount', 'Amount (Highest First)'),
        ('amount', 'Amount (Lowest First)'),
    ]
    
    sort_by = forms.ChoiceField(
        choices=SORT_CHOICES,
        required=False,
        widget=forms.Select(attrs={
            'class': 'form-select'
        })
    )
    
    start_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date',
        })
    )
    end_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date',
        })
    )
    category = forms.ModelChoiceField(
        queryset=Category.objects.none(),
        required=False,
        widget=forms.Select(attrs={
            'class': 'form-select'
        })
    )
    transaction_type = forms.ChoiceField(
        choices=[('', 'All')] + Transaction.TRANSACTION_TYPES,
        required=False,
        widget=forms.Select(attrs={
            'class': 'form-select'
        })
    )
    min_amount = forms.DecimalField(
        required=False,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'step': '0.01',
            'min': '0',
            'placeholder': 'Min Amount'
        })
    )
    max_amount = forms.DecimalField(
        required=False,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'step': '0.01',
            'min': '0',
            'placeholder': 'Max Amount'
        })
    )

    def __init__(self, user=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if user:
            self.fields['category'].queryset = Category.objects.filter(user=user)
