import pandas as pd
import numpy as np
import json
import os
import re
import config

# ==========================================
# CONFIGURATION
# ==========================================

# Session Windows (Start Hour, End Hour UTC)
SESSIONS = {
    "Asian":  (0, 8),
    "London": (8, 16),
    "NY_PM":  (18, 21)
}

# Indicator Settings
EMA_LENGTH = 9
EMA_TF = "10min"      # 10-minute indicators
HTF_TF = "30min"      # 30-minute regime

# Aggressive Stoch RSI Settings (7, 7, 4, 6)
RSI_LEN = 7
STOCH_LEN = 7
K_SMOOTH = 4
D_SMOOTH = 6

# WHICH 1-minute candle to use for the prediction?
# Configured in config.py as TARGET_MINUTE_INDEX

# ==========================================
# HELPER FUNCTIONS
# ==========================================

def is_in_session(dt):
    """Returns True if timestamp hour is within valid sessions."""
    h = dt.hour
    for _, (start, end) in SESSIONS.items():
        if start <= h < end:
            return True
    return False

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
    df = df.copy()
    df['date'] = df['timestamp'].dt.date
    df['tp'] = (df['high'] + df['low'] + df['close']) / 3
    df['tpv'] = df['tp'] * df['volume']
    
    groups = df.groupby('date')
    df['cum_tpv'] = groups['tpv'].cumsum()
    df['cum_v'] = groups['volume'].cumsum()
    
    return df['cum_tpv'] / df['cum_v']

def resample_ohlcv(df, timeframe):
    """Resamples data to target timeframe."""
    logic = {
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last',
        'volume': 'sum'
    }
    return df.resample(timeframe).agg(logic).dropna()

# ==========================================
# MAIN EXECUTION
# ==========================================

