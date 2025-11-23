from django.shortcuts import render, redirect, get_object_or_404
from django.core.cache import cache
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from decimal import Decimal
import csv
from datetime import datetime
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.urls import reverse
from .decorators import login_required_message
from .forms import UserPreferenceForm, UserRegistrationForm, UserLoginForm, TransactionForm, TransactionFilterForm, CategoryForm, UserProfileForm

from .models import Category, Transaction, UserPreference
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from .serializers import (
    UserSerializer, CategorySerializer,
    TransactionSerializer, UserPreferenceSerializer
)

# Authentication Views
def register_user(request):
    if request.user.is_authenticated:
        messages.info(request, 'You are already logged in.')
        return redirect('dashboard')
        
    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            # Create default preferences
            UserPreference.objects.create(
                user=user,
                default_currency='USD',
                monthly_budget=0,
                email_notifications=False
            )
            # Create default categories
            default_categories = [
                ('Food', 500),
                ('Transportation', 300),
                ('Housing', 1000),
                ('Utilities', 200),
                ('Entertainment', 200),
                ('Shopping', 300),
                ('Healthcare', 200),
                ('Others', 300)
            ]
            for category_name, default_budget in default_categories:
                Category.objects.create(
                    name=category_name,
                    user=user,
                    budget=default_budget
                )
            login(request, user)
            messages.success(request, 'Registration successful! We\'ve set up some default categories to get you started.')
            return redirect('preferences')
    else:
        form = UserRegistrationForm()
    return render(request, 'expense/register.html', {'form': form})

def login_user(request):
    if request.user.is_authenticated:
        messages.info(request, 'You are already logged in.')
        return redirect('dashboard')
        
    if request.method == 'POST':
        form = UserLoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            user = authenticate(username=username, password=password)
            if user:
                login(request, user)
                messages.success(request, f'Welcome back, {user.username}!')
                next_url = request.GET.get('next')
                return redirect(next_url if next_url else 'dashboard')
            else:
                messages.error(request, 'Invalid username or password.')
    else:
        form = UserLoginForm()
    return render(request, 'expense/login.html', {'form': form})

@login_required
def logout_user(request):
    username = request.user.username
    logout(request)
    messages.success(request, f'Goodbye, {username}! You have been logged out.')
    return redirect('login')

# API Views
class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Category.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

class TransactionViewSet(viewsets.ModelViewSet):
    serializer_class = TransactionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Transaction.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

class UserPreferenceViewSet(viewsets.ModelViewSet):
    serializer_class = UserPreferenceSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return UserPreference.objects.filter(user=self.request.user)

# User Preferences Views
@login_required_message
def refresh_currencies(request):
    """Force refresh the currency list from the API"""
    try:
        # Clear the currency cache
        cache.delete('supported_currencies')
        # Import here to avoid circular import
        from .utils import get_supported_currencies
        # Force fetch new currencies
        currencies = get_supported_currencies()
        if currencies:
            messages.success(request, f'Successfully refreshed currency list. {len(currencies)} currencies available.')
        else:
            messages.error(request, 'Failed to fetch currencies from API. Using fallback list.')
    except Exception as e:
        messages.error(request, f'Error refreshing currencies: {str(e)}')
    
    return redirect('preferences')

