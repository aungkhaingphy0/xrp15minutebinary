import pandas as pd
import numpy as np
import json
import os
import argparse
import config

def calculate_rsi(series, length):
    """Calculate RSI using the Pine Script (RMA) method."""
    delta = series.diff()
    alpha = 1 / length
    gain = (delta.where(delta > 0, 0))
    loss = (-delta.where(delta < 0, 0))
    
    avg_gain = gain.ewm(alpha=alpha, adjust=False).mean()
    avg_loss = loss.ewm(alpha=alpha, adjust=False).mean()
    
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

def calculate_stoch_rsi(series, rsi_length, stoch_length, k_smoothing, d_smoothing):
    """Calculate Stochastic RSI matching Pine Script logic."""
    rsi = calculate_rsi(series, rsi_length)
    
    rsi_min = rsi.rolling(window=stoch_length).min()
    rsi_max = rsi.rolling(window=stoch_length).max()
    
    stoch = 100 * (rsi - rsi_min) / (rsi_max - rsi_min)
    
    k = stoch.rolling(window=k_smoothing).mean()
    d = k.rolling(window=d_smoothing).mean()
    
    return k, d

def calculate_vwap(df):
    """Calculate VWAP with daily resets."""
    df['date'] = df['timestamp'].dt.date
    # Typical Price = (High + Low + Close) / 3
    df['tp'] = (df['high'] + df['low'] + df['close']) / 3
    df['tpv'] = df['tp'] * df['volume']
    
    # Cumulative Sums grouped by date
    groups = df.groupby('date')
    df['cum_tpv'] = groups['tpv'].cumsum()
    df['cum_v'] = groups['volume'].cumsum()
    
    return df['cum_tpv'] / df['cum_v']

def get_session(dt):
    """Returns the session name for a given timestamp (UTC), or None if outside sessions."""
    hour = dt.hour
    if 0 <= hour < 8:
        return "Asian"
    elif 8 <= hour < 16:
        return "London"
    elif 18 <= hour < 21:
        return "NY_PM"
    else:
        return None

