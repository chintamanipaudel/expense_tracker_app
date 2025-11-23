import requests
from decimal import Decimal
from django.core.cache import cache
import logging

logger = logging.getLogger(__name__)

EXCHANGE_RATE_API_KEY = '4f414c76b7eaa50cb2990b60'
BASE_URL = 'https://v6.exchangerate-api.com/v6'

def get_supported_currencies():
    """
    Get list of all supported currencies from the API with caching
    Endpoint: /codes
    """
    try:
        url = f"{BASE_URL}/{EXCHANGE_RATE_API_KEY}/codes"
        print(f"Fetching currencies from: {url}")
        
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        
        data = response.json()
        print(f"API response status: {data.get('result', 'unknown')}")
        
        if data.get('result') == 'success' and 'supported_codes' in data:
            # Convert the list of lists to list of tuples for Django choices
            currencies = [(code, f"{code} - {name}") for code, name in data['supported_codes']]
            print(f"Successfully fetched {len(currencies)} currencies")
            return currencies
            
        print("API response did not contain expected data format")
        return None
        
    except requests.exceptions.RequestException as e:
        print(f"Network error fetching currencies: {str(e)}")
        return None
    except Exception as e:
        print(f"Unexpected error fetching currencies: {str(e)}")
        return None

def get_exchange_rate(base_currency, target_currency, amount=None):
    """
    Get exchange rate between two currencies and optionally convert an amount
    Endpoint: /pair/{base_currency}/{target_currency}[/{amount}]
    """
    if base_currency == target_currency:
        if amount:
            return {
                'base_code': base_currency,
                'target_code': target_currency,
                'conversion_rate': Decimal('1.0'),
                'conversion_result': Decimal(str(amount))
            }
        return {
            'base_code': base_currency,
            'target_code': target_currency,
            'conversion_rate': Decimal('1.0')
        }

    try:
        # Construct API URL based on whether amount is provided
        if amount:
            url = f"{BASE_URL}/{EXCHANGE_RATE_API_KEY}/pair/{base_currency}/{target_currency}/{amount}"
        else:
            url = f"{BASE_URL}/{EXCHANGE_RATE_API_KEY}/pair/{base_currency}/{target_currency}"
        
        print(f"Fetching exchange rate from: {url}")
        
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        if data['result'] == 'success':
            result = {
                'base_code': data['base_code'],
                'target_code': data['target_code'],
                'conversion_rate': Decimal(str(data['conversion_rate'])),
                'time_last_update_utc': data['time_last_update_utc'],
                'time_next_update_utc': data['time_next_update_utc']
            }
            
            if amount:
                result['conversion_result'] = Decimal(str(data['conversion_result']))
            
            return result
            
        print(f"API Error: {data.get('error', 'Unknown error')}")
        return None
            
    except requests.exceptions.RequestException as e:
        print(f"Network error fetching exchange rate: {str(e)}")
        return None
    except Exception as e:
        print(f"Unexpected error fetching exchange rate: {str(e)}")
        return None
