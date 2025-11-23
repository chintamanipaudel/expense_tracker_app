from django.shortcuts import redirect
from django.contrib.auth.decorators import user_passes_test
from django.urls import reverse
from functools import wraps
from django.contrib import messages

def login_required_message(function):
    @wraps(function)
    def wrap(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.warning(request, "Please login to access this feature.")
            return redirect('login')
        return function(request, *args, **kwargs)
    return wrap
