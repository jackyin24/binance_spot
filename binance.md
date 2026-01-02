# 币安USDT现货价格监控实现方案

## 一、方案可行性分析

### 1.1 方案概述
您的方案是：**每10秒通过API获取一次所有USDT现货价格，记录价格历史，计算1800秒（30分钟）内的涨跌幅，当涨幅超过30%时触发提醒。**

### 1.2 可行性评估

✅ **完全可行**，理由如下：

1. **API频率要求**：
   - 币安REST API的权重限制：单个IP每分钟最多1200次请求
   - 每10秒获取一次 ≈ 每分钟6次请求，远低于限制
   - 使用 `/api/v3/ticker/price` 接口可以一次性获取所有交易对价格

2. **延迟要求**：
   - 每10秒获取一次数据，最大延迟为10秒（远小于30秒要求）
   - API响应时间通常在100-500ms，完全满足需求

3. **数据存储**：
   - 需要存储每个交易对的价格历史（时间戳 + 价格）
   - 只需保留最近1800秒的数据，内存占用可控
   - 假设有500个USDT交易对，每个数据点约50字节，总内存约：500 × (1800/10) × 50 ≈ 4.5MB

4. **计算效率**：
   - 每次只需计算当前价格与1800秒前价格的涨跌幅
   - 时间复杂度：O(n)，n为交易对数量，计算速度极快

### 1.3 方案优势

- ✅ 实现简单，无需WebSocket
- ✅ 延迟低（10秒内）
- ✅ 资源占用小
- ✅ 易于维护和调试

## 二、技术实现方案

### 2.1 技术栈

- **编程语言**：Python 3.7+
- **核心依赖库**：
  - `requests`：HTTP请求
  - `time` / `datetime`：时间处理
  - `collections.deque`：高效的时间序列数据存储
  - `smtplib` / `email.mime.text`：邮件发送（Python标准库）
  - `threading`：多线程处理（可选，用于提醒功能）

### 2.2 币安API接口

#### 2.2.1 获取所有USDT交易对
```
GET https://api.binance.com/api/v3/exchangeInfo
```
返回所有交易对信息，筛选 `quoteAsset == 'USDT'` 且 `status == 'TRADING'` 的交易对。

#### 2.2.2 获取所有交易对最新价格
```
GET https://api.binance.com/api/v3/ticker/price
```
返回所有交易对的最新价格，无需参数，一次调用获取全部。

**注意**：如果交易对数量过多，可以考虑使用：
```
GET https://api.binance.com/api/v3/ticker/24hr?symbol=BTCUSDT
```
但需要循环调用，效率较低。推荐使用 `/ticker/price` 一次性获取。

### 2.3 数据结构设计

#### 2.3.1 价格历史记录
使用 `collections.deque` 存储每个交易对的价格历史：

```python
from collections import deque
from datetime import datetime

# 数据结构示例
price_history = {
    'BTCUSDT': deque([
        {'timestamp': 1234567890.0, 'price': 50000.0},
        {'timestamp': 1234567900.0, 'price': 50100.0},
        # ... 最多存储1800秒的数据（约180条记录）
    ], maxlen=180),  # maxlen限制最大长度，自动删除旧数据
    'ETHUSDT': deque([...]),
    # ...
}
```

**优势**：
- `deque` 支持高效的首尾操作
- `maxlen` 参数自动限制长度，无需手动清理旧数据
- 内存占用可控

#### 2.3.2 已提醒记录
使用 `set` 记录已经提醒过的交易对（避免重复提醒）：

```python
alerted_pairs = set()  # 存储已提醒的交易对
```

### 2.4 核心算法流程

```
1. 初始化
   - 获取所有USDT交易对列表
   - 初始化价格历史字典（每个交易对一个deque）

2. 主循环（每10秒执行一次）
   a. 调用API获取所有交易对最新价格
   b. 对每个交易对：
      - 将新价格和时间戳添加到对应的deque
      - 查找1800秒前的价格记录
      - 计算涨跌幅 = (当前价格 - 1800秒前价格) / 1800秒前价格 × 100%
      - 如果涨跌幅 > 30% 且未提醒过：
         * 触发提醒
         * 记录到已提醒集合
   c. 等待10秒，重复步骤2

3. 提醒逻辑
   - 打印到控制台
   - 发送邮件提醒到指定邮箱
```

