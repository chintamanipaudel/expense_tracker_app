import csv
from io import StringIO
from decimal import Decimal
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from django.db.models import Sum
from django.template.loader import render_to_string

def export_transactions_to_csv(user, transactions=None):
    """Export user transactions to CSV"""
    if transactions is None:
        transactions = user.transaction_set.all().order_by('-date')
    
    output = StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow([
        'Date', 'Description', 'Category', 'Amount', 'Currency', 'Type'
    ])
    
    # Write data
    for transaction in transactions:
        writer.writerow([
            transaction.date.strftime('%Y-%m-%d'),
            transaction.description,
            transaction.category.name,
            float(transaction.amount),
            transaction.currency,
            transaction.type
        ])
    
    return output.getvalue()

def check_category_overspending(user):
    """Check for overspending in each category"""
    from .models import Category, Transaction
    
    today = timezone.now()
    month_start = today.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    alerts = []
    
    for category in Category.objects.filter(user=user):
        # Get total expenses for this category this month
        total_expenses = Transaction.objects.filter(
            user=user,
            category=category,
            type='expense',
            date__gte=month_start,
            date__lte=today
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        
        # Calculate percentage of budget used
        if category.budget > 0:
            budget_used_percentage = (total_expenses / category.budget) * 100
            
            # Alert if over 80% of budget
            if budget_used_percentage >= 80:
                alerts.append({
                    'category': category.name,
                    'budget': category.budget,
                    'spent': total_expenses,
                    'percentage': budget_used_percentage,
                    'remaining': category.budget - total_expenses
                })
    
    return alerts

def send_overspending_alert_email(user, alert):
    """Send email alert for category overspending"""
    subject = f'Budget Alert: {alert["category"]} category'
    html_message = render_to_string('expense/emails/overspending_alert.html', {
        'user': user,
        'alert': alert
    })
    
    send_mail(
        subject=subject,
        message='',
        html_message=html_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=True
    )
