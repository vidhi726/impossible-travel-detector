import os
import geoip2.database
import geoip2.errors
import requests

# Path to your GeoLite2 database
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "GeoLite2-City.mmdb")

# Simple in-memory cache to avoid redundant lookups and stay within rate limits
_geo_cache = {}


def _lookup_ip_api(ip):
    """Fallback GeoIP lookup using ip-api.com when GeoLite2-City.mmdb is unavailable."""
    try:
        response = requests.get(
            f"http://ip-api.com/json/{ip}?fields=status,country,city,lat,lon",
            timeout=5
        )
        data = response.json()
        if data.get('status') == 'success':
            return {
                'ip': ip,
                'country': data.get('country') or 'Unknown',
                'city': data.get('city') or 'Unknown',
                'latitude': data.get('lat'),
                'longitude': data.get('lon')
            }
    except Exception as e:
        print(f"[!] ip-api.com GeoIP fallback error for {ip}: {e}")

    return {
        'ip': ip,
        'country': 'Unknown',
        'city': 'Unknown',
        'latitude': None,
        'longitude': None
    }


def get_location(ip):
    """
    Takes an IP address and returns location details.
    Uses local GeoLite2-City.mmdb when present, and falls back to ip-api.com.
    Returns a dict with country, city, latitude, longitude.
    """
    if ip in _geo_cache:
        return _geo_cache[ip]

    result = None

    if os.path.exists(DB_PATH):
        try:
            with geoip2.database.Reader(DB_PATH) as reader:
                response = reader.city(ip)
                result = {
                    'ip': ip,
                    'country': response.country.name or 'Unknown',
                    'city': response.city.name or 'Unknown',
                    'latitude': response.location.latitude,
                    'longitude': response.location.longitude
                }
        except geoip2.errors.AddressNotFoundError:
            result = None
        except Exception as e:
            print(f"[!] GeoIP error for {ip}: {e}")
            result = None

    if result is None:
        result = _lookup_ip_api(ip)

    _geo_cache[ip] = result
    return result


# Quick test
if __name__ == "__main__":
    test_ips = [
        "103.21.244.0",    # Aditya - India
        "85.214.132.117",  # Aditya - Germany
        "8.8.8.8",         # John   - USA (Google DNS)
        "41.203.64.1",     # John   - Africa
        "49.36.0.1",       # Priya  - India
        "177.71.128.0",    # Priya  - Brazil
        "185.220.101.1",   # Aditya - TOR node
    ]

    print("--- GeoIP Lookup Results ---\n")
    for ip in test_ips:
        loc = get_location(ip)
        print(f"IP: {loc['ip']}")
        print(f"  Country : {loc['country']}")
        print(f"  City    : {loc['city']}")
        print(f"  Lat/Lng : {loc['latitude']}, {loc['longitude']}")
        print()