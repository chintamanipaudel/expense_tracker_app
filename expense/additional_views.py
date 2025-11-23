from django.http import HttpResponse
from django.contrib import messages
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from datetime import datetime
from .services import (
    export_transactions_to_csv,
    check_category_overspending,
    send_overspending_alert_email
)

@login_required
def export_transactions(request):
    """Export user transactions to CSV"""
    # Get filtered transactions if filters are applied
    transactions = None
    filter_form = TransactionFilterForm(user=request.user, data=request.GET or None)
    if filter_form.is_valid():
        transactions = Transaction.objects.filter(user=request.user)
        if filter_form.cleaned_data.get('start_date'):
            transactions = transactions.filter(date__gte=filter_form.cleaned_data['start_date'])
        if filter_form.cleaned_data.get('end_date'):
            transactions = transactions.filter(date__lte=filter_form.cleaned_data['end_date'])
        if filter_form.cleaned_data.get('category'):
            transactions = transactions.filter(category=filter_form.cleaned_data['category'])

    # Generate CSV
    csv_content = export_transactions_to_csv(request.user, transactions)
    
    # Create the HTTP response with CSV content
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="transactions_{timestamp}.csv"'
    response.write(csv_content)
    
    return response

@login_required
def check_budgets(request):
    """Check all category budgets and show alerts"""
    alerts = check_category_overspending(request.user)
    
    # Send email alerts if user has email notifications enabled
    user_pref = request.user.userpreference
    if user_pref.email_notifications:
        for alert in alerts:
            send_overspending_alert_email(request.user, alert)
    
    return render(request, 'expense/budget_alerts.html', {'alerts': alerts})
