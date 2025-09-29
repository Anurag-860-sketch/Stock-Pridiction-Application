let stockChart = null;
let predictionChart = null;
let currentSymbol = '';

function showError(message) {
    const errorDiv = document.getElementById('error');
    errorDiv.textContent = message;
    errorDiv.style.display = 'block';
    setTimeout(() => {
        errorDiv.style.display = 'none';
    }, 5000);
}

function showLoading(show) {
    document.getElementById('loading').style.display = show ? 'block' : 'none';
}

function formatNumber(num) {
    if (num >= 1e12) return (num / 1e12).toFixed(2) + 'T';
    if (num >= 1e9) return (num / 1e9).toFixed(2) + 'B';
    if (num >= 1e6) return (num / 1e6).toFixed(2) + 'M';
    if (num >= 1e3) return (num / 1e3).toFixed(2) + 'K';
    return num.toFixed(2);
}

async function fetchStock() {
    const symbol = document.getElementById('stockSymbol').value.trim().toUpperCase();
    const period = document.getElementById('period').value;
    
    if (!symbol) {
        showError('Please enter a stock symbol');
        return;
    }
    
    currentSymbol = symbol;
    showLoading(true);
    document.getElementById('stockInfo').style.display = 'none';
    
    try {
        const response = await fetch(`/api/stock/${symbol}?period=${period}`);
        const data = await response.json();
        
        if (!response.ok) {
            throw new Error(data.error || 'Failed to fetch stock data');
        }
        
        displayStockData(data);
        document.getElementById('stockInfo').style.display = 'block';
        document.getElementById('predictionSection').style.display = 'block';
        
    } catch (error) {
        showError(error.message);
    } finally {
        showLoading(false);
    }
}

function displayStockData(data) {
    document.getElementById('companyName').textContent = `${data.company_name} (${data.symbol})`;
    document.getElementById('currentPrice').textContent = '$' + data.current_price.toFixed(2);
    
    const changeElement = document.getElementById('change');
    const changeText = `${data.change >= 0 ? '+' : ''}${data.change.toFixed(2)} (${data.change_percent.toFixed(2)}%)`;
    changeElement.textContent = changeText;
    changeElement.className = data.change >= 0 ? 'positive' : 'negative';
    
    document.getElementById('high52w').textContent = '$' + data.high_52week.toFixed(2);
    document.getElementById('low52w').textContent = '$' + data.low_52week.toFixed(2);
    document.getElementById('volume').textContent = formatNumber(data.volume);
    document.getElementById('marketCap').textContent = data.market_cap !== 'N/A' ? '$' + formatNumber(data.market_cap) : 'N/A';
    
    // Create chart
    const ctx = document.getElementById('stockChart').getContext('2d');
    
    if (stockChart) {
        stockChart.destroy();
    }
    
    const dates = data.historical_data.map(d => d.date);
    const prices = data.historical_data.map(d => d.close);
    
    stockChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: dates,
            datasets: [{
                label: 'Close Price',
                data: prices,
                borderColor: '#667eea',
                backgroundColor: 'rgba(102, 126, 234, 0.1)',
                tension: 0.4,
                fill: true
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: true
                },
                tooltip: {
                    mode: 'index',
                    intersect: false
                }
            },
            scales: {
                y: {
                    beginAtZero: false
                }
            }
        }
    });
}

async function predictStock() {
    const days = document.getElementById('predictionDays').value;
    const period = document.getElementById('period').value;
    
    showLoading(true);
    
    try {
        const response = await fetch(`/api/predict/${currentSymbol}?days=${days}&period=${period}`);
        const data = await response.json();
        
        if (!response.ok) {
            throw new Error(data.error || 'Failed to generate prediction');
        }
        
        displayPrediction(data);
        
    } catch (error) {
        showError(error.message);
    } finally {
        showLoading(false);
    }
}

function displayPrediction(data) {
    const ctx = document.getElementById('predictionChart').getContext('2d');
    
    if (predictionChart) {
        predictionChart.destroy();
    }
    
    const dates = data.predictions.map(d => d.date);
    const prices = data.predictions.map(d => d.predicted_price);
    
    predictionChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: dates,
            datasets: [{
                label: 'Predicted Price',
                data: prices,
                borderColor: '#10b981',
                backgroundColor: 'rgba(16, 185, 129, 0.1)',
                tension: 0.4,
                fill: true,
                borderDash: [5, 5]
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: {
                    display: true
                },
                tooltip: {
                    mode: 'index',
                    intersect: false
                },
                title: {
                    display: true,
                    text: `Prediction Accuracy: ${(data.accuracy * 100).toFixed(2)}%`
                }
            },
            scales: {
                y: {
                    beginAtZero: false
                }
            }
        }
    });
}

// Enter key support
document.getElementById('stockSymbol').addEventListener('keypress', function(e) {
    if (e.key === 'Enter') {
        fetchStock();
    }
});