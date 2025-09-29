from flask import Flask, render_template, request, jsonify
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split
import json

app = Flask(__name__)

# Function to fetch stock data
def get_stock_data(symbol, period='1y'):
    """
    Fetch stock data from Yahoo Finance
    symbol: Stock ticker symbol (e.g., 'AAPL', 'GOOGL', 'RELIANCE.NS')
    period: Time period ('1d', '5d', '1mo', '3mo', '6mo', '1y', '2y', '5y', 'max')
    """
    try:
        stock = yf.Ticker(symbol)
        df = stock.history(period=period)
        
        if df.empty:
            return None
        
        # Get company info
        info = stock.info
        company_name = info.get('longName', symbol)
        
        return {
            'data': df,
            'company_name': company_name,
            'info': info
        }
    except Exception as e:
        print(f"Error fetching data: {e}")
        return None

# Function to prepare data for prediction
def prepare_prediction_data(df):
    """Prepare data for machine learning model"""
    df = df.copy()
    df['Days'] = np.arange(len(df))
    
    # Adjust window sizes based on available data
    data_length = len(df)
    
    if data_length >= 30:
        ma_short = 7
        ma_long = 30
    elif data_length >= 14:
        ma_short = 3
        ma_long = 7
    else:
        ma_short = 2
        ma_long = 5
    
    # Create features with dynamic windows
    df['MA_Short'] = df['Close'].rolling(window=ma_short).mean()
    df['MA_Long'] = df['Close'].rolling(window=ma_long).mean()
    df['Volatility'] = df['Close'].rolling(window=ma_short).std()
    
    # Drop NaN values
    df = df.dropna()
    
    return df

# Function to predict future prices
def predict_stock_price(df, days_ahead=30):
    """Predict future stock prices using Linear Regression"""
    df = prepare_prediction_data(df)
    
    # Check if enough data remains after preparation
    if len(df) < 10:
        raise ValueError(f"Insufficient data after preparation. Only {len(df)} samples available. Need at least 10 samples.")
    
    # Features and target
    X = df[['Days', 'MA_Short', 'MA_Long', 'Volatility']]
    y = df['Close']
    
    # Adjust test_size based on available data
    if len(df) < 20:
        test_size = 0.1  # Use 10% for test if data is limited
    else:
        test_size = 0.2  # Use 20% for test normally
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=test_size, random_state=42)
    
    # Train model
    model = LinearRegression()
    model.fit(X_train, y_train)
    
    # Predict future prices
    last_day = df['Days'].iloc[-1]
    future_days = np.arange(last_day + 1, last_day + days_ahead + 1)
    
    # Use last known values for moving averages
    last_ma_short = df['MA_Short'].iloc[-1]
    last_ma_long = df['MA_Long'].iloc[-1]
    last_volatility = df['Volatility'].iloc[-1]
    
    future_features = np.column_stack([
        future_days,
        np.full(days_ahead, last_ma_short),
        np.full(days_ahead, last_ma_long),
        np.full(days_ahead, last_volatility)
    ])
    
    predictions = model.predict(future_features)
    
    # Calculate accuracy
    score = model.score(X_test, y_test)
    
    return predictions, score

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/stock/<symbol>')
def get_stock(symbol):
    """API endpoint to get stock data"""
    period = request.args.get('period', '1y')
    
    stock_data = get_stock_data(symbol, period)
    
    if not stock_data:
        return jsonify({'error': 'Stock not found or invalid symbol'}), 404
    
    df = stock_data['data']
    
    # Prepare response data
    response = {
        'symbol': symbol,
        'company_name': stock_data['company_name'],
        'current_price': float(df['Close'].iloc[-1]),
        'previous_close': float(df['Close'].iloc[-2]),
        'change': float(df['Close'].iloc[-1] - df['Close'].iloc[-2]),
        'change_percent': float((df['Close'].iloc[-1] - df['Close'].iloc[-2]) / df['Close'].iloc[-2] * 100),
        'high_52week': float(df['High'].max()),
        'low_52week': float(df['Low'].min()),
        'volume': int(df['Volume'].iloc[-1]),
        'market_cap': stock_data['info'].get('marketCap', 'N/A'),
        'historical_data': []
    }
    
    # Add historical data
    for date, row in df.iterrows():
        response['historical_data'].append({
            'date': date.strftime('%Y-%m-%d'),
            'open': float(row['Open']),
            'high': float(row['High']),
            'low': float(row['Low']),
            'close': float(row['Close']),
            'volume': int(row['Volume'])
        })
    
    return jsonify(response)

@app.route('/api/predict/<symbol>')
def predict_stock(symbol):
    """API endpoint to predict stock prices"""
    days = int(request.args.get('days', 30))
    period = request.args.get('period', '1y')
    
    stock_data = get_stock_data(symbol, period)
    
    if not stock_data:
        return jsonify({'error': 'Stock not found or invalid symbol'}), 404
    
    df = stock_data['data']
    
    # Check if enough data for prediction
    if len(df) < 40:
        return jsonify({
            'error': f'Insufficient data for prediction. Need at least 40 days of trading data, but only {len(df)} days available. Please select a longer time period (3 months or more recommended).'
        }), 400
    
    try:
        predictions, accuracy = predict_stock_price(df, days)
        
        # Generate future dates
        last_date = df.index[-1]
        future_dates = pd.date_range(start=last_date + timedelta(days=1), periods=days, freq='D')
        
        prediction_data = []
        for date, price in zip(future_dates, predictions):
            prediction_data.append({
                'date': date.strftime('%Y-%m-%d'),
                'predicted_price': float(price)
            })
        
        response = {
            'symbol': symbol,
            'company_name': stock_data['company_name'],
            'current_price': float(df['Close'].iloc[-1]),
            'predictions': prediction_data,
            'accuracy': float(accuracy),
            'days_predicted': days
        }
        
        return jsonify(response)
    
    except ValueError as ve:
        return jsonify({'error': f'Prediction error: {str(ve)}'}), 400
    except Exception as e:
        return jsonify({'error': f'Prediction error: {str(e)}'}), 500

@app.route('/api/search/<query>')
def search_stocks(query):
    """Search for stock symbols"""
    try:
        ticker = yf.Ticker(query)
        info = ticker.info
        
        return jsonify({
            'symbol': query,
            'name': info.get('longName', query),
            'sector': info.get('sector', 'N/A'),
            'industry': info.get('industry', 'N/A')
        })
    except:
        return jsonify({'error': 'Symbol not found'}), 404

if __name__ == '__main__':
    app.run(debug=True, port=5000)