### 2.5 关键实现细节

#### 2.5.1 查找1800秒前的价格
由于数据是每10秒记录一次，1800秒前大约是第180条记录（1800/10=180）。

但更精确的方法是：
```python
target_timestamp = current_timestamp - 1800
# 在deque中查找最接近target_timestamp的价格记录
```

#### 2.5.2 处理数据不足1800秒的情况
在启动后的前1800秒内，如数据长度不足1800秒，则**跳过检查**，不进行涨幅检测。

#### 2.5.3 重复提醒策略
- 为每个交易对设置冷却时间，只有在**上次提醒后6小时（21600秒）**才允许重复提醒同一交易对。
- 在提醒时记录提醒时间戳，冷却期内跳过该交易对的提醒。

#### 2.5.4 邮件提醒配置
- **SMTP服务器**：smtp.sina.com（端口587/TLS，备用465/SSL）
- **发送邮箱**：wwyin24@sina.com
- **接收邮箱**：1223619509@qq.com
- **授权码**：af1f8b88e69d1c27
- 邮件内容包含交易对名称、涨幅百分比、提醒时间等信息
- 代码已实现自动重试机制：如果TLS端口失败，会自动尝试SSL端口

## 三、代码实现框架

### 3.1 项目结构

```
binance_monitor/
├── binance_monitor.py    # 主程序
├── requirements.txt      # 依赖列表
└── README.md            # 使用说明
```

### 3.2 核心代码框架

