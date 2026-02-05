# Configuration for OHLC Candle Counter & Strategy Backtest

# Time Range (Optional: Set to None to use all data in CSV)
START_DATE = None
END_DATE = None

# Higher Timeframe (HTF) settings (for Stoch RSI)
HTF_TIMEFRAME = "10min" 

# EMA Timeframe
EMA_TIMEFRAME = "10min" 

# VWAP Timeframe
VWAP_TIMEFRAME = "10min" 

# Base Timeframe (the actual candles being counted)
BASE_TIMEFRAME = "15min" 

# indicator Settings
EMA_LENGTH = 20

# Stochastic RSI Settings
RSI_LENGTH = 7
STOCH_LENGTH = 7
K_SMOOTHING = 4
D_SMOOTHING = 6

# WHICH 1-minute candle to use for the prediction?
# 1 = The very first minute (e.g., 10:00)
# 2 = The second minute (e.g., 10:01)
# 3 = The third minute (e.g., 10:02)
TARGET_MINUTE_INDEX = 4