@login_required_message
def user_preferences(request):
    try:
        user_pref = UserPreference.objects.get(user=request.user)
    except UserPreference.DoesNotExist:
        # Create default preferences
        user_pref = UserPreference.objects.create(
            user=request.user,
            default_currency='USD',
            monthly_budget=0,
            email_notifications=False
        )
        messages.info(request, 'Default preferences have been set up for you.')
    
    if request.method == 'POST':
        old_currency = user_pref.default_currency
        form = UserPreferenceForm(request.POST, instance=user_pref)
        if form.is_valid():
            new_pref = form.save(commit=False)
            
            # If currency has changed, convert all amounts
            if new_pref.default_currency != old_currency:
                print(f"Currency changed from {old_currency} to {new_pref.default_currency}")
                from .utils import get_exchange_rate
                
                # Convert monthly budget
                if new_pref.monthly_budget > 0:
                    try:
                        print(f"Converting monthly budget: {new_pref.monthly_budget} {old_currency}")
                        conversion = get_exchange_rate(
                            old_currency,
                            new_pref.default_currency,
                            float(new_pref.monthly_budget)
                        )
                        if conversion and 'conversion_result' in conversion:
                            old_budget = new_pref.monthly_budget
                            new_pref.monthly_budget = Decimal(str(conversion['conversion_result'])).quantize(Decimal('0.01'))
                            
                            print(f"Budget converted: {old_budget} {old_currency} -> {new_pref.monthly_budget} {new_pref.default_currency}")
                            
                            messages.info(
                                request,
                                f'Monthly budget converted: {old_budget} {old_currency} → {new_pref.monthly_budget} {new_pref.default_currency} '
                                f'(Rate: {conversion["conversion_rate"]:.4f})'
                            )
                    except Exception as e:
                        print(f"Budget conversion error: {str(e)}")
                        messages.warning(request, f'Could not convert monthly budget: {str(e)}')
                
                # Convert all transactions
                transactions = Transaction.objects.filter(user=request.user)
                converted_count = 0
                failed_count = 0
                
                for transaction in transactions:
                    try:
                        # Handle transactions that were in the old default currency
                        if transaction.original_currency == old_currency:
                            print(f"Transaction #{transaction.id}: Updating from old default currency to new default")
                            
                            if new_pref.default_currency == transaction.original_currency:
                                # If new currency matches original, no conversion needed
                                transaction.converted_amount = transaction.amount
                            else:
                                # Convert from original currency to new default
                                conversion = get_exchange_rate(
                                    transaction.original_currency,
                                    new_pref.default_currency,
                                    float(transaction.amount)
                                )
                                if conversion and 'conversion_result' in conversion:
                                    transaction.converted_amount = Decimal(str(conversion['conversion_result']))
                        
                        # Save the transaction to update the converted_amount
                        transaction.save()
                        converted_count += 1
                    except Exception as e:
                        failed_count += 1
                        print(f"Failed to convert transaction {transaction.id}: {str(e)}")
                        messages.warning(request, f'Failed to convert transaction {transaction.id}: {str(e)}')
                
                if converted_count > 0:
                    messages.success(
                        request, 
                        f'Successfully converted {converted_count} transactions to {new_pref.default_currency}'
                    )
                if failed_count > 0:
                    messages.warning(
                        request,
                        f'Failed to convert {failed_count} transactions. They will keep their original currency.'
                    )
            
            # Save the preference changes
            new_pref.save()
            messages.success(request, 'Your preferences have been updated successfully!')
            return redirect('dashboard')
    else:
        form = UserPreferenceForm(instance=user_pref)
    
    context = {
        'form': form,
        'currency_symbol': user_pref.get_currency_symbol(),
        'preferences': user_pref,
        'monthly_spending': Transaction.get_monthly_spending(request.user),
    }
    return render(request, 'expense/user_preferences.html', context)

