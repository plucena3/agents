"""Unit tests for stock price retrieval tools."""

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock
import pandas as pd
from src.tools.stock_tools import (
    retrieve_realtime_stock_price,
    retrieve_historical_stock_price,
    _price_cache,
    CACHE_DURATION_SECONDS
)


class TestRetrieveRealtimeStockPrice:
    """Test cases for retrieve_realtime_stock_price function."""
    
    def setup_method(self):
        """Clear cache before each test."""
        _price_cache.clear()
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_successful_price_retrieval(self, mock_ticker):
        """Test successful retrieval of real-time stock price."""
        # Mock yfinance response
        mock_stock = Mock()
        mock_stock.info = {
            'currentPrice': 150.25,
            'currency': 'USD',
            'previousClose': 148.50
        }
        mock_ticker.return_value = mock_stock
        
        result = retrieve_realtime_stock_price('AMZN')
        
        assert result['ticker'] == 'AMZN'
        assert result['price'] == 150.25
        assert result['currency'] == 'USD'
        assert result['change'] == 1.75
        assert result['change_percent'] == 1.18
        assert 'timestamp' in result
        assert 'error' not in result
        mock_ticker.assert_called_once_with('AMZN')
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_price_retrieval_with_regular_market_price(self, mock_ticker):
        """Test price retrieval when regularMarketPrice is used instead of currentPrice."""
        mock_stock = Mock()
        mock_stock.info = {
            'regularMarketPrice': 3250.75,
            'currency': 'USD',
            'previousClose': 3200.00
        }
        mock_ticker.return_value = mock_stock
        
        result = retrieve_realtime_stock_price('GOOGL')
        
        assert result['ticker'] == 'GOOGL'
        assert result['price'] == 3250.75
        assert result['change'] == 50.75
        assert result['change_percent'] == 1.59
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_invalid_ticker_symbol(self, mock_ticker):
        """Test handling of invalid ticker symbol."""
        mock_stock = Mock()
        mock_stock.info = {}
        mock_ticker.return_value = mock_stock
        
        result = retrieve_realtime_stock_price('INVALID')
        
        assert result['ticker'] == 'INVALID'
        assert 'error' in result
        assert 'Invalid ticker symbol' in result['error']
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_api_exception_handling(self, mock_ticker):
        """Test handling of yfinance API exceptions."""
        mock_ticker.side_effect = Exception('API connection failed')
        
        result = retrieve_realtime_stock_price('AAPL')
        
        assert result['ticker'] == 'AAPL'
        assert 'error' in result
        assert 'Failed to retrieve stock price' in result['error']
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_ticker_normalization(self, mock_ticker):
        """Test that ticker symbols are normalized to uppercase and trimmed."""
        mock_stock = Mock()
        mock_stock.info = {
            'currentPrice': 100.00,
            'currency': 'USD',
            'previousClose': 99.00
        }
        mock_ticker.return_value = mock_stock
        
        result = retrieve_realtime_stock_price('  aapl  ')
        
        assert result['ticker'] == 'AAPL'
        mock_ticker.assert_called_once_with('AAPL')
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_caching_mechanism(self, mock_ticker):
        """Test that price data is cached for 1 minute."""
        mock_stock = Mock()
        mock_stock.info = {
            'currentPrice': 150.00,
            'currency': 'USD',
            'previousClose': 148.00
        }
        mock_ticker.return_value = mock_stock
        
        # First call should hit the API
        result1 = retrieve_realtime_stock_price('AMZN')
        assert mock_ticker.call_count == 1
        
        # Second call within cache duration should use cache
        result2 = retrieve_realtime_stock_price('AMZN')
        assert mock_ticker.call_count == 1  # No additional API call
        assert result1['price'] == result2['price']
        assert result1['timestamp'] == result2['timestamp']
    
    @patch('src.tools.stock_tools.yf.Ticker')
    @patch('src.tools.stock_tools.datetime')
    def test_cache_expiration(self, mock_datetime, mock_ticker):
        """Test that cache expires after CACHE_DURATION_SECONDS."""
        # Setup mock datetime
        base_time = datetime(2024, 1, 1, 12, 0, 0)
        expired_time = base_time + timedelta(seconds=CACHE_DURATION_SECONDS + 1)
        
        mock_datetime.now.side_effect = [base_time, expired_time]
        mock_datetime.fromisoformat.return_value = base_time
        
        mock_stock = Mock()
        mock_stock.info = {
            'currentPrice': 150.00,
            'currency': 'USD',
            'previousClose': 148.00
        }
        mock_ticker.return_value = mock_stock
        
        # First call
        retrieve_realtime_stock_price('AMZN')
        assert mock_ticker.call_count == 1
        
        # Second call after cache expiration should hit API again
        retrieve_realtime_stock_price('AMZN')
        assert mock_ticker.call_count == 2
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_missing_previous_close(self, mock_ticker):
        """Test handling when previousClose is missing."""
        mock_stock = Mock()
        mock_stock.info = {
            'currentPrice': 150.00,
            'currency': 'USD'
        }
        mock_ticker.return_value = mock_stock
        
        result = retrieve_realtime_stock_price('AMZN')
        
        assert result['price'] == 150.00
        assert result['change'] == 0.0
        assert result['change_percent'] == 0.0
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_price_rounding(self, mock_ticker):
        """Test that prices are rounded to 2 decimal places."""
        mock_stock = Mock()
        mock_stock.info = {
            'currentPrice': 150.256789,
            'currency': 'USD',
            'previousClose': 148.123456
        }
        mock_ticker.return_value = mock_stock
        
        result = retrieve_realtime_stock_price('AMZN')
        
        assert result['price'] == 150.26
        assert result['change'] == 2.13
        assert result['change_percent'] == 1.44