def main():
    # 1. Automatically detect and sort CSV files relative to script location
    import re
    
    # Use script's directory instead of CWD
    script_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(script_dir, '1m')
    print(f"Searching for data in: {data_dir}")
    
    # Get all CSV files in 1m subdirectory
    csv_files = [f for f in os.listdir(data_dir) if f.endswith('.csv')]
    
    if not csv_files:
        print(f"Error: No CSV files found in {script_dir}.")
        return
    
    # Pattern to match: TICKER-TIMEFRAME-YYYY-MM.csv
    pattern = re.compile(r'([A-Z0-9]+)-([0-9]+[a-z])-(\d{4})-(\d{2})\.csv')
    
    # Group files by ticker
    ticker_files = {}
    for f in csv_files:
        match = pattern.match(f)
        if match:
            ticker = match.group(1)
            timeframe = match.group(2)
            year = int(match.group(3))
            month = int(match.group(4))
            
            if ticker not in ticker_files:
                ticker_files[ticker] = []
            ticker_files[ticker].append((year, month, f))
    
    if not ticker_files:
        print("Error: No valid CSV files found matching pattern TICKER-TIMEFRAME-YYYY-MM.csv")
        return
    
    # Display available tickers and let user choose
    tickers = sorted(ticker_files.keys())
    print("\nFound symbols:")
    for i, ticker in enumerate(tickers, 1):
        print(f"{i}. {ticker} ({len(ticker_files[ticker])} files)")
    
    # Get user selection
    while True:
        try:
            choice = input(f"\nSelect symbol (1-{len(tickers)}): ")
            choice_idx = int(choice) - 1
            if 0 <= choice_idx < len(tickers):
                selected_ticker = tickers[choice_idx]
                break
            else:
                print(f"Please enter a number between 1 and {len(tickers)}")
        except (ValueError, KeyboardInterrupt):
            print("\nOperation cancelled.")
            return
    
    # Sort selected ticker's files chronologically
    valid_files = ticker_files[selected_ticker]
    valid_files.sort(key=lambda x: (x[0], x[1]))
    sorted_files = [f[2] for f in valid_files]
    
    print(f"\n✓ Selected: {selected_ticker}")
    print(f"✓ Processing {len(sorted_files)} CSV files in chronological order:")
    for i, f in enumerate(sorted_files, 1):
        print(f"  [{i}] {f}")
    print()
    
    # 2. Load and concatenate all CSV files
    print("Loading and concatenating data...")
    dfs = []
    
    # Binance klines CSV format (no header)
    column_names = [
        'open_time', 'open', 'high', 'low', 'close', 'volume',
        'close_time', 'quote_volume', 'count', 'taker_buy_volume',
        'taker_buy_quote_volume', 'ignore'
    ]
    
    for csv_file in sorted_files:
        file_path = os.path.join(data_dir, csv_file)
        temp_df = pd.read_csv(file_path, header=None, names=column_names)
        dfs.append(temp_df)
    
    # Concatenate all dataframes
    df = pd.concat(dfs, ignore_index=True)
    print(f"Total rows loaded: {len(df)}")
    
    # Convert timestamp from microseconds to datetime
    df['timestamp'] = pd.to_datetime(df['open_time'], unit='us')

    # 3. Filter by Time Range
    if config.START_DATE:
        df = df[df['timestamp'] >= config.START_DATE]
    if config.END_DATE:
        df = df[df['timestamp'] <= config.END_DATE]
    
    df = df.sort_values('timestamp').reset_index(drop=True)
    
    if df.empty:
        print(f"No data found in range {config.START_DATE} to {config.END_DATE}")
        return

    # 4. Resample to Base Timeframe (The scale of the final loop)
    base_df = df.set_index('timestamp').resample(config.BASE_TIMEFRAME).agg({
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last',
        'volume': 'sum'
    }).dropna().reset_index()

    # 5. Calculate Indicators on separate timeframes
    # EMA Calculation
    ema_df = df.set_index('timestamp').resample(config.EMA_TIMEFRAME).agg({
        'close': 'last'
    }).dropna().reset_index()
    ema_df['ema'] = ema_df['close'].ewm(span=config.EMA_LENGTH, adjust=False).mean()

    # VWAP Calculation
    vwap_df = df.set_index('timestamp').resample(config.VWAP_TIMEFRAME).agg({
        'high': 'max',
        'low': 'min',
        'close': 'last',
        'volume': 'sum'
    }).dropna().reset_index()
    vwap_df['vwap'] = calculate_vwap(vwap_df)
    
    # 6. Calculate HTF Indicators (Stoch RSI Regime)
    htf_df = df.set_index('timestamp').resample(config.HTF_TIMEFRAME).agg({
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last',
        'volume': 'sum'
    }).dropna()
    
    # Calculate Stoch RSI on HTF
    htf_k, htf_d = calculate_stoch_rsi(
        htf_df['close'], 
        config.RSI_LENGTH, 
        config.STOCH_LENGTH, 
        config.K_SMOOTHING, 
        config.D_SMOOTHING
    )
    
    htf_df['htf_k'] = htf_k
    htf_df['htf_d'] = htf_d
    
    # Determine Regime on HTF
    htf_df['regime'] = 'NONE'
    htf_df.loc[htf_df['htf_k'] < htf_df['htf_d'], 'regime'] = 'RED'
    htf_df.loc[htf_df['htf_k'] > htf_df['htf_d'], 'regime'] = 'GREEN'
    
    # Shift regime by 1 to prevent look-ahead bias
    htf_df['regime_final'] = htf_df['regime'].shift(1)
    
    # 7. Merge everything onto Base DF
    # Merge EMA
    base_df = pd.merge_asof(
        base_df.sort_values('timestamp'),
        ema_df[['timestamp', 'ema']].sort_values('timestamp'),
        on='timestamp',
        direction='backward'
    )
    
    # Merge VWAP
    base_df = pd.merge_asof(
        base_df.sort_values('timestamp'),
        vwap_df[['timestamp', 'vwap']].sort_values('timestamp'),
        on='timestamp',
        direction='backward'
    )
    
    # Merge HTF Regime
    base_df = pd.merge_asof(
        base_df.sort_values('timestamp'), 
        htf_df[['regime_final']].sort_index(), 
        left_on='timestamp', 
        right_index=True,
        direction='backward'
    )
    base_df = base_df.rename(columns={'regime_final': 'current_regime'})
    df = base_df # Point df to base_df for the counting loop

    # 8. Counting Loop
    # Initialize counts for each session
    sessions = ["Asian", "London", "NY_PM"]
    session_results = {}
    
    for session in sessions:
        session_results[session] = {
            "base_counts": {
                "red_below_both": 0,
                "green_above_both": 0,
                "red_above_both": 0,
                "green_below_both": 0
            },
            "regime_counts": {
                "red_regime": {"total_candles": 0, "red_below_both": 0, "red_above_both": 0},
                "green_regime": {"total_candles": 0, "green_above_both": 0, "green_below_both": 0}
            }
        }
    
    # Iterate and count
    for _, row in df.iterrows():
        # Get the session for this timestamp
        session = get_session(row['timestamp'])
        if session is None:
            continue
            
        regime = row['current_regime']
        
        is_red = row['close'] < row['open']
        is_green = row['close'] > row['open']
        is_below = row['close'] < row['vwap'] and row['close'] < row['ema']
        is_above = row['close'] > row['vwap'] and row['close'] > row['ema']
        
        # Base Counts (Unfiltered)
        if is_red and is_below:
            session_results[session]["base_counts"]["red_below_both"] += 1
        if is_green and is_above:
            session_results[session]["base_counts"]["green_above_both"] += 1
        if is_red and is_above:
            session_results[session]["base_counts"]["red_above_both"] += 1
        if is_green and is_below:
            session_results[session]["base_counts"]["green_below_both"] += 1

        # Regime Counts (Filtered)
        if pd.isna(regime) or regime == 'NONE':
            continue
            
        if regime == 'RED':
            session_results[session]["regime_counts"]["red_regime"]["total_candles"] += 1
            if is_red and is_below:
                session_results[session]["regime_counts"]["red_regime"]["red_below_both"] += 1
            if is_red and is_above:
                session_results[session]["regime_counts"]["red_regime"]["red_above_both"] += 1
                
        elif regime == 'GREEN':
            session_results[session]["regime_counts"]["green_regime"]["total_candles"] += 1
            if is_green and is_above:
                session_results[session]["regime_counts"]["green_regime"]["green_above_both"] += 1
            if is_green and is_below:
                session_results[session]["regime_counts"]["green_regime"]["green_below_both"] += 1

    # 9. Output Result
    output = {
        "settings": {
            "base_tf": config.BASE_TIMEFRAME,
            "ema_tf": config.EMA_TIMEFRAME,
            "vwap_tf": config.VWAP_TIMEFRAME,
            "htf_tf": config.HTF_TIMEFRAME,
            "stoch_settings": f"{config.RSI_LENGTH},{config.STOCH_LENGTH},{config.K_SMOOTHING},{config.D_SMOOTHING}"
        },
        "sessions": session_results
    }
    
    # Save to file
    output_file = os.path.join(script_dir, "results_session.json")
    with open(output_file, 'w') as f:
        json.dump(output, indent=2, fp=f)
    
    print(f"\n✓ Analysis complete!")
    print(f"✓ Results saved to: {output_file}")
    print(json.dumps(output, indent=2))

if __name__ == "__main__":
    main()
