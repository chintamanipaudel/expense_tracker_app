from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from decimal import Decimal

class Category(models.Model):
    name = models.CharField(max_length=100)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    budget = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = "Categories"
        indexes = [
            models.Index(fields=['user']),
            models.Index(fields=['user', 'name']),
        ]

class Transaction(models.Model):
    TRANSACTION_TYPES = [
        ('expense', 'Expense'),
        ('income', 'Income'),
    ]

    @classmethod
    def get_currency_choices(cls):
        from .utils import get_supported_currencies
        return get_supported_currencies()
    
    @staticmethod
    def get_monthly_spending(user):
        from django.db.models import Sum
        from django.utils import timezone
        from datetime import datetime
        
        # Get current month's start and end dates
        today = timezone.now()
        month_start = today.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        
        # Get all expenses for the current month
        monthly_expenses = Transaction.objects.filter(
            user=user,
            date__gte=month_start,
            date__lte=today,
            transaction_type='expense'
        ).aggregate(
            total=Sum('converted_amount')
        )['total'] or 0
        
        return monthly_expenses

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    amount = models.DecimalField(
        max_digits=10, 
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))]
    )
    original_currency = models.CharField(
        max_length=3,
        default='USD'
    )
    converted_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True
    )
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True)
    date = models.DateField()
    description = models.TextField(blank=True)
    transaction_type = models.CharField(
        max_length=7,
        choices=TRANSACTION_TYPES,
        default='expense'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def convert_amount(self):
        """Convert the amount to user's preferred currency"""
        try:
            # Make sure user preferences exist
            if not hasattr(self, 'user') or not hasattr(self.user, 'userpreference'):
                print("Cannot convert: user or preferences not available")
                return
            
            target_currency = self.user.userpreference.default_currency
            
            # If currencies are the same, no conversion needed
            if self.original_currency == target_currency:
                self.converted_amount = self.amount
                print(f"No conversion needed: {self.amount} {self.original_currency}")
                return

            # Import here to avoid circular imports
            from .utils import get_exchange_rate
            
            print(f"Converting {self.amount} {self.original_currency} to {target_currency}")
            
            # Get conversion with amount included to get the exact converted value
            conversion = get_exchange_rate(
                base_currency=self.original_currency,
                target_currency=target_currency,
                amount=float(self.amount)
            )
            
            if conversion and 'conversion_result' in conversion:
                # Ensure we're getting the right currencies in the conversion
                if (conversion['base_code'] == self.original_currency and 
                    conversion['target_code'] == target_currency):
                    
                    self.converted_amount = Decimal(str(conversion['conversion_result'])).quantize(Decimal('0.01'))
                    print(f"Conversion result: {self.amount} {self.original_currency} = {self.converted_amount} {target_currency}")
                    
                    # Store the conversion rate for reference
                    self._conversion_info = {
                        'rate': conversion['conversion_rate'],
                        'last_update': conversion.get('time_last_update_utc', 'N/A'),
                        'next_update': conversion.get('time_next_update_utc', 'N/A')
                    }
                else:
                    # Wrong currencies returned
                    print(f"API returned wrong currencies: expected {self.original_currency}->{target_currency}, got {conversion['base_code']}->{conversion['target_code']}")
                    self.converted_amount = None
            else:
                print(f"Conversion failed for {self.amount} {self.original_currency} to {target_currency}")
                self.converted_amount = None
        except Exception as e:
            print(f"Error during amount conversion: {str(e)}")
            self.converted_amount = None

    def save(self, *args, **kwargs):
        # Ensure we have a user and currency before conversion
        if hasattr(self, 'user') and self.user and hasattr(self.user, 'userpreference'):
            # Only convert if we don't already have a converted amount or if currencies don't match
            if (self.converted_amount is None or 
                self.original_currency != self.user.userpreference.default_currency):
                self.convert_amount()
        else:
            print("Cannot convert amount: missing user or user preferences")
            
        super().save(*args, **kwargs)

    def __str__(self):
        if self.converted_amount and self.original_currency != self.user.userpreference.default_currency:
            return f"{self.transaction_type} - {self.amount} {self.original_currency} ({self.converted_amount} {self.user.userpreference.default_currency}) - {self.date}"
        return f"{self.transaction_type} - {self.amount} {self.original_currency} - {self.date}"

    class Meta:
        indexes = [
            models.Index(fields=['user']),
            models.Index(fields=['user', 'date']),
            models.Index(fields=['user', 'transaction_type']),
            models.Index(fields=['user', 'date', 'transaction_type']),
            models.Index(fields=['user', 'category']),
            models.Index(fields=['date']),
        ]

class UserPreference(models.Model):
    # Common currency symbols (expand this list as needed)
    CURRENCY_SYMBOLS = {
        'USD': '$',       # US Dollar
        'EUR': '€',       # Euro
        'GBP': '£',       # British Pound
        'JPY': '¥',       # Japanese Yen
        'CNY': '¥',       # Chinese Yuan
        'INR': '₹',       # Indian Rupee
        'AUD': 'A$',      # Australian Dollar
        'CAD': 'C$',      # Canadian Dollar
        'CHF': 'Fr',      # Swiss Franc
        'HKD': 'HK$',     # Hong Kong Dollar
        'NZD': 'NZ$',     # New Zealand Dollar
        'SEK': 'kr',      # Swedish Krona
        'KRW': '₩',       # South Korean Won
        'SGD': 'S$',      # Singapore Dollar
        'NOK': 'kr',      # Norwegian Krone
        'MXN': '$',       # Mexican Peso
        'BRL': 'R$',      # Brazilian Real
        'RUB': '₽',       # Russian Ruble
        'ZAR': 'R',       # South African Rand
        'TRY': '₺',       # Turkish Lira
        'PLN': 'zł',      # Polish Złoty
        'THB': '฿',       # Thai Baht
        'IDR': 'Rp',      # Indonesian Rupiah
        'AED': 'د.إ',     # UAE Dirham
        'NPR': 'Rs.'      # Nepalese Rupee (using Latin script for better compatibility)
    }

    user = models.OneToOneField(User, on_delete=models.CASCADE)
    default_currency = models.CharField(
        max_length=3,
        default='USD'
    )

    def get_currency_symbol(self):
        """
        Return the currency symbol for the user's default currency
        Falls back to the currency code if no symbol is defined
        """
        symbol = self.CURRENCY_SYMBOLS.get(self.default_currency)
        if symbol:
            return symbol
            
        # If we don't have a symbol, return the currency code itself
        print(f"No symbol found for {self.default_currency}, using code as symbol")
        return self.default_currency
    monthly_budget = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0.00,
        validators=[MinValueValidator(Decimal('0.00'))]
    )
    email_notifications = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.username}'s preferences"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Update converted amounts for all user's transactions if currency changed
        if 'update_fields' not in kwargs or 'default_currency' in kwargs['update_fields']:
            Transaction.objects.filter(user=self.user).exclude(
                original_currency=self.default_currency
            ).update(converted_amount=None)

    def get_currency_choices(self):
        from .utils import get_supported_currencies
        return get_supported_currencies()

    def __str__(self):
        return f"Preferences for {self.user.username}"
