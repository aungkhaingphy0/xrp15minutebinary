import os
from binance_historical_data import BinanceDataDumper
from datetime import datetime

def download_xrp_data():
    """
    Downloads monthly 1-minute OHLCV data for XRPUSDT from Binance 
    into the '1m' directory using the binance-historical-data package.
    """
    # 1. Setup paths
    script_dir = os.path.dirname(os.path.abspath(__file__))
    output_dir = os.path.join(script_dir, '1m')
    
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
        print(f"Created directory: {output_dir}")

    # 2. Initialize the dumper
    # data_type can be 'klines', 'aggTrades', etc.
    dumper = BinanceDataDumper(
        path_to_save=output_dir,
        data_type="klines",
        data_frequency="1m"
    )

    # 3. Define tickers and date range
    ticker = "XRPUSDT"
    
    # We'll download from start of 2025 to the current date
    start_date = datetime(2025, 1, 1).date()
    end_date = datetime.now().date()

    print(f"Starting download for {ticker} from {start_date} to {end_date}...")
    
    try:
        dumper.dump_data(
            tickers=[ticker],
            start_date=start_date,
            end_date=end_date,
            is_to_update_existing=True
        )
        print("\n✓ Download completed successfully.")
        print(f"Data is saved in: {output_dir}")
        
    except Exception as e:
        print(f"\nError during download: {e}")
        print("Make sure you have installed the package: pip install binance-historical-data")

if __name__ == "__main__":
    download_xrp_data()