@login_required_message
def edit_preferences(request):
    try:
        user_pref = UserPreference.objects.get(user=request.user)
    except UserPreference.DoesNotExist:
        user_pref = UserPreference.objects.create(
            user=request.user,
            default_currency='USD',
            monthly_budget=0,
            email_notifications=False
        )
        messages.info(request, 'Default preferences have been set up.')

    if request.method == 'POST':
        form = UserPreferenceForm(request.POST, instance=user_pref)
        if form.is_valid():
            old_currency = user_pref.default_currency
            user_pref = form.save()
            
            # If currency changed, update all transactions
            if 'default_currency' in form.changed_data and old_currency != user_pref.default_currency:
                try:
                    transactions = Transaction.objects.filter(user=request.user)
                    updated_count = 0
                    conversion_errors = 0
                    
                    new_currency = user_pref.default_currency
                    print(f"Converting {transactions.count()} transactions to new default currency: {new_currency}")
                    
                    for transaction in transactions:
                        try:
                            # For transactions in the old default currency, update their original_currency
                            # to maintain the correct base value
                            if transaction.original_currency == old_currency:
                                print(f"Transaction #{transaction.id}: Original currency was the old default currency, updating to new default")
                                # If the original currency matches the old default, we need to preserve its value
                                # and set the new default currency
                                if new_currency == transaction.original_currency:
                                    # If new currency matches original, no conversion needed
                                    transaction.converted_amount = transaction.amount
                                    transaction.save()
                                else:
                                    # Convert from original currency to new default
                                    from .utils import get_exchange_rate
                                    conversion = get_exchange_rate(
                                        transaction.original_currency,
                                        new_currency,
                                        float(transaction.amount)
                                    )
                                    if conversion and 'conversion_result' in conversion:
                                        transaction.converted_amount = Decimal(str(conversion['conversion_result']))
                                        transaction.save()
                            else:
                                # Otherwise just trigger the normal conversion
                                transaction.save()
                                
                            updated_count += 1
                        except Exception as e:
                            print(f"Error converting transaction {transaction.id}: {str(e)}")
                            conversion_errors += 1
                    
                    if updated_count > 0:
                        message = f'Updated {updated_count} transactions from {old_currency} to {new_currency}'
                        if conversion_errors > 0:
                            message += f' ({conversion_errors} transactions could not be converted)'
                        messages.info(request, message)
                except Exception as e:
                    print(f"Error during bulk transaction update: {str(e)}")
                    messages.error(request, f"There was an issue updating your transactions: {str(e)}")
            
            messages.success(request, 'Your preferences have been updated successfully.')
            return redirect('preferences')
    else:
        form = UserPreferenceForm(instance=user_pref)

    context = {
        'form': form,
        'preferences': user_pref,
        'monthly_spending': Transaction.get_monthly_spending(request.user),
        'currency_symbol': user_pref.get_currency_symbol(),
    }
    return render(request, 'expense/user_preferences.html', context)

@login_required
def add_transaction(request):
    if request.method == 'POST':
        form = TransactionForm(user=request.user, data=request.POST)
        if form.is_valid():
            transaction = form.save(commit=False)
            transaction.user = request.user
            transaction.save()
            messages.success(request, 'Transaction added successfully!')
            return redirect('transaction_list')
    else:
        form = TransactionForm(user=request.user)
    
    # Get the user's currency preferences for the template
    try:
        user_preference = UserPreference.objects.get(user=request.user)
    except UserPreference.DoesNotExist:
        user_preference = UserPreference.objects.create(
            user=request.user,
            default_currency='USD',
            monthly_budget=0
        )
    
    return render(request, 'expense/add_transaction.html', {
        'form': form,
        'user_preference': user_preference,
        'currency_symbol': user_preference.get_currency_symbol()
    })

@login_required
def transaction_list(request):
    transactions = Transaction.objects.filter(user=request.user).order_by('-date')
    filter_form = TransactionFilterForm(request.GET)
    
    if filter_form.is_valid():
        category = filter_form.cleaned_data.get('category')
        start_date = filter_form.cleaned_data.get('start_date')
        end_date = filter_form.cleaned_data.get('end_date')
        
        if category:
            transactions = transactions.filter(category=category)
        if start_date:
            transactions = transactions.filter(date__gte=start_date)
        if end_date:
            transactions = transactions.filter(date__lte=end_date)
    
    # Get user preference for currency display
    try:
        user_preference = UserPreference.objects.get(user=request.user)
    except UserPreference.DoesNotExist:
        user_preference = UserPreference.objects.create(
            user=request.user,
            default_currency='USD',
            monthly_budget=0
        )
    
    return render(request, 'expense/transaction_list.html', {
        'transactions': transactions,
        'filter_form': filter_form,
        'user_preference': user_preference,
        'currency_symbol': user_preference.get_currency_symbol()
    })

@login_required
def category_list(request):
    categories = Category.objects.filter(user=request.user)
    if request.method == 'POST':
        form = CategoryForm(request.POST)
        if form.is_valid():
            category = form.save(commit=False)
            category.user = request.user
            category.save()
            messages.success(request, 'Category added successfully!')
            return redirect('categories')
    else:
        form = CategoryForm()
    
    return render(request, 'expense/category_list.html', {
        'categories': categories,
        'form': form
    })