class TestRetrieveHistoricalStockPrice:
    """Test cases for retrieve_historical_stock_price function."""
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_successful_historical_retrieval(self, mock_ticker):
        """Test successful retrieval of historical stock prices."""
        # Create mock historical data
        dates = pd.date_range('2024-01-01', periods=5, freq='D')
        mock_hist = pd.DataFrame({
            'Open': [100.0, 101.0, 102.0, 103.0, 104.0],
            'High': [105.0, 106.0, 107.0, 108.0, 109.0],
            'Low': [95.0, 96.0, 97.0, 98.0, 99.0],
            'Close': [102.0, 103.0, 104.0, 105.0, 106.0],
            'Volume': [1000000, 1100000, 1200000, 1300000, 1400000]
        }, index=dates)
        
        mock_stock = Mock()
        mock_stock.history.return_value = mock_hist
        mock_ticker.return_value = mock_stock
        
        result = retrieve_historical_stock_price('AMZN', '2024-01-01', '2024-01-05')
        
        assert result['ticker'] == 'AMZN'
        assert result['start_date'] == '2024-01-01'
        assert result['end_date'] == '2024-01-05'
        assert result['interval'] == '1d'
        assert len(result['data']) == 5
        assert 'error' not in result
        
        # Check first data point
        first_point = result['data'][0]
        assert first_point['date'] == '2024-01-01'
        assert first_point['open'] == 100.0
        assert first_point['high'] == 105.0
        assert first_point['low'] == 95.0
        assert first_point['close'] == 102.0
        assert first_point['volume'] == 1000000
        
        # Check summary statistics
        assert result['summary']['avg_price'] == 104.0
        assert result['summary']['min_price'] == 102.0
        assert result['summary']['max_price'] == 106.0
        assert result['summary']['total_days'] == 5
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_invalid_date_format(self, mock_ticker):
        """Test handling of invalid date format."""
        result = retrieve_historical_stock_price('AMZN', '01/01/2024', '01/05/2024')
        
        assert result['ticker'] == 'AMZN'
        assert 'error' in result
        assert 'Invalid date format' in result['error']
        mock_ticker.assert_not_called()
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_start_date_after_end_date(self, mock_ticker):
        """Test handling when start date is after end date."""
        result = retrieve_historical_stock_price('AMZN', '2024-01-10', '2024-01-01')
        
        assert result['ticker'] == 'AMZN'
        assert 'error' in result
        assert 'Start date must be before end date' in result['error']
        mock_ticker.assert_not_called()
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_empty_historical_data(self, mock_ticker):
        """Test handling when no historical data is available."""
        mock_stock = Mock()
        mock_stock.history.return_value = pd.DataFrame()
        mock_ticker.return_value = mock_stock
        
        result = retrieve_historical_stock_price('INVALID', '2024-01-01', '2024-01-05')
        
        assert result['ticker'] == 'INVALID'
        assert result['data'] == []
        assert 'error' in result
        assert 'No historical data available' in result['error']
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_custom_interval(self, mock_ticker):
        """Test historical retrieval with custom interval."""
        dates = pd.date_range('2024-01-01', periods=3, freq='W')
        mock_hist = pd.DataFrame({
            'Open': [100.0, 105.0, 110.0],
            'High': [102.0, 107.0, 112.0],
            'Low': [98.0, 103.0, 108.0],
            'Close': [101.0, 106.0, 111.0],
            'Volume': [5000000, 5500000, 6000000]
        }, index=dates)
        
        mock_stock = Mock()
        mock_stock.history.return_value = mock_hist
        mock_ticker.return_value = mock_stock
        
        result = retrieve_historical_stock_price('AMZN', '2024-01-01', '2024-01-31', interval='1wk')
        
        assert result['interval'] == '1wk'
        mock_stock.history.assert_called_once_with(
            start='2024-01-01',
            end='2024-01-31',
            interval='1wk'
        )
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_api_exception_handling(self, mock_ticker):
        """Test handling of yfinance API exceptions."""
        mock_ticker.side_effect = Exception('Network error')
        
        result = retrieve_historical_stock_price('AAPL', '2024-01-01', '2024-01-05')
        
        assert result['ticker'] == 'AAPL'
        assert 'error' in result
        assert 'Failed to retrieve historical stock data' in result['error']
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_ticker_normalization(self, mock_ticker):
        """Test that ticker symbols are normalized to uppercase and trimmed."""
        dates = pd.date_range('2024-01-01', periods=2, freq='D')
        mock_hist = pd.DataFrame({
            'Open': [100.0, 101.0],
            'High': [105.0, 106.0],
            'Low': [95.0, 96.0],
            'Close': [102.0, 103.0],
            'Volume': [1000000, 1100000]
        }, index=dates)
        
        mock_stock = Mock()
        mock_stock.history.return_value = mock_hist
        mock_ticker.return_value = mock_stock
        
        result = retrieve_historical_stock_price('  aapl  ', '2024-01-01', '2024-01-02')
        
        assert result['ticker'] == 'AAPL'
        mock_ticker.assert_called_once_with('AAPL')
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_data_rounding(self, mock_ticker):
        """Test that price values are rounded to 2 decimal places."""
        dates = pd.date_range('2024-01-01', periods=1, freq='D')
        mock_hist = pd.DataFrame({
            'Open': [100.123456],
            'High': [105.987654],
            'Low': [95.456789],
            'Close': [102.789012],
            'Volume': [1000000]
        }, index=dates)
        
        mock_stock = Mock()
        mock_stock.history.return_value = mock_hist
        mock_ticker.return_value = mock_stock
        
        result = retrieve_historical_stock_price('AMZN', '2024-01-01', '2024-01-01')
        
        data_point = result['data'][0]
        assert data_point['open'] == 100.12
        assert data_point['high'] == 105.99
        assert data_point['low'] == 95.46
        assert data_point['close'] == 102.79
    
    @patch('src.tools.stock_tools.yf.Ticker')
    def test_summary_calculations(self, mock_ticker):
        """Test that summary statistics are calculated correctly."""
        dates = pd.date_range('2024-01-01', periods=4, freq='D')
        mock_hist = pd.DataFrame({
            'Open': [100.0, 110.0, 90.0, 105.0],
            'High': [105.0, 115.0, 95.0, 110.0],
            'Low': [95.0, 105.0, 85.0, 100.0],
            'Close': [102.0, 112.0, 92.0, 107.0],
            'Volume': [1000000, 1100000, 1200000, 1300000]
        }, index=dates)
        
        mock_stock = Mock()
        mock_stock.history.return_value = mock_hist
        mock_ticker.return_value = mock_stock
        
        result = retrieve_historical_stock_price('AMZN', '2024-01-01', '2024-01-04')
        
        summary = result['summary']
        # Average of [102.0, 112.0, 92.0, 107.0] = 103.25
        assert summary['avg_price'] == 103.25
        assert summary['min_price'] == 92.0
        assert summary['max_price'] == 112.0
        assert summary['total_days'] == 4