```python
import requests
import time
import smtplib
from collections import deque
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, List

class BinancePriceMonitor:
    def __init__(self):
        self.api_base = "https://api.binance.com/api/v3"
        self.price_history: Dict[str, deque] = {}
        self.alerted_pairs: Dict[str, float] = {}  # {symbol: last_alert_time}
        self.alert_cooldown = 21600  # 6小时冷却时间（21600秒）
        self.usdt_pairs = []
        
        # 邮件配置
        self.smtp_server = "smtp.sina.com"
        self.smtp_port = 587  # 新浪邮箱SMTP端口（TLS）
        self.sender_email = "wwyin24@sina.com"
        self.sender_password = "af1f8b88e69d1c27"  # 授权码
        self.receiver_email = "1223619509@qq.com"
        
    def get_usdt_pairs(self) -> List[str]:
        """获取所有USDT交易对"""
        url = f"{self.api_base}/exchangeInfo"
        response = requests.get(url)
        data = response.json()
        pairs = [
            s['symbol'] 
            for s in data['symbols'] 
            if s['quoteAsset'] == 'USDT' and s['status'] == 'TRADING'
        ]
        return pairs
    
    def get_all_prices(self) -> Dict[str, float]:
        """获取所有交易对的最新价格"""
        url = f"{self.api_base}/ticker/price"
        response = requests.get(url)
        data = response.json()
        prices = {item['symbol']: float(item['price']) for item in data}
        return prices
    
    def record_price(self, symbol: str, price: float):
        """记录价格到历史"""
        if symbol not in self.price_history:
            self.price_history[symbol] = deque(maxlen=180)
        
        self.price_history[symbol].append({
            'timestamp': time.time(),
            'price': price
        })
    
    def calculate_change(self, symbol: str) -> float:
        """计算1800秒内的涨跌幅（%）"""
        if symbol not in self.price_history:
            return 0.0
        
        history = self.price_history[symbol]
        if len(history) < 2:
            return 0.0
        
        current = history[-1]
        target_time = current['timestamp'] - 1800
        
        # 查找1800秒前的价格
        old_price = None
        for record in history:
            if record['timestamp'] <= target_time:
                old_price = record['price']
            else:
                break
        
        if old_price is None:
            # 数据不足1800秒，使用最早的数据
            old_price = history[0]['price']
        
        current_price = current['price']
        change = (current_price - old_price) / old_price * 100
        return change
    
    def should_alert(self, symbol: str) -> bool:
        """判断是否应该提醒（考虑冷却时间）"""
        if symbol not in self.alerted_pairs:
            return True
        
        last_alert_time = self.alerted_pairs[symbol]
        if time.time() - last_alert_time > self.alert_cooldown:
            return True
        
        return False
    
    def send_email(self, subject: str, body: str):
        """发送邮件"""
        try:
            # 创建邮件对象
            msg = MIMEMultipart()
            msg['From'] = self.sender_email
            msg['To'] = self.receiver_email
            msg['Subject'] = subject
            
            # 添加邮件正文
            msg.attach(MIMEText(body, 'plain', 'utf-8'))
            
            # 连接SMTP服务器并发送
            server = smtplib.SMTP(self.smtp_server, self.smtp_port)
            server.starttls()  # 启用TLS加密
            server.login(self.sender_email, self.sender_password)
            server.send_message(msg)
            server.quit()
            
            print(f"邮件发送成功: {subject}")
            return True
        except Exception as e:
            print(f"邮件发送失败: {e}")
            # 如果587端口失败，尝试使用465端口（SSL）
            try:
                server = smtplib.SMTP_SSL(self.smtp_server, 465)
                server.login(self.sender_email, self.sender_password)
                server.send_message(msg)
                server.quit()
                print(f"邮件发送成功（使用SSL）: {subject}")
                return True
            except Exception as e2:
                print(f"邮件发送失败（SSL也失败）: {e2}")
                return False
    
    def send_alert(self, symbol: str, change: float):
        """发送提醒（控制台 + 邮件）"""
        # 控制台输出
        alert_msg = f"[ALERT] {symbol} 在30分钟内涨幅 {change:.2f}%"
        print(alert_msg)
        
        # 发送邮件
        subject = f"币安价格提醒 - {symbol} 涨幅超过30%"
        body = f"""
币安现货价格监控提醒

交易对: {symbol}
涨幅: {change:.2f}%
时间窗口: 30分钟（1800秒）
提醒时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

请及时关注市场变化！
        """
        self.send_email(subject, body)
        
        # 记录提醒时间
        self.alerted_pairs[symbol] = time.time()
    
    def monitor_loop(self):
        """主监控循环"""
        print("正在获取USDT交易对列表...")
        self.usdt_pairs = self.get_usdt_pairs()
        print(f"找到 {len(self.usdt_pairs)} 个USDT交易对")
        
        print("开始监控价格变化...")
        while True:
            try:
                # 获取所有价格
                prices = self.get_all_prices()
                
                # 只处理USDT交易对
                for symbol in self.usdt_pairs:
                    if symbol not in prices:
                        continue
                    
                    price = prices[symbol]
                    self.record_price(symbol, price)
                    
                    # 计算涨跌幅
                    change = self.calculate_change(symbol)
                    
                    # 检查是否需要提醒
                    if change > 30.0 and self.should_alert(symbol):
                        self.send_alert(symbol, change)
                
                # 等待10秒
                time.sleep(10)
                
            except Exception as e:
                print(f"错误: {e}")
                time.sleep(10)  # 出错后等待10秒再重试

if __name__ == "__main__":
    monitor = BinancePriceMonitor()
    monitor.monitor_loop()
```

### 3.3 Web界面实现

#### 3.3.1 项目结构更新

```
binance_monitor/
├── binance_monitor.py    # 主程序（监控逻辑）
├── web_app.py            # Web界面应用
├── templates/
│   └── index.html        # 前端页面
├── static/
│   └── style.css         # 样式文件（可选）
├── requirements.txt      # 依赖列表
└── README.md            # 使用说明
```

#### 3.3.2 Web界面代码实现

**web_app.py** - Flask Web应用：

