import requests

# Speed threshold — faster than commercial aircraft is impossible
MAX_POSSIBLE_SPEED = 900  # km/h

# In-memory cache to avoid duplicate ip-api.com requests within a session
_reputation_cache = {}


def check_ip_reputation(ip):
    """
    Checks IP against ip-api.com (free, no API key needed).
    Returns whether IP is VPN, TOR, or hosting/datacenter.
    """
    if ip in _reputation_cache:
        return _reputation_cache[ip]

    try:
        response = requests.get(
            f"http://ip-api.com/json/{ip}?fields=proxy,hosting,tor",
            timeout=5
        )
        data = response.json()
        reputation = {
            'is_vpn': data.get('proxy', False),
            'is_tor': data.get('tor', False),
            'is_hosting': data.get('hosting', False)
        }
        _reputation_cache[ip] = reputation
        return reputation
    except Exception as e:
        print(f"[!] IP reputation check failed for {ip}: {e}")
        return {
            'is_vpn': False,
            'is_tor': False,
            'is_hosting': False
        }


def calculate_risk(result):
    """
    Takes a travel analysis result from distance.py
    and returns a risk score + severity + recommendation.
    """
    score = 0
    reasons = []

    # Rule 1: Speed based scoring
    speed = result['speed_kmh']
    if speed > 10000:
        score += 40
        reasons.append(f"Extreme speed detected: {speed} km/h (+40)")
    elif speed > MAX_POSSIBLE_SPEED:
        score += 30
        reasons.append(f"Impossible travel speed: {speed} km/h (+30)")

    # Rule 2: New country login
    if result['country1'] != result['country2']:
        score += 20
        reasons.append(f"Login from new country: {result['country2']} (+20)")

    # Rule 3: Check IP reputation via real API
    print(f"[*] Checking IP reputation for {result['ip2']}...")
    reputation = check_ip_reputation(result['ip2'])

    if reputation['is_tor']:
        score += 20
        reasons.append(f"TOR exit node detected via ip-api.com: {result['ip2']} (+20)")

    if reputation['is_vpn']:
        score += 10
        reasons.append(f"VPN/Proxy detected via ip-api.com: {result['ip2']} (+10)")

    if reputation['is_hosting']:
        score += 10
        reasons.append(f"Datacenter/Hosting IP detected: {result['ip2']} (+10)")

    # Rule 4: Failed login before suspicious login
    if result['status1'] == 'failed':
        score += 10
        reasons.append("Failed login attempt before this event (+10)")

    # Determine severity level
    if score >= 80:
        severity = "CRITICAL"
        recommendation = "Lock account immediately and force password reset"
    elif score >= 60:
        severity = "HIGH"
        recommendation = "Force MFA re-authentication and alert user"
    elif score >= 40:
        severity = "MEDIUM"
        recommendation = "Notify user and monitor session closely"
    elif score >= 20:
        severity = "LOW"
        recommendation = "Log event and review if behavior continues"
    else:
        severity = "INFO"
        recommendation = "No immediate action required"

    return {
        'user': result['user'],
        'time1': result['time1'],
        'time2': result['time2'],
        'country1': result['country1'],
        'city1': result['city1'],
        'country2': result['country2'],
        'city2': result['city2'],
        'distance_km': result['distance_km'],
        'speed_kmh': result['speed_kmh'],
        'lat1': result['lat1'],
        'lon1': result['lon1'],
        'lat2': result['lat2'],
        'lon2': result['lon2'],
        'risk_score': score,
        'severity': severity,
        'recommendation': recommendation,
        'reasons': reasons,
        'is_tor': reputation['is_tor'],
        'is_vpn': reputation['is_vpn'],
        'is_hosting': reputation['is_hosting']
    }


def is_impossible_travel(result):
    """
    Returns True if travel speed exceeds maximum possible speed.
    """
    return result['speed_kmh'] > MAX_POSSIBLE_SPEED


# Quick test
if __name__ == "__main__":
    from parser import parse_logs, get_login_pairs
    from distance import analyze_pair

    df = parse_logs("sample_logs/login_logs.csv")
    pairs = get_login_pairs(df)

    print("--- Risk Engine Results (with Live IP Reputation) ---\n")
    for pair in pairs:
        result = analyze_pair(pair)
        if result is None:
            continue

        risk = calculate_risk(result)

        print(f"User          : {risk['user']}")
        print(f"From          : {risk['city1']}, {risk['country1']}")
        print(f"To            : {risk['city2']}, {risk['country2']}")
        print(f"Speed         : {risk['speed_kmh']} km/h")
        print(f"TOR           : {risk['is_tor']}")
        print(f"VPN           : {risk['is_vpn']}")
        print(f"Hosting IP    : {risk['is_hosting']}")
        print(f"Risk Score    : {risk['risk_score']}")
        print(f"Severity      : {risk['severity']}")
        print(f"Recommendation: {risk['recommendation']}")
        print(f"Reasons:")
        for r in risk['reasons']:
            print(f"  → {r}")
        print("-" * 55)