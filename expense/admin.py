from django.contrib import admin
from .models import Category, Transaction, UserPreference

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'budget')
    list_filter = ('user',)
    search_fields = ('name', 'user__username')

@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ('user', 'amount', 'original_currency', 'converted_amount', 
                   'category', 'date', 'transaction_type')
    list_filter = ('user', 'category', 'transaction_type', 'date')
    search_fields = ('description', 'user__username', 'category__name')
    date_hierarchy = 'date'

@admin.register(UserPreference)
class UserPreferenceAdmin(admin.ModelAdmin):
    list_display = ('user', 'default_currency', 'monthly_budget', 'email_notifications')
    list_filter = ('default_currency', 'email_notifications')
    search_fields = ('user__username',)
