# Telegram通知设置指南

## 功能说明

币安价格监控系统支持通过Telegram Bot发送价格提醒消息。当检测到涨幅超过30%时，会自动发送Telegram消息通知。

## 设置步骤

### 1. 创建Telegram Bot

1. 打开Telegram，搜索 `@BotFather`
2. 发送 `/newbot` 命令
3. 按提示设置Bot名称和用户名（必须以`bot`结尾，例如：`price_monitor_bot`）
4. 创建成功后，BotFather会发送Bot Token，格式类似：
   ```
   123456789:ABCdefGHIjklMNOpqrsTUVwxyz
   ```
   ⚠️ **重要**：请妥善保管Bot Token，不要泄露

### 2. 获取你的Chat ID

**方法1：使用 @userinfobot（推荐）**
1. 在Telegram搜索 `@userinfobot`
2. 发送 `/start`
3. Bot会返回你的信息，其中的 `Id` 就是你的Chat ID（一串数字）

**方法2：向你的Bot发送消息后获取**
1. 找到你创建的Bot（使用你设置的用户名）
2. 向Bot发送任意消息（如 `/start` 或 `hello`）
3. 访问：`https://api.telegram.org/bot<你的Bot Token>/getUpdates`
4. 在返回的JSON中找到 `"chat":{"id":` 后面的数字，就是你的Chat ID

### 3. 配置系统

编辑 `config.yaml` 文件：

```yaml
telegram:
  enabled: true
  bot_token: "你的Bot Token"
  chat_id: "你的Chat ID"  # 可以使用字符串或数字
```

### 4. 重要提醒 ⚠️

**必须先向Bot发送消息！**

在Bot能够向你发送消息之前，你必须先向Bot发送至少一条消息（例如 `/start`）。这是Telegram Bot API的要求。

**操作步骤：**
1. 在Telegram中找到你的Bot
2. 点击"开始"或发送 `/start` 或任意消息
3. 然后才能接收Bot发送的消息

### 5. 测试配置

运行测试脚本验证配置是否正确：

```bash
python test_telegram.py
```

如果测试成功，你会收到一条测试消息。如果失败，请检查：
- Bot Token是否正确
- Chat ID是否正确
- 是否已经向Bot发送过消息
- 网络是否能访问 `api.telegram.org`

## 消息格式

当检测到涨幅超过30%时，你会收到如下格式的Telegram消息：

```
🚨 币安价格提醒 🚨

交易对: BTCUSDT
涨幅: 35.50%
时间窗口: 30分钟（1800秒）
提醒时间: 2024-01-01 12:30:45

请及时关注市场变化！
```

## 故障排查

### 错误：chat not found
**原因**：尚未向Bot发送消息
**解决**：先向Bot发送任意消息，然后再测试

### 错误：Unauthorized
**原因**：Bot Token错误或无效
**解决**：检查Bot Token是否正确，必要时重新创建Bot

### 无法发送消息
**原因**：网络问题或Bot被禁用
**解决**：
1. 检查网络连接
2. 确认能访问 `api.telegram.org`
3. 检查Bot是否被禁用

## 安全建议

1. **不要将Bot Token提交到公开仓库**
   - `config.yaml` 已添加到 `.gitignore`
   - 使用 `config.example.yaml` 作为模板

2. **定期更换Token**
   - 如果Token泄露，可以通过BotFather重新生成

3. **限制Bot权限**
   - 只允许Bot向特定用户发送消息

## 相关文件

- `config.yaml` - 配置文件（包含敏感信息，不要提交到Git）
- `config.example.yaml` - 配置模板
- `test_telegram.py` - 测试脚本

