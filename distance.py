from geopy.distance import geodesic
from geo_lookup import get_location


def calculate_distance(lat1, lon1, lat2, lon2):
    """
    Uses Haversine formula via GeoPy to calculate
    distance between two coordinates in kilometers.
    """
    point1 = (lat1, lon1)
    point2 = (lat2, lon2)
    distance_km = geodesic(point1, point2).kilometers
    return round(distance_km, 2)


def calculate_speed(distance_km, time1, time2):
    """
    Calculates travel speed in km/h between two login events.
    """
    time_diff = (time2 - time1).total_seconds() / 3600  # convert to hours

    if time_diff == 0:
        return float('inf')  # same time = infinite speed

    speed_kmh = distance_km / time_diff
    return round(speed_kmh, 2)


def analyze_pair(pair):
    """
    Takes a login pair from parser.py and returns
    full travel analysis with locations, distance and speed.
    """
    loc1 = get_location(pair['ip1'])
    loc2 = get_location(pair['ip2'])

    # Skip if either location is unknown
    if None in (loc1['latitude'], loc1['longitude'],
                loc2['latitude'], loc2['longitude']):
        return None

    # Skip if both IPs are in the same country (low risk)
    # We still process them but flag it
    same_country = loc1['country'] == loc2['country']

    distance_km = calculate_distance(
        loc1['latitude'], loc1['longitude'],
        loc2['latitude'], loc2['longitude']
    )

    speed_kmh = calculate_speed(distance_km, pair['time1'], pair['time2'])

    return {
        'user': pair['user'],
        'time1': pair['time1'],
        'time2': pair['time2'],
        'ip1': pair['ip1'],
        'ip2': pair['ip2'],
        'country1': loc1['country'],
        'city1': loc1['city'],
        'lat1': loc1['latitude'],
        'lon1': loc1['longitude'],
        'country2': loc2['country'],
        'city2': loc2['city'],
        'lat2': loc2['latitude'],
        'lon2': loc2['longitude'],
        'distance_km': distance_km,
        'speed_kmh': speed_kmh,
        'same_country': same_country,
        'status1': pair['status1'],
        'status2': pair['status2'],
    }


# Quick test
if __name__ == "__main__":
    from parser import parse_logs, get_login_pairs

    df = parse_logs("sample_logs/login_logs.csv")
    pairs = get_login_pairs(df)

    print("--- Travel Analysis ---\n")
    for pair in pairs:
        result = analyze_pair(pair)

        if result is None:
            print(f"[!] Skipped pair for {pair['user']} — unknown location\n")
            continue

        print(f"User     : {result['user']}")
        print(f"From     : {result['city1']}, {result['country1']}")
        print(f"To       : {result['city2']}, {result['country2']}")
        print(f"Distance : {result['distance_km']} km")
        print(f"Speed    : {result['speed_kmh']} km/h")
        print(f"Time Gap : {result['time1']} → {result['time2']}")
        print("-" * 50)