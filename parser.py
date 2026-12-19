import pandas as pd
from datetime import datetime

def parse_logs(filepath):
    """
    Reads the login CSV log file and returns a cleaned DataFrame.
    """
    df = pd.read_csv(filepath)

    # Clean column names (remove accidental spaces)
    df.columns = df.columns.str.strip()

    # Convert timestamp column to datetime object
    df['timestamp'] = pd.to_datetime(df['timestamp'])

    # Sort by user and timestamp so logins are in order
    df = df.sort_values(by=['user', 'timestamp']).reset_index(drop=True)

    print(f"[+] Loaded {len(df)} login records for {df['user'].nunique()} users.")
    return df


def get_login_pairs(df):
    """
    For each user, pairs consecutive logins together.
    Example: login1 at 9:00, login2 at 9:30 → one pair to analyze.
    """
    pairs = []

    for user, group in df.groupby('user'):
        group = group.reset_index(drop=True)

        for i in range(len(group) - 1):
            login1 = group.iloc[i]
            login2 = group.iloc[i + 1]

            pair = {
                'user': user,
                'time1': login1['timestamp'],
                'ip1': login1['ip'],
                'status1': login1['status'],
                'time2': login2['timestamp'],
                'ip2': login2['ip'],
                'status2': login2['status'],
            }
            pairs.append(pair)

    print(f"[+] Generated {len(pairs)} login pairs for analysis.")
    return pairs


# Quick test — run this file directly to check if it works
if __name__ == "__main__":
    df = parse_logs("sample_logs/login_logs.csv")
    print("\n--- Raw Logs ---")
    print(df)

    pairs = get_login_pairs(df)
    print("\n--- Login Pairs ---")
    for p in pairs:
        print(p)

        