@login_required
def dashboard(request):
    from .utils import get_supported_currencies
    from django.db.models import Sum
    from django.utils import timezone
    import calendar
    
    # Create user preferences if not exists
    user_preferences = UserPreference.objects.get_or_create(user=request.user)[0]
    categories = Category.objects.filter(user=request.user)
    
    # Get recent transactions with related category data
    recent_transactions = Transaction.objects.filter(
        user=request.user
    ).select_related('category').order_by('-date')[:5]
    
    # Get monthly totals
    today = timezone.now()
    month_start = today.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    month_end = today.replace(
        day=calendar.monthrange(today.year, today.month)[1],
        hour=23, minute=59, second=59, microsecond=999999
    )
    
    # Get monthly expenses using database aggregation for better performance
    from django.db.models import Case, When, Sum, F
    from django.db.models.functions import Coalesce
    
    monthly_spending = Transaction.objects.filter(
        user=request.user,
        transaction_type='expense',
        date__range=(month_start, month_end)
    ).aggregate(
        total=Sum(Coalesce('converted_amount', 'amount'))
    )['total'] or 0
    
    # Get monthly income using database aggregation for better performance
    monthly_income = Transaction.objects.filter(
        user=request.user,
        transaction_type='income',
        date__range=(month_start, month_end)
    ).aggregate(
        total=Sum(Coalesce('converted_amount', 'amount'))
    )['total'] or 0
    
    # Calculate budget metrics
    monthly_budget = user_preferences.monthly_budget
    budget_remaining = monthly_budget - monthly_spending if monthly_budget else 0
    
    # Get currency symbol once for all monetary values
    currency_symbol = user_preferences.get_currency_symbol()
    
    # Get total transaction count
    transaction_count = Transaction.objects.filter(user=request.user).count()
    
    context = {
        'user_preferences': user_preferences,
        'categories': categories,
        'recent_transactions': recent_transactions,
        'monthly_spending': monthly_spending,
        'monthly_income': monthly_income,
        'monthly_budget': monthly_budget,
        'budget_remaining': budget_remaining,
        'category_count': categories.count(),
        'transaction_count': transaction_count,
        'currency_symbol': currency_symbol
    }
    return render(request, 'expense/dashboard.html', context)

# Transaction Views
@login_required
def transaction_list(request):
    transactions = Transaction.objects.filter(user=request.user).select_related('category')
    filter_form = TransactionFilterForm(user=request.user, data=request.GET or None)
    
    if filter_form.is_valid():
        if filter_form.cleaned_data.get('start_date'):
            transactions = transactions.filter(date__gte=filter_form.cleaned_data['start_date'])
        if filter_form.cleaned_data.get('end_date'):
            transactions = transactions.filter(date__lte=filter_form.cleaned_data['end_date'])
        if filter_form.cleaned_data.get('category'):
            transactions = transactions.filter(category=filter_form.cleaned_data['category'])
        if filter_form.cleaned_data.get('transaction_type'):
            transactions = transactions.filter(transaction_type=filter_form.cleaned_data['transaction_type'])
        sort_by = filter_form.cleaned_data.get('sort_by')
        if sort_by:
            transactions = transactions.order_by(sort_by)
        else:
            transactions = transactions.order_by('-date')

    context = {
        'transactions': transactions,
        'filter_form': filter_form,
        'user_preference': request.user.userpreference
    }
    return render(request, 'expense/transaction_list.html', context)

