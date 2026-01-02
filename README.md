# 币安USDT现货价格监控系统

这是一个基于币安API的USDT现货价格监控系统，可以实时监控所有USDT交易对的价格变化，并在30分钟内涨幅超过30%时发送提醒。

## 功能特性

- ✅ **实时价格监控**：每10秒获取一次所有USDT交易对的最新价格
- ✅ **涨跌幅计算**：计算每个交易对在30分钟（1800秒）内的涨跌幅
- ✅ **自动提醒**：当涨幅超过30%时，自动发送邮件和Telegram提醒
- ✅ **冷却机制**：每个交易对触发提醒后，6小时内不再重复提醒
- ✅ **Web界面**：美观的Web界面实时查看所有币种价格和涨跌幅
- ✅ **智能更新**：Web界面采用增量更新，无页面刷新，体验流畅
- ✅ **配置文件管理**：使用YAML配置文件管理所有设置，安全便捷

## 项目结构

```
binance_spot/
├── binance_monitor.py    # 主监控程序（命令行版本）
├── web_app.py            # Web界面应用
├── config.py             # 配置管理模块
├── config.yaml           # 配置文件（包含敏感信息，不提交到Git）
├── config.example.yaml   # 配置文件模板
├── templates/
│   └── index.html        # 前端页面
├── requirements.txt      # 依赖列表
├── .gitignore           # Git忽略文件
├── README.md            # 使用说明
└── binance.md           # 详细方案文档
```

## 安装依赖

```bash
pip install -r requirements.txt
```

## 配置说明

### 1. 复制配置文件模板

```bash
# 复制配置文件模板
cp config.example.yaml config.yaml
```

### 2. 编辑配置文件

编辑 `config.yaml`，填入你的配置信息：

```yaml
# 监控配置
monitor:
  update_interval: 10        # 更新间隔（秒）
  time_window: 1800          # 时间窗口（秒），30分钟
  alert_threshold: 30.0      # 涨幅阈值（%）
  alert_cooldown: 21600      # 冷却时间（秒），6小时

# 邮件配置
email:
  enabled: true              # 是否启用邮件提醒
  smtp_server: smtp.sina.com
  smtp_port: 587
  sender_email: your_email@sina.com
  sender_password: your_password  # 邮箱授权码
  receiver_email: receiver@example.com

# Telegram配置
telegram:
  enabled: true              # 是否启用Telegram提醒
  bot_token: "your_bot_token"
  chat_id: "your_chat_id"
```

### 3. 获取Telegram Bot Token和Chat ID

**获取Bot Token：**
1. 在Telegram搜索 `@BotFather`
2. 发送 `/newbot` 创建新机器人
3. 按提示设置机器人名称和用户名
4. 获取Bot Token

**获取Chat ID：**
1. 在Telegram搜索 `@userinfobot`
2. 发送 `/start`
3. 获取你的Chat ID（一串数字）

### 4. 安全提示

⚠️ **重要**：`config.yaml` 文件包含敏感信息，已添加到 `.gitignore`，不会提交到Git仓库。

在生产环境部署时，建议设置文件权限：
```bash
chmod 600 config.yaml  # 仅所有者可读写
```

## 使用方式

### 方式1：仅监控模式（命令行）

运行监控程序，当检测到涨幅超过30%时会在控制台输出并发送邮件：

```bash
python binance_monitor.py
```

**功能**：
- 控制台输出监控日志
- 检测到涨幅>30%时发送邮件和Telegram提醒
- 支持Ctrl+C优雅退出

### 方式2：监控 + Web界面模式

运行Web应用，可以通过浏览器访问监控界面：

```bash
python web_app.py
```

然后在浏览器中访问：
- 本地访问：`http://127.0.0.1:5000`
- 局域网访问：`http://[你的IP]:5000`

**功能**：
- Web界面实时显示所有币种价格
- 按30分钟涨跌幅排序
- 显示统计信息（监控币种数、涨幅>30%数量等）
- 价格变化高亮提示
- 智能增量更新，无页面刷新

## 配置说明

### 邮件配置

在 `binance_monitor.py` 中可以配置邮件参数：

```python
self.smtp_server = "smtp.sina.com"        # SMTP服务器
self.smtp_port = 587                       # SMTP端口（TLS）
self.sender_email = "wwyin24@sina.com"    # 发送邮箱
self.sender_password = "授权码"            # 邮箱授权码
self.receiver_email = "接收邮箱"           # 接收邮箱
```

### 监控参数

可以根据需要调整以下参数：

```python
self.update_interval = 10      # 更新间隔（秒）
self.time_window = 1800        # 时间窗口（秒），30分钟
self.alert_threshold = 30.0    # 涨幅阈值（%）
self.alert_cooldown = 21600    # 冷却时间（秒），6小时
```

## 技术实现

### API接口

- **获取交易对列表**：`GET https://api.binance.com/api/v3/exchangeInfo`
- **获取所有价格**：`GET https://api.binance.com/api/v3/ticker/price`

### 核心算法

1. 使用 `collections.deque` 存储价格历史（自动限制长度）
2. 每10秒获取一次价格并记录
3. 计算当前价格与1800秒前价格的涨跌幅
4. 当涨跌幅>30%且冷却时间已过时触发提醒

### 数据结构

```python
price_history = {
    'BTCUSDT': deque([
        {'timestamp': 1234567890.0, 'price': 50000.0},
        ...
    ], maxlen=180),  # 最多存储180条记录
    ...
}
```

## 注意事项

1. **API限制**：币安API每分钟最多1200次请求，当前实现每10秒1次，远低于限制
2. **网络要求**：需要稳定的网络连接访问币安API
3. **邮件服务**：确保邮箱已开启SMTP服务并获取授权码
4. **首次运行**：程序启动后需要等待至少30分钟才能开始检测涨跌幅（需要足够的历史数据）

## 部署建议

### 本地运行

直接运行脚本即可：

```bash
# 监控模式
python binance_monitor.py

# Web界面模式
python web_app.py
```

### Linux后台运行

```bash
# 监控模式
nohup python binance_monitor.py > monitor.log 2>&1 &

# Web界面模式
nohup python web_app.py > web_monitor.log 2>&1 &
```

### 使用systemd（Linux）

创建服务文件 `/etc/systemd/system/binance-monitor.service`：

```ini
[Unit]
Description=Binance Price Monitor
After=network.target

[Service]
Type=simple
User=your_user
WorkingDirectory=/path/to/binance_spot
ExecStart=/usr/bin/python3 /path/to/binance_spot/binance_monitor.py
Restart=always

[Install]
WantedBy=multi-user.target
```

然后启动服务：

```bash
sudo systemctl enable binance-monitor
sudo systemctl start binance-monitor
sudo systemctl status binance-monitor
```

## 常见问题

**Q: 为什么没有收到邮件提醒？**
A: 请检查邮箱配置是否正确，特别是授权码是否正确。建议先在命令行模式下测试。

**Q: Web界面显示"暂无数据"？**
A: 程序启动后需要等待一段时间才能获取到足够的数据。首次运行建议等待至少30分钟。

**Q: 如何修改监控的币种？**
A: 程序会自动获取所有USDT交易对，如需过滤可以在代码中修改 `get_usdt_pairs()` 方法。

**Q: 支持监控跌幅吗？**
A: 当前版本只监控涨幅，如需监控跌幅，可以修改 `calculate_change()` 和 `send_alert()` 方法。

## 许可证

本项目仅供学习和研究使用。

## 更新日志

- v1.0.0 (2024-01-01)
  - 初始版本发布
  - 实现价格监控和邮件提醒功能
  - 实现Web界面实时显示

