from .utils import get_supported_currencies
from .models import UserPreference

def user_preferences(request):
    """Make user preferences available to all templates"""
    context = {}
    
    if request.user.is_authenticated:
        # Get user preference for currency display
        try:
            user_preference = UserPreference.objects.get(user=request.user)
            context['user_preference'] = user_preference
            context['currency_symbol'] = user_preference.get_currency_symbol()
        except UserPreference.DoesNotExist:
            # Default values if preferences don't exist
            context['currency_symbol'] = '$'
            
        # Get available currencies
        currencies = get_supported_currencies()
        if isinstance(currencies[0], tuple):
            context['currencies'] = currencies
        else:
            # Convert to list of tuples for the template if needed
            context['currencies'] = [(code, f"{code}") for code in currencies]
    return context
