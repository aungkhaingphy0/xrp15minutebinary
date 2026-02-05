# XRPUSDT VwapBet Analysis & Prediction

This project implements a trading strategy analysis and validation system for XRPUSDT, focusing on triple confirmation logic using VWAP, EMA, and Higher Timeframe (HTF) Stochastic RSI.

## Project Overview

The system is designed to backtest and analyze trading signals based on three primary filters:
1.  **Regime Filter**: Uses HTF Stochastic RSI (typically 10m or 30m) to determine the overall market trend (GREEN for bullish, RED for bearish).
2.  **Trend Filter**: price position relative to an EMA (Exponential Moving Average).
3.  **Liquidity Filter**: price position relative to VWAP (Volume Weighted Average Price) with daily resets.

### Triple Confirmation Logic
-   **GREEN Signal**: Price is **above** both VWAP and EMA, and the HTF Regime is **GREEN**.
-   **RED Signal**: Price is **below** both VWAP and EMA, and the HTF Regime is **RED**.

## File Structure

-   `config.py`: Centralized configuration for timeframes, indicator lengths, and target prediction minutes.
-   `session_filter.py`: Main analysis script that processes CSV files, calculates indicators, and breaks down results by trading sessions (Asian, London, NY PM).
-   `prediction.py`: Validation script that uses a specific minute within a timeframe block (e.g., minute 4 of a 15m candle) to predict the final candle color.
-   `1m/`: Directory containing source 1-minute OHLCV data in CSV format (Binance klines format).
-   `results_session.json` / `prediction_results.json`: Output files containing processed metrics and accuracy reports.

## Setup & Requirements

### Prerequisites
- Python 3.x
- `pandas`
- `numpy`
- `binance-historical-data`

### Installation
```bash
pip install pandas numpy binance-historical-data
```

## Usage

### 1. Data Preparation
Before running the analysis, you need to download the historical 1-minute OHLCV data. 

Run the automated downloader:
```bash
python download_data.py
```
This script will fetch monthly klines from Binance and place them in the `1m/` directory.

### 2. Configuration
Adjust parameters in `config.py`:
- `HTF_TIMEFRAME`: Timeframe for regime detection (e.g., "10min").
- `BASE_TIMEFRAME`: The timeframe being analyzed (e.g., "15min").
- `TARGET_MINUTE_INDEX`: The specific minute used for prediction (e.g., 4 for the 4th minute).

### 3. Running Analysis
To run the session-based filter analysis:
```bash
python session_filter.py
```
This will allow you to select a symbol and generate a `results_session.json` report.

### 4. Running Prediction Validation
To test prediction accuracy:
```bash
python prediction.py
```
This evaluates how often the triple confirmation signal at the target minute accurately predicts the closing direction of the higher timeframe candle.

## Sessions
The analysis filters trades into three distinct UTC session windows:
-   **Asian**: 00:00 - 08:00
-   **London**: 08:00 - 16:00
-   **NY PM**: 18:00 - 21:00