```python
from flask import Flask, render_template, jsonify
import requests
import time
import threading
from collections import deque
from datetime import datetime
from typing import Dict, List

app = Flask(__name__)

# 监控类（简化版，用于Web显示）
class WebMonitor:
    def __init__(self):
        self.api_base = "https://api.binance.com/api/v3"
        self.price_history: Dict[str, deque] = {}
        self.usdt_pairs = []
        
    def get_usdt_pairs(self) -> List[str]:
        """获取所有USDT交易对"""
        url = f"{self.api_base}/exchangeInfo"
        response = requests.get(url)
        data = response.json()
        pairs = [
            s['symbol'] 
            for s in data['symbols'] 
            if s['quoteAsset'] == 'USDT' and s['status'] == 'TRADING'
        ]
        return pairs
    
    def get_all_prices(self) -> Dict[str, float]:
        """获取所有交易对的最新价格"""
        url = f"{self.api_base}/ticker/price"
        response = requests.get(url)
        data = response.json()
        prices = {item['symbol']: float(item['price']) for item in data}
        return prices
    
    def record_price(self, symbol: str, price: float):
        """记录价格到历史"""
        if symbol not in self.price_history:
            self.price_history[symbol] = deque(maxlen=180)
        
        self.price_history[symbol].append({
            'timestamp': time.time(),
            'price': price
        })
    
    def calculate_change(self, symbol: str) -> float:
        """计算1800秒内的涨跌幅（%）"""
        if symbol not in self.price_history:
            return 0.0
        
        history = self.price_history[symbol]
        if len(history) < 2:
            return 0.0
        
        current = history[-1]
        target_time = current['timestamp'] - 1800
        
        # 查找1800秒前的价格
        old_price = None
        for record in history:
            if record['timestamp'] <= target_time:
                old_price = record['price']
            else:
                break
        
        if old_price is None:
            # 数据不足1800秒，返回0（不显示涨跌幅）
            return 0.0
        
        current_price = current['price']
        change = (current_price - old_price) / old_price * 100
        return change

# 创建监控实例
monitor = WebMonitor()

# 存储当前所有币种的数据（用于Web显示）
current_data = {
    'timestamp': None,
    'pairs': []  # [{symbol, price, change_30min}, ...]
}

def update_web_data():
    """更新Web界面显示的数据"""
    global current_data
    
    while True:
        try:
            # 获取所有价格
            prices = monitor.get_all_prices()
            
            # 准备显示数据
            pairs_data = []
            for symbol in monitor.usdt_pairs:
                if symbol not in prices:
                    continue
                
                price = prices[symbol]
                
                # 记录价格
                monitor.record_price(symbol, price)
                
                # 计算30分钟涨跌幅
                change = monitor.calculate_change(symbol)
                
                pairs_data.append({
                    'symbol': symbol,
                    'price': price,
                    'change_30min': change
                })
            
            # 按涨跌幅排序（降序）
            pairs_data.sort(key=lambda x: x['change_30min'], reverse=True)
            
            # 更新全局数据
            current_data['timestamp'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            current_data['pairs'] = pairs_data
            
            time.sleep(10)  # 每10秒更新一次
            
        except Exception as e:
            print(f"更新Web数据错误: {e}")
            time.sleep(10)

@app.route('/')
def index():
    """主页面"""
    return render_template('index.html')

@app.route('/api/data')
def get_data():
    """API接口：获取当前数据"""
    return jsonify(current_data)

if __name__ == "__main__":
    # 初始化：获取USDT交易对列表
    print("正在获取USDT交易对列表...")
    monitor.usdt_pairs = monitor.get_usdt_pairs()
    print(f"找到 {len(monitor.usdt_pairs)} 个USDT交易对")
    
    # 启动数据更新线程
    update_thread = threading.Thread(target=update_web_data, daemon=True)
    update_thread.start()
    
    # 启动Flask Web服务器
    print("Web界面启动中...")
    print("访问 http://127.0.0.1:5000 查看监控界面")
    app.run(host='0.0.0.0', port=5000, debug=False)
```