@login_required
@login_required
def transaction_create(request):
    if request.method == 'POST':
        form = TransactionForm(user=request.user, data=request.POST)
        if form.is_valid():
            transaction = form.save(commit=False)
            transaction.user = request.user
            # Convert amount if needed
            if transaction.original_currency != request.user.userpreference.default_currency:
                from .utils import get_exchange_rate
                from decimal import Decimal
                
                print(f"Converting transaction amount: {transaction.amount} {transaction.original_currency} to {request.user.userpreference.default_currency}")
                converted = get_exchange_rate(
                    transaction.original_currency,
                    request.user.userpreference.default_currency,
                    float(transaction.amount)
                )
                if converted and 'conversion_result' in converted:
                    transaction.converted_amount = Decimal(str(converted['conversion_result'])).quantize(Decimal('0.01'))
                    print(f"Conversion successful: {transaction.amount} {transaction.original_currency} = {transaction.converted_amount} {request.user.userpreference.default_currency}")
                else:
                    print(f"Conversion failed, using original amount")
                    transaction.converted_amount = transaction.amount
            else:
                # Same currency, no need to convert
                transaction.converted_amount = transaction.amount
                print(f"No conversion needed: {transaction.amount} {transaction.original_currency}")
            transaction.save()
            messages.success(request, 'Transaction added successfully!')
            return redirect('dashboard')
    else:
        form = TransactionForm(user=request.user)
    
    # Get the user's currency preferences for the template
    try:
        user_preference = UserPreference.objects.get(user=request.user)
    except UserPreference.DoesNotExist:
        user_preference = UserPreference.objects.create(
            user=request.user,
            default_currency='USD',
            monthly_budget=0
        )
    
    return render(request, 'expense/transaction_form.html', {
        'form': form, 
        'title': 'Add Transaction',
        'user_preference': user_preference,
        'currency_symbol': user_preference.get_currency_symbol()
    })

@login_required
def transaction_edit(request, pk):
    transaction = get_object_or_404(Transaction, pk=pk, user=request.user)
    
    if request.method == 'POST':
        form = TransactionForm(request.user, request.POST, instance=transaction)
        if form.is_valid():
            form.save()
            messages.success(request, 'Transaction updated successfully!')
            return redirect('transaction_list')
    else:
        form = TransactionForm(request.user, instance=transaction)
    
    return render(request, 'expense/transaction_form.html', 
                 {'form': form, 'title': 'Edit Transaction'})

@login_required
def transaction_delete(request, pk):
    transaction = get_object_or_404(Transaction, pk=pk, user=request.user)
    
    if request.method == 'POST':
        transaction.delete()
        messages.success(request, 'Transaction deleted successfully!')
        return redirect('transaction_list')
    
    return render(request, 'expense/transaction_confirm_delete.html', 
                 {'transaction': transaction})
                 
@login_required
def delete_all_transactions(request):
    if request.method == 'POST':
        # Get the count before deleting
        count = Transaction.objects.filter(user=request.user).count()
        
        # Delete all transactions for this user
        Transaction.objects.filter(user=request.user).delete()
        
        messages.success(request, f'Successfully deleted all {count} transactions!')
        return redirect('transaction_list')
    
    # GET request shows confirmation page
    return render(request, 'expense/delete_all_transactions_confirm.html')

# User Profile Views
@login_required
def user_profile(request):
    if request.method == 'POST':
        form = UserProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your profile has been updated successfully!')
            return redirect('user_profile')
    else:
        form = UserProfileForm(instance=request.user)
    
    # Get user preference for currency display
    try:
        user_preference = UserPreference.objects.get(user=request.user)
    except UserPreference.DoesNotExist:
        user_preference = UserPreference.objects.create(
            user=request.user,
            default_currency='USD',
            monthly_budget=0
        )
    
    # Get statistics
    transaction_count = Transaction.objects.filter(user=request.user).count()
    category_count = Category.objects.filter(user=request.user).count()
    
    return render(request, 'expense/user_profile.html', {
        'form': form,
        'user_preference': user_preference,
        'transaction_count': transaction_count,
        'category_count': category_count,
    })

# Category Views
@login_required
def category_list(request):
    categories = Category.objects.filter(user=request.user)
    return render(request, 'expense/category_list.html', {'categories': categories})

@login_required
def category_create(request):
    if request.method == 'POST':
        form = CategoryForm(request.POST)
        if form.is_valid():
            category = form.save(commit=False)
            category.user = request.user
            category.save()
            messages.success(request, 'Category created successfully!')
            return redirect('category_list')
    else:
        form = CategoryForm()
    return render(request, 'expense/category_form.html', {'form': form, 'title': 'Add Category'})

