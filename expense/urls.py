from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views
from . import additional_views

router = DefaultRouter()
router.register(r'categories', views.CategoryViewSet, basename='category')
router.register(r'transactions', views.TransactionViewSet, basename='transaction')
router.register(r'preferences', views.UserPreferenceViewSet, basename='preference')

urlpatterns = [
    # Authentication URLs
    path('register/', views.register_user, name='register'),
    path('login/', views.login_user, name='login'),
    path('logout/', views.logout_user, name='logout'),
    
    # Dashboard
    path('dashboard/', views.dashboard, name='dashboard'),
    
    # Transaction URLs
    path('transactions/', views.transaction_list, name='transaction_list'),
    path('transactions/add/', views.transaction_create, name='add_transaction'),
    path('transactions/<int:pk>/edit/', views.transaction_edit, name='transaction_edit'),
    path('transactions/<int:pk>/delete/', views.transaction_delete, name='transaction_delete'),
    path('transactions/delete-all/', views.delete_all_transactions, name='delete_all_transactions'),
    path('transactions/export/', views.export_transactions, name='export_transactions'),

    # Category URLs
    path('categories/', views.category_list, name='category_list'),
    path('categories/add/', views.category_create, name='category_create'),
    path('categories/<int:pk>/edit/', views.category_edit, name='category_edit'),
    path('categories/<int:pk>/delete/', views.category_delete, name='category_delete'),
    
    # Budget URLs
    path('budgets/check/', additional_views.check_budgets, name='check_budgets'),
    
    # User Preferences URL
    path('preferences/', views.user_preferences, name='preferences'),
    path('preferences/edit/', views.edit_preferences, name='edit_preferences'),
    path('preferences/refresh-currencies/', views.refresh_currencies, name='refresh_currencies'),
    
    # User Profile URL
    path('profile/', views.user_profile, name='user_profile'),

    # API URLs
    path('api/', include(router.urls)),
    path('api/monthly-summary/', views.monthly_summary, name='monthly-summary'),
    path('api/category-expenses/', views.category_wise_expenses, name='category-expenses'),
]