**templates/index.html** - 前端页面：

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>币安USDT现货价格监控</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }
        
        .container {
            max-width: 1400px;
            margin: 0 auto;
            background: white;
            border-radius: 15px;
            box-shadow: 0 10px 40px rgba(0,0,0,0.2);
            overflow: hidden;
        }
        
        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            text-align: center;
        }
        
        .header h1 {
            font-size: 32px;
            margin-bottom: 10px;
        }
        
        .header .time {
            font-size: 18px;
            opacity: 0.9;
        }
        
        .stats {
            display: flex;
            justify-content: space-around;
            padding: 20px;
            background: #f8f9fa;
            border-bottom: 2px solid #e9ecef;
        }
        
        .stat-item {
            text-align: center;
        }
        
        .stat-item .label {
            font-size: 14px;
            color: #6c757d;
            margin-bottom: 5px;
        }
        
        .stat-item .value {
            font-size: 24px;
            font-weight: bold;
            color: #495057;
        }
        
        .table-container {
            padding: 20px;
            overflow-x: auto;
        }
        
        table {
            width: 100%;
            border-collapse: collapse;
            font-size: 14px;
        }
        
        thead {
            background: #f8f9fa;
            position: sticky;
            top: 0;
        }
        
        th {
            padding: 15px;
            text-align: left;
            font-weight: 600;
            color: #495057;
            border-bottom: 2px solid #dee2e6;
        }
        
        td {
            padding: 12px 15px;
            border-bottom: 1px solid #e9ecef;
        }
        
        tbody tr:hover {
            background: #f8f9fa;
        }
        
        .symbol {
            font-weight: bold;
            color: #212529;
            font-size: 15px;
        }
        
        .price {
            color: #495057;
            font-family: 'Courier New', monospace;
        }
        
        .change {
            font-weight: bold;
            font-size: 15px;
        }
        
        .change.positive {
            color: #28a745;
        }
        
        .change.negative {
            color: #dc3545;
        }
        
        .change.neutral {
            color: #6c757d;
        }
        
        .loading {
            text-align: center;
            padding: 40px;
            color: #6c757d;
        }
        
        .refresh-indicator {
            position: fixed;
            top: 20px;
            right: 20px;
            background: rgba(255,255,255,0.95);
            padding: 8px 16px;
            border-radius: 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            font-size: 11px;
            color: #6c757d;
            opacity: 0;
            transition: opacity 0.3s ease;
            pointer-events: none;
            z-index: 1000;
        }
        
        .refresh-indicator.visible {
            opacity: 0.7;
        }
        
        /* 数据更新时的平滑过渡效果 */
        td, .stat-item .value {
            transition: background-color 0.3s ease, color 0.3s ease;
        }
        
        /* 价格变化高亮效果 */
        .price-updated {
            background-color: rgba(40, 167, 69, 0.1) !important;
            animation: highlight 1s ease-out;
        }
        
        .price-downdated {
            background-color: rgba(220, 53, 69, 0.1) !important;
            animation: highlight 1s ease-out;
        }
        
        @keyframes highlight {
            0% { background-color: rgba(40, 167, 69, 0.3); }
            100% { background-color: transparent; }
        }
        
        /* 表格行平滑更新 */
        tbody tr {
            transition: opacity 0.2s ease;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>💰 币安USDT现货价格监控</h1>
            <div class="time" id="currentTime">加载中...</div>
        </div>
        
        <div class="stats">
            <div class="stat-item">
                <div class="label">监控币种数</div>
                <div class="value" id="totalPairs">-</div>
            </div>
            <div class="stat-item">
                <div class="label">涨幅>30%</div>
                <div class="value" id="highGainers" style="color: #28a745;">-</div>
            </div>
            <div class="stat-item">
                <div class="label">跌幅>30%</div>
                <div class="value" id="highLosers" style="color: #dc3545;">-</div>
            </div>
        </div>
        
        <div class="refresh-indicator" id="refreshIndicator">🔄 数据更新中...</div>
        
        <div class="table-container">
            <table id="priceTable">
                <thead>
                    <tr>
                        <th>排名</th>
                        <th>币种</th>
                        <th>当前价格 (USDT)</th>
                        <th>30分钟涨跌幅</th>
                    </tr>
                </thead>
                <tbody id="tableBody">
                    <tr>
                        <td colspan="4" class="loading">正在加载数据...</td>
                    </tr>
                </tbody>
            </table>
        </div>
    </div>
    
    <script>
        // 存储当前数据，用于对比变化
        let currentPairsData = new Map();
        let isUpdating = false;
        
        // 格式化价格显示
        function formatPrice(price) {
            return parseFloat(price).toLocaleString('zh-CN', {
                minimumFractionDigits: 2,
                maximumFractionDigits: 8
            });
        }
        
        // 更新单个表格行（只更新变化的数据）
        function updateTableRow(row, pair, index, oldData) {
            const cells = row.querySelectorAll('td');
            
            // 更新排名（如果变化）
            if (cells[0].textContent != index + 1) {
                cells[0].textContent = index + 1;
            }
            
            // 更新价格（如果变化）
            const newPrice = formatPrice(pair.price);
            if (cells[2].textContent !== newPrice) {
                const oldPrice = oldData ? parseFloat(oldData.price) : null;
                const priceChanged = oldPrice && oldPrice !== parseFloat(pair.price);
                
                if (priceChanged) {
                    // 添加高亮效果
                    if (parseFloat(pair.price) > oldPrice) {
                        cells[2].classList.add('price-updated');
                        setTimeout(() => cells[2].classList.remove('price-updated'), 1000);
                    } else if (parseFloat(pair.price) < oldPrice) {
                        cells[2].classList.add('price-downdated');
                        setTimeout(() => cells[2].classList.remove('price-downdated'), 1000);
                    }
                }
                cells[2].textContent = newPrice;
            }
            
            // 更新涨跌幅（如果变化）
            const change = pair.change_30min;
            const changeClass = change > 0 ? 'positive' : (change < 0 ? 'negative' : 'neutral');
            const changeSymbol = change > 0 ? '+' : '';
            const newChangeText = `${changeSymbol}${change.toFixed(2)}%`;
            
            if (cells[3].textContent !== newChangeText) {
                cells[3].className = `change ${changeClass}`;
                cells[3].textContent = newChangeText;
            }
        }
        
        // 更新页面数据（智能更新，不刷新整个页面）
        function updateData() {
            if (isUpdating) return; // 防止重复更新
            isUpdating = true;
            
            // 显示更新指示器（淡入）
            const indicator = document.getElementById('refreshIndicator');
            indicator.classList.add('visible');
            
            fetch('/api/data')
                .then(response => response.json())
                .then(data => {
                    // 保存当前滚动位置
                    const tableContainer = document.querySelector('.table-container');
                    const scrollTop = tableContainer.scrollTop;
                    
                    // 更新当前时间（平滑更新）
                    const timeElement = document.getElementById('currentTime');
                    timeElement.textContent = `当前时间: ${data.timestamp || '未知'}`;
                    
                    // 更新统计数据（平滑更新）
                    const pairs = data.pairs || [];
                    const totalPairsEl = document.getElementById('totalPairs');
                    const highGainersEl = document.getElementById('highGainers');
                    const highLosersEl = document.getElementById('highLosers');
                    
                    if (totalPairsEl.textContent != pairs.length) {
                        totalPairsEl.textContent = pairs.length;
                    }
                    
                    const highGainers = pairs.filter(p => p.change_30min > 30).length;
                    const highLosers = pairs.filter(p => p.change_30min < -30).length;
                    
                    if (highGainersEl.textContent != highGainers) {
                        highGainersEl.textContent = highGainers;
                    }
                    if (highLosersEl.textContent != highLosers) {
                        highLosersEl.textContent = highLosers;
                    }
                    
                    // 智能更新表格（只更新变化的数据）
                    const tbody = document.getElementById('tableBody');
                    const existingRows = Array.from(tbody.querySelectorAll('tr'));
                    
                    if (pairs.length === 0) {
                        if (existingRows.length === 0 || existingRows[0].querySelector('.loading')) {
                            tbody.innerHTML = '<tr><td colspan="4" class="loading">暂无数据</td></tr>';
                        }
                    } else {
                        // 创建新的数据Map用于快速查找
                        const newPairsMap = new Map(pairs.map((p, i) => [p.symbol, { ...p, index: i }]));
                        
                        // 更新现有行或创建新行
                        pairs.forEach((pair, index) => {
                            const oldData = currentPairsData.get(pair.symbol);
                            let row = existingRows.find(r => {
                                const symbolCell = r.querySelector('.symbol');
                                return symbolCell && symbolCell.textContent === pair.symbol;
                            });
                            
                            if (row) {
                                // 行已存在，只更新变化的数据
                                updateTableRow(row, pair, index, oldData);
                            } else {
                                // 创建新行
                                const change = pair.change_30min;
                                const changeClass = change > 0 ? 'positive' : (change < 0 ? 'negative' : 'neutral');
                                const changeSymbol = change > 0 ? '+' : '';
                                
                                const newRow = document.createElement('tr');
                                newRow.innerHTML = `
                                    <td>${index + 1}</td>
                                    <td class="symbol">${pair.symbol}</td>
                                    <td class="price">${formatPrice(pair.price)}</td>
                                    <td class="change ${changeClass}">${changeSymbol}${change.toFixed(2)}%</td>
                                `;
                                
                                // 插入到正确位置（保持排序）
                                if (index < existingRows.length) {
                                    tbody.insertBefore(newRow, existingRows[index] || null);
                                } else {
                                    tbody.appendChild(newRow);
                                }
                            }
                        });
                        
                        // 删除不再存在的行
                        existingRows.forEach(row => {
                            const symbolCell = row.querySelector('.symbol');
                            if (symbolCell && !newPairsMap.has(symbolCell.textContent)) {
                                row.style.opacity = '0';
                                setTimeout(() => row.remove(), 200);
                            }
                        });
                        
                        // 更新排序（如果顺序变化）
                        const currentRows = Array.from(tbody.querySelectorAll('tr'));
                        let needsReorder = false;
                        pairs.forEach((pair, index) => {
                            const row = currentRows.find(r => {
                                const symbolCell = r.querySelector('.symbol');
                                return symbolCell && symbolCell.textContent === pair.symbol;
                            });
                            if (row && currentRows.indexOf(row) !== index) {
                                needsReorder = true;
                            }
                        });
                        
                        if (needsReorder) {
                            // 重新排序：先移除所有行，再按新顺序添加
                            const rowsMap = new Map();
                            currentRows.forEach(row => {
                                const symbolCell = row.querySelector('.symbol');
                                if (symbolCell) {
                                    rowsMap.set(symbolCell.textContent, row);
                                }
                            });
                            
                            tbody.innerHTML = '';
                            pairs.forEach(pair => {
                                const row = rowsMap.get(pair.symbol);
                                if (row) {
                                    tbody.appendChild(row);
                                }
                            });
                        }
                    }
                    
                    // 恢复滚动位置
                    tableContainer.scrollTop = scrollTop;
                    
                    // 更新当前数据Map
                    currentPairsData = new Map(pairs.map(p => [p.symbol, p]));
                    
                    // 隐藏更新指示器（淡出）
                    setTimeout(() => {
                        indicator.classList.remove('visible');
                    }, 500);
                    
                    isUpdating = false;
                })
                .catch(error => {
                    console.error('获取数据失败:', error);
                    indicator.classList.remove('visible');
                    isUpdating = false;
                });
        }
        
        // 页面加载时立即更新
        updateData();
        
        // 每10秒自动更新一次（只更新数据，不刷新页面）
        setInterval(updateData, 10000);
        
        // 实时更新时间显示（每秒更新，不影响其他内容）
        setInterval(() => {
            const now = new Date();
            const timeStr = now.toLocaleString('zh-CN', {
                year: 'numeric',
                month: '2-digit',
                day: '2-digit',
                hour: '2-digit',
                minute: '2-digit',
                second: '2-digit'
            });
            const timeElement = document.getElementById('currentTime');
            if (timeElement && timeElement.textContent.includes('当前时间:')) {
                timeElement.textContent = `当前时间: ${timeStr}`;
            }
        }, 1000);
    </script>
</body>
</html>
```

#### 3.3.3 使用说明

1. **安装依赖**：
```bash
pip install flask requests
```

2. **创建目录结构**：
```bash
mkdir -p templates static
```

3. **运行Web应用**：
```bash
python web_app.py
```

4. **访问Web界面**：
   - 打开浏览器访问：`http://127.0.0.1:5000`
   - 或访问：`http://localhost:5000`

#### 3.3.4 Web界面功能特点

- ✅ **实时显示当前时间**：页面顶部显示当前时间，每秒更新
- ✅ **数据统计**：显示监控币种总数、涨幅>30%和跌幅>30%的数量
- ✅ **价格表格**：
  - 显示所有USDT交易对
  - 按30分钟涨跌幅降序排列
  - 颜色标识：绿色（上涨）、红色（下跌）
  - 价格格式化显示
- ✅ **智能数据更新**：每10秒自动更新数据，**只更新变化的内容，不刷新整个页面**
  - 保持滚动位置
  - 平滑过渡动画
  - 价格变化高亮提示
  - 无闪烁、无页面跳转
- ✅ **响应式设计**：适配不同屏幕尺寸
- ✅ **美观界面**：现代化渐变背景和卡片式布局

#### 3.3.5 数据更新机制说明

**重要**：Web界面采用**智能增量更新**机制，**不会刷新整个页面**，具体实现如下：

1. **数据获取方式**：
   - 使用JavaScript的 `fetch()` API通过AJAX方式获取数据
   - 只请求 `/api/data` 接口获取JSON数据
   - **不会触发页面刷新或跳转**

2. **DOM更新策略**：
   - **智能对比**：对比新旧数据，只更新变化的内容
   - **行级更新**：表格行存在时，只更新变化的价格和涨跌幅
   - **位置保持**：更新时保持用户当前的滚动位置
   - **平滑过渡**：使用CSS过渡动画，避免视觉闪烁

3. **用户体验优化**：
   - 价格变化时短暂高亮显示（绿色上涨，红色下跌）
   - 更新指示器淡入淡出，不遮挡内容
   - 统计数据平滑更新
   - 时间显示每秒更新，不影响其他内容

4. **性能优化**：
   - 防止重复更新（更新锁机制）
   - 使用Map数据结构快速查找
   - 最小化DOM操作

#### 3.3.6 注意事项

1. **数据更新频率**：Web界面每10秒自动更新数据，与监控程序同步
2. **性能考虑**：如果币种数量很多（>1000），可以考虑分页显示或虚拟滚动
3. **安全性**：生产环境建议添加访问认证和HTTPS
4. **并发访问**：Flask默认是单线程，如需支持多用户并发，可使用 `gunicorn` 或 `uwsgi`
5. **浏览器兼容性**：使用现代浏览器（Chrome、Firefox、Edge等）以获得最佳体验

## 四、优化建议

### 4.1 性能优化

1. **并发请求**：如果需要更低的延迟，可以使用 `asyncio` + `aiohttp` 实现异步请求
2. **数据持久化**：使用SQLite或Redis存储价格历史，支持程序重启后继续监控
3. **增量更新**：只处理价格有变化的交易对，减少计算量

### 4.2 功能扩展

1. **多时间窗口监控**：同时监控5分钟、15分钟、30分钟、1小时等多个时间窗口
2. **跌幅监控**：同时监控跌幅超过阈值的情况
3. **价格趋势分析**：使用移动平均线等技术指标
4. **Web界面**：使用Flask/FastAPI创建Web界面查看监控状态

### 4.3 错误处理

1. **API限流处理**：检测429错误，自动降频或等待
2. **网络异常**：自动重试机制，指数退避
3. **数据异常**：过滤异常价格（如价格为0或负数）

## 五、部署建议

### 5.1 运行环境

- Python 3.7+
- 稳定的网络连接
- 建议使用VPS或云服务器，确保24小时运行

### 5.2 依赖安装

```bash
pip install requests flask
```

**注意**：
- `smtplib` 和 `email` 是Python标准库，无需额外安装
- 如果只需要监控功能，可以不安装 `flask`（Web界面需要）

### 5.3 运行方式

**方式1：仅监控模式（无Web界面）**
```bash
# 直接运行
python binance_monitor.py

# 后台运行（Linux）
nohup python binance_monitor.py > monitor.log 2>&1 &
```

**方式2：监控 + Web界面模式**
```bash
# 直接运行（包含Web界面）
python web_app.py

# 后台运行（Linux）
nohup python web_app.py > web_monitor.log 2>&1 &

# 访问Web界面
# 浏览器打开: http://127.0.0.1:5000
```

**方式3：使用systemd服务（Linux）**
```bash
# 创建服务文件 /etc/systemd/system/binance-monitor.service
# 配置服务后使用 systemctl 管理
```

## 六、注意事项

1. **API限制**：虽然10秒间隔很安全，但仍需注意币安的API限制变化
2. **数据准确性**：使用REST API获取的价格可能有轻微延迟，如需更精确可使用WebSocket
3. **提醒方式**：已实现邮件提醒功能，使用新浪邮箱SMTP服务发送提醒邮件
4. **邮件配置**：确保新浪邮箱已开启SMTP服务并获取授权码，授权码需妥善保管
4. **资源消耗**：长时间运行需注意内存和CPU使用情况

## 七、总结

您的方案**完全可行**，实现简单高效，能够满足所有需求：
- ✅ 每10秒获取一次价格（延迟<30秒）
- ✅ 监控1800秒内涨幅超过30%的币种
- ✅ 自动提醒功能（控制台 + 邮件）
- ✅ Web界面实时查看（币种名称、价格、30分钟涨跌幅）
- ✅ 资源占用小，易于维护

建议按照上述方案实现，如有特殊需求可以在此基础上扩展。

