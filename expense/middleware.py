from django.shortcuts import redirect
from django.urls import reverse
from django.contrib import messages
from .models import UserPreference

class UserPreferenceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            # Exclude certain paths from the check
            excluded_paths = [
                reverse('preferences'),
                reverse('edit_preferences'),
                reverse('login'),
                reverse('logout'),
                reverse('register'),
                '/admin/',
                '/static/',
                '/media/',
            ]
            
            if not any(request.path.startswith(path) for path in excluded_paths):
                try:
                    # Try to get user preferences
                    UserPreference.objects.get(user=request.user)
                except UserPreference.DoesNotExist:
                    # If preferences don't exist, redirect to preferences page
                    messages.warning(
                        request,
                        'Please set up your preferences before continuing.'
                    )
                    return redirect('preferences')

        response = self.get_response(request)
        return response