def main():
    # 1. Automatically detect and sort CSV files
    script_dir = os.path.dirname(os.path.abspath(__file__))
    data_dir = os.path.join(script_dir, '1m')
    print(f"Searching for data in: {data_dir}")
    
    csv_files = [f for f in os.listdir(data_dir) if f.endswith('.csv')]
    
    if not csv_files:
        print(f"Error: No CSV files found in {data_dir}.")
        return
    
    # Pattern to match: TICKER-TIMEFRAME-YYYY-MM.csv
    pattern = re.compile(r'([A-Z0-9]+)-([0-9]+[a-z])-(\d{4})-(\d{2})\.csv')
    
    ticker_files = {}
    for f in csv_files:
        match = pattern.match(f)
        if match:
            ticker = match.group(1)
            year = int(match.group(3))
            month = int(match.group(4))
            
            if ticker not in ticker_files:
                ticker_files[ticker] = []
            ticker_files[ticker].append((year, month, f))
    
    if not ticker_files:
        print("Error: No valid CSV files found matching pattern TICKER-TIMEFRAME-YYYY-MM.csv")
        return
    
    tickers = sorted(ticker_files.keys())
    print("\\nFound symbols:")
    for i, ticker in enumerate(tickers, 1):
        print(f"{i}. {ticker} ({len(ticker_files[ticker])} files)")
    
    while True:
        try:
            choice = input(f"\\nSelect symbol (1-{len(tickers)}): ")
            choice_idx = int(choice) - 1
            if 0 <= choice_idx < len(tickers):
                selected_ticker = tickers[choice_idx]
                break
            else:
                print(f"Please enter a number between 1 and {len(tickers)}")
        except (ValueError, KeyboardInterrupt):
            print("\\nOperation cancelled.")
            return
    
    valid_files = ticker_files[selected_ticker]
    valid_files.sort(key=lambda x: (x[0], x[1]))
    sorted_files = [f[2] for f in valid_files]
    
    print(f"\\n✓ Selected: {selected_ticker}")
    print(f"✓ Processing {len(sorted_files)} CSV files...")
    
    # 2. Load and concatenate all CSV files
    print("Loading data...")
    dfs = []
    
    column_names = [
        'open_time', 'open', 'high', 'low', 'close', 'volume',
        'close_time', 'quote_volume', 'count', 'taker_buy_volume',
        'taker_buy_quote_volume', 'ignore'
    ]
    
    for csv_file in sorted_files:
        file_path = os.path.join(data_dir, csv_file)
        temp_df = pd.read_csv(file_path, header=None, names=column_names)
        dfs.append(temp_df)
    
    df = pd.concat(dfs, ignore_index=True)
    print(f"Total rows loaded: {len(df)}")
    
    # Convert timestamp from microseconds to datetime
    df['timestamp'] = pd.to_datetime(df['open_time'], unit='us')
    df = df.sort_values('timestamp').reset_index(drop=True)
    
    # Set timestamp as index for resampling
    df_indexed = df.set_index('timestamp')
    
    # 3. Calculate 10m Indicators (EMA & VWAP)
    print("Calculating indicators...")
    df_10m = resample_ohlcv(df_indexed, EMA_TF)
    df_10m['ema'] = df_10m['close'].ewm(span=EMA_LENGTH, adjust=False).mean()
    
    # VWAP with daily reset
    df_10m_vwap = df_10m.reset_index()
    df_10m_vwap['vwap'] = calculate_vwap(df_10m_vwap)
    df_10m = df_10m_vwap.set_index('timestamp')
    
    # 4. Calculate 30m Regime (Stoch RSI)
    df_30m = resample_ohlcv(df_indexed, HTF_TF)
    k, d_line = calculate_stoch_rsi(df_30m['close'], RSI_LEN, STOCH_LEN, K_SMOOTH, D_SMOOTH)
    
    # Define Regime: Green if K > D, Red if K < D
    # IMPORTANT: Shift by 1 to prevent look-ahead bias
    df_30m['regime'] = np.where(k > d_line, 'GREEN', 'RED')
    df_30m['regime'] = df_30m['regime'].shift(1)
    
    # 5. Merge Indicators back to 1m Dataframe
    df_merged = df_indexed.join(df_10m[['ema', 'vwap']], rsuffix='_10m')
    df_merged['ema'] = df_merged['ema'].ffill()
    df_merged['vwap'] = df_merged['vwap'].ffill()
    
    df_merged = df_merged.join(df_30m[['regime']], rsuffix='_30m')
    df_merged['regime'] = df_merged['regime'].ffill()
    
    # 6. Prepare Verification Data (The 15m Candles we are predicting)
    df_15m_target = resample_ohlcv(df_indexed, '15min')
    df_15m_target['is_green'] = df_15m_target['close'] > df_15m_target['open']
    df_15m_target['is_red'] = df_15m_target['close'] < df_15m_target['open']
    
    # 7. Run Prediction Loop
    correct_red, wrong_red = 0, 0
    correct_green, wrong_green = 0, 0
    
    print(f"Running prediction logic using Minute {config.TARGET_MINUTE_INDEX} of the 15m block...")
    
    for ts, row in df_merged.iterrows():
        # 1. TRIGGER CHECK: Is this the N-th minute?
        # % 15 gives 0-14. If Target is 2 (2nd minute), we want index 1.
        if ts.minute % 15 != (config.TARGET_MINUTE_INDEX - 1):
            continue
            
        # 2. FILTER: Session
        if not is_in_session(ts):
            continue
            
        # Get Indicators
        price = row['close']
        ema = row['ema']
        vwap = row['vwap']
        regime = row['regime']
        
        # Skip if any indicator is missing
        if pd.isna(ema) or pd.isna(vwap) or pd.isna(regime):
            continue
        
        # 3. PREDICTION (Same Triple Confirmation Logic)
        prediction = None
        if regime == 'RED' and price < ema and price < vwap:
            prediction = 'RED'
        elif regime == 'GREEN' and price > ema and price > vwap:
            prediction = 'GREEN'
            
        if not prediction:
            continue
            
        # 4. VERIFICATION (Look up the PARENT 15m candle)
        # We find the start of the current 15m block by subtracting the offset
        minutes_offset = config.TARGET_MINUTE_INDEX - 1
        parent_15m_start = ts - pd.Timedelta(minutes=minutes_offset)
        
        if parent_15m_start in df_15m_target.index:
            actual = df_15m_target.loc[parent_15m_start]
            
            # Check if the 15m candle ended Red or Green
            if prediction == 'RED':
                if actual['is_red']: correct_red += 1
                else: wrong_red += 1
            elif prediction == 'GREEN':
                if actual['is_green']: correct_green += 1
                else: wrong_green += 1

    # 8. Output Results
    total_red = correct_red + wrong_red
    total_green = correct_green + wrong_green
    
    print("\\n" + "="*50)
    print(f"PREDICTION RESULTS (Session Filtered: {list(SESSIONS.keys())})")
    print("="*50)
    
    print(f"\\n[RED PREDICTIONS]")
    print(f"Correct:  {correct_red}")
    print(f"Wrong:    {wrong_red}")
    if total_red > 0: print(f"Accuracy: {correct_red/total_red:.2%}")
    
    print(f"\\n[GREEN PREDICTIONS]")
    print(f"Correct:  {correct_green}")
    print(f"Wrong:    {wrong_green}")
    if total_green > 0: print(f"Accuracy: {correct_green/total_green:.2%}")
    
    total_correct = correct_red + correct_green
    total_all = total_red + total_green
    if total_all > 0:
        print("-" * 30)
        print(f"OVERALL ACCURACY: {total_correct/total_all:.2%}")
        print("-" * 30)
    
    # Save results to JSON
    output = {
        "settings": {
            "target_minute_index": config.TARGET_MINUTE_INDEX,
            "ema_tf": EMA_TF,
            "ema_length": EMA_LENGTH,
            "htf_tf": HTF_TF,
            "stoch_settings": f"{RSI_LEN},{STOCH_LEN},{K_SMOOTH},{D_SMOOTH}",
            "sessions": list(SESSIONS.keys())
        },
        "results": {
            "red_predictions": {"correct": correct_red, "wrong": wrong_red, "accuracy": f"{correct_red/total_red:.2%}" if total_red > 0 else "N/A"},
            "green_predictions": {"correct": correct_green, "wrong": wrong_green, "accuracy": f"{correct_green/total_green:.2%}" if total_green > 0 else "N/A"},
            "overall_accuracy": f"{total_correct/total_all:.2%}" if total_all > 0 else "N/A"
        }
    }
    
    output_file = os.path.join(script_dir, "prediction_results.json")
    with open(output_file, 'w') as f:
        json.dump(output, indent=2, fp=f)
    
    print(f"\\n✓ Results saved to: {output_file}")

if __name__ == "__main__":
    main()
