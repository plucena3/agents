"""Stock price retrieval tools using yfinance API."""

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import yfinance as yf

logger = logging.getLogger(__name__)

# Simple in-memory cache for real-time prices
_price_cache: Dict[str, Dict[str, Any]] = {}
CACHE_DURATION_SECONDS = 60


def retrieve_realtime_stock_price(ticker: str) -> Dict[str, Any]:
    """
    Retrieve current stock price for a given ticker symbol.
    
    Implements 1-minute caching to avoid rate limits.
    
    Args:
        ticker: Stock ticker symbol (e.g., 'AMZN', 'AAPL')
    
    Returns:
        Dictionary containing:
            - ticker: Stock ticker symbol
            - price: Current stock price
            - currency: Currency of the price
            - timestamp: ISO format timestamp of the data
            - change: Price change from previous close
            - change_percent: Percentage change from previous close
            - error: Error message if retrieval failed
    """
    ticker = ticker.upper().strip()
    
    # Check cache
    now = datetime.now()
    if ticker in _price_cache:
        cached_data = _price_cache[ticker]
        cache_time = datetime.fromisoformat(cached_data["timestamp"])
        if (now - cache_time).total_seconds() < CACHE_DURATION_SECONDS:
            logger.info(f"Returning cached price for {ticker}")
            return cached_data
    
    try:
        logger.info(f"Fetching real-time price for {ticker}")
        stock = yf.Ticker(ticker)
        info = stock.info
        
        # Check if ticker is valid
        if not info or "currentPrice" not in info:
            # Try alternative field
            if "regularMarketPrice" in info:
                current_price = info["regularMarketPrice"]
            else:
                logger.error(f"Invalid ticker or no price data: {ticker}")
                return {
                    "ticker": ticker,
                    "error": f"Invalid ticker symbol or no price data available for {ticker}"
                }
        else:
            current_price = info["currentPrice"]
        
        # Extract relevant data
        currency = info.get("currency", "USD")
        previous_close = info.get("previousClose", current_price)
        
        # Calculate change
        change = current_price - previous_close
        change_percent = (change / previous_close * 100) if previous_close else 0.0
        
        result = {
            "ticker": ticker,
            "price": round(current_price, 2),
            "currency": currency,
            "timestamp": now.isoformat(),
            "change": round(change, 2),
            "change_percent": round(change_percent, 2)
        }
        
        # Cache the result
        _price_cache[ticker] = result
        
        logger.info(f"Successfully retrieved price for {ticker}: ${current_price}")
        return result
        
    except Exception as e:
        logger.error(f"Error fetching price for {ticker}: {str(e)}")
        return {
            "ticker": ticker,
            "error": f"Failed to retrieve stock price: {str(e)}"
        }


def retrieve_historical_stock_price(
    ticker: str,
    start_date: str,
    end_date: str,
    interval: str = "1d"
) -> Dict[str, Any]:
    """
    Retrieve historical stock prices for a given ticker and date range.
    
    Args:
        ticker: Stock ticker symbol (e.g., 'AMZN', 'AAPL')
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
        interval: Data interval - valid values: 1d, 1wk, 1mo (default: 1d)
    
    Returns:
        Dictionary containing:
            - ticker: Stock ticker symbol
            - start_date: Start date of the range
            - end_date: End date of the range
            - interval: Data interval used
            - data: List of price data points with date, open, high, low, close, volume
            - summary: Summary statistics (avg_price, min_price, max_price)
            - error: Error message if retrieval failed
    """
    ticker = ticker.upper().strip()
    
    try:
        logger.info(f"Fetching historical prices for {ticker} from {start_date} to {end_date}")
        
        # Validate and parse dates
        try:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError as e:
            logger.error(f"Invalid date format: {e}")
            return {
                "ticker": ticker,
                "error": f"Invalid date format. Use YYYY-MM-DD format. Error: {str(e)}"
            }
        
        if start_dt > end_dt:
            return {
                "ticker": ticker,
                "error": "Start date must be before end date"
            }
        
        # Fetch historical data
        stock = yf.Ticker(ticker)
        hist = stock.history(start=start_date, end=end_date, interval=interval)
        
        # Check if data was returned
        if hist.empty:
            logger.warning(f"No historical data found for {ticker}")
            return {
                "ticker": ticker,
                "start_date": start_date,
                "end_date": end_date,
                "interval": interval,
                "data": [],
                "summary": {},
                "error": f"No historical data available for {ticker} in the specified date range"
            }
        
        # Convert to list of dictionaries
        data_points: List[Dict[str, Any]] = []
        for date, row in hist.iterrows():
            data_points.append({
                "date": date.strftime("%Y-%m-%d"),
                "open": round(float(row["Open"]), 2),
                "high": round(float(row["High"]), 2),
                "low": round(float(row["Low"]), 2),
                "close": round(float(row["Close"]), 2),
                "volume": int(row["Volume"])
            })
        
        # Calculate summary statistics
        close_prices = [point["close"] for point in data_points]
        summary = {
            "avg_price": round(sum(close_prices) / len(close_prices), 2),
            "min_price": round(min(close_prices), 2),
            "max_price": round(max(close_prices), 2),
            "total_days": len(data_points)
        }
        
        result = {
            "ticker": ticker,
            "start_date": start_date,
            "end_date": end_date,
            "interval": interval,
            "data": data_points,
            "summary": summary
        }
        
        logger.info(f"Successfully retrieved {len(data_points)} data points for {ticker}")
        return result
        
    except Exception as e:
        logger.error(f"Error fetching historical data for {ticker}: {str(e)}")
        return {
            "ticker": ticker,
            "start_date": start_date,
            "end_date": end_date,
            "error": f"Failed to retrieve historical stock data: {str(e)}"
        }