@login_required
def category_edit(request, pk):
    category = get_object_or_404(Category, pk=pk, user=request.user)
    if request.method == 'POST':
        form = CategoryForm(request.POST, instance=category)
        if form.is_valid():
            form.save()
            messages.success(request, 'Category updated successfully!')
            return redirect('category_list')
    else:
        form = CategoryForm(instance=category)
    return render(request, 'expense/category_form.html', 
                 {'form': form, 'title': 'Edit Category'})

@login_required
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk, user=request.user)
    if request.method == 'POST':
        category.delete()
        messages.success(request, 'Category deleted successfully!')
        return redirect('category_list')
    return render(request, 'expense/category_confirm_delete.html', 
                 {'category': category})

# Additional API endpoints for specific functionalities
@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def monthly_summary(request):
    from django.db.models import Sum
    from django.db.models.functions import TruncMonth
    import datetime
    
    # Get the last 6 months of data
    six_months_ago = datetime.date.today() - datetime.timedelta(days=180)
    
    # Get both expenses and income for the last 6 months using optimized aggregation
    from django.db.models.functions import Coalesce
    
    months_data = Transaction.objects.filter(
        user=request.user,
        date__gte=six_months_ago
    ).annotate(
        month=TruncMonth('date')
    ).values('month', 'transaction_type').annotate(
        total=Sum(Coalesce('converted_amount', 'amount'))
    ).order_by('month', 'transaction_type')
    
    # Process data into separate expenses and income lists
    months = sorted(set(entry['month'] for entry in months_data))
    expenses = []
    income = []
    
    for month in months:
        month_expenses = next(
            (entry['total'] for entry in months_data 
             if entry['month'] == month and entry['transaction_type'] == 'expense'),
            0
        )
        month_income = next(
            (entry['total'] for entry in months_data 
             if entry['month'] == month and entry['transaction_type'] == 'income'),
            0
        )
        expenses.append(float(month_expenses))
        income.append(float(month_income))
    
    data = {
        'labels': [month.strftime('%B %Y') for month in months],
        'expenses': expenses,
        'income': income
    }
    
    return Response(data)

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def category_wise_expenses(request):
    from django.db.models import Sum
    import datetime
    
    # Get current month's data
    today = datetime.date.today()
    first_day = today.replace(day=1)
    
    # Filter out expenses without categories and use converted_amount if available
    from django.db.models.functions import Coalesce
    
    category_expenses = Transaction.objects.filter(
        user=request.user,
        date__gte=first_day,
        transaction_type='expense',
        category__isnull=False
    ).values(
        'category__name'
    ).annotate(
        total=Sum(Coalesce('converted_amount', 'amount'))
    ).order_by('-total')
    
    # Calculate budget usage
    for expense in category_expenses:
        try:
            category = Category.objects.get(
                user=request.user,
                name=expense['category__name']
            )
            if category.budget > 0:
                expense['budget_percentage'] = (expense['total'] / category.budget) * 100
            else:
                expense['budget_percentage'] = 0
        except Category.DoesNotExist:
            expense['budget_percentage'] = 0
    
    data = {
        'labels': [entry['category__name'] for entry in category_expenses],
        'values': [float(entry['total']) for entry in category_expenses],
        'budget_usage': [entry['budget_percentage'] for entry in category_expenses]
    }
    
    return Response(data)

@login_required
def export_transactions(request):
    """Export transactions to CSV file"""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="transactions_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv"'
    
    # Get user's transactions
    transactions = Transaction.objects.filter(user=request.user).order_by('-date')
    
    # Create CSV writer
    writer = csv.writer(response)
    
    # Write header
    writer.writerow([
        'Date',
        'Category',
        'Description',
        'Type',
        'Amount',
        'Currency',
        'Converted Amount',
        'Default Currency',
    ])
    
    # Write data
    for transaction in transactions:
        writer.writerow([
            transaction.date,
            transaction.category.name if transaction.category else 'No Category',
            transaction.description,
            transaction.get_transaction_type_display(),
            transaction.amount,
            transaction.original_currency,
            transaction.converted_amount,
            request.user.userpreference.default_currency,
        ])
    
    return response
    
    return Response(data)
