import requests
import time
import smtplib
from collections import deque
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, List
import logging
from config import get_config

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)


class BinancePriceMonitor:
    def __init__(self, config_file: str = 'config.yaml'):
        # 加载配置
        self.config = get_config(config_file)
        
        self.api_base = "https://api.binance.com/api/v3"
        self.price_history: Dict[str, deque] = {}
        self.alerted_pairs: Dict[str, float] = {}  # {symbol: last_alert_time}
        
        # 从配置读取监控参数
        monitor_config = self.config.get_monitor_config()
        self.update_interval = monitor_config.get('update_interval', 10)
        self.time_window = monitor_config.get('time_window', 1800)
        self.alert_threshold = monitor_config.get('alert_threshold', 30.0)
        self.alert_cooldown = monitor_config.get('alert_cooldown', 21600)
        
        self.usdt_pairs = []
        
        # 从配置读取邮件参数
        email_config = self.config.get_email_config()
        self.email_enabled = email_config.get('enabled', False)
        self.smtp_server = email_config.get('smtp_server', '')
        self.smtp_port = email_config.get('smtp_port', 587)
        self.sender_email = email_config.get('sender_email', '')
        self.sender_password = email_config.get('sender_password', '')
        self.receiver_email = email_config.get('receiver_email', '')
        
        # 从配置读取Telegram参数
        telegram_config = self.config.get_telegram_config()
        self.telegram_enabled = telegram_config.get('enabled', False)
        self.telegram_bot_token = telegram_config.get('bot_token', '')
        chat_id = telegram_config.get('chat_id', '')
        # 确保chat_id是字符串或整数（Telegram API都支持）
        self.telegram_chat_id = int(chat_id) if str(chat_id).isdigit() else str(chat_id)
        self.telegram_api_url = f"https://api.telegram.org/bot{self.telegram_bot_token}" if self.telegram_bot_token else None
        
        # 请求配置
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        
    def get_usdt_pairs(self) -> List[str]:
        """获取所有USDT交易对"""
        try:
            url = f"{self.api_base}/exchangeInfo"
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            pairs = [
                s['symbol'] 
                for s in data['symbols'] 
                if s['quoteAsset'] == 'USDT' and s['status'] == 'TRADING'
            ]
            logger.info(f"成功获取 {len(pairs)} 个USDT交易对")
            return pairs
        except requests.exceptions.RequestException as e:
            logger.error(f"获取交易对列表失败: {e}")
            raise
        except KeyError as e:
            logger.error(f"解析API响应失败: {e}")
            raise
    
    def get_all_prices(self) -> Dict[str, float]:
        """获取所有交易对的最新价格"""
        try:
            url = f"{self.api_base}/ticker/price"
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            prices = {}
            for item in data:
                try:
                    symbol = item['symbol']
                    price = float(item['price'])
                    if price > 0:  # 过滤异常价格
                        prices[symbol] = price
                except (KeyError, ValueError) as e:
                    logger.warning(f"解析价格数据失败 {item}: {e}")
                    continue
            
            logger.debug(f"成功获取 {len(prices)} 个交易对价格")
            return prices
        except requests.exceptions.RequestException as e:
            logger.error(f"获取价格数据失败: {e}")
            raise
    
    def record_price(self, symbol: str, price: float):
        """记录价格到历史"""
        if symbol not in self.price_history:
            # 最大存储180条记录（1800秒 / 10秒）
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
        target_time = current['timestamp'] - self.time_window
        
        # 查找1800秒前的价格
        old_price = None
        for record in history:
            if record['timestamp'] <= target_time:
                old_price = record['price']
            else:
                break
        
        if old_price is None:
            # 数据不足1800秒，使用最早的数据（如果可用）
            if len(history) > 0:
                old_price = history[0]['price']
            else:
                return 0.0
        
        if old_price == 0:
            return 0.0
        
        current_price = current['price']
        change = (current_price - old_price) / old_price * 100
        return change
    
    def should_alert(self, symbol: str) -> bool:
        """判断是否应该提醒（考虑冷却时间）"""
        if symbol not in self.alerted_pairs:
            return True
        
        last_alert_time = self.alerted_pairs[symbol]
        elapsed = time.time() - last_alert_time
        if elapsed > self.alert_cooldown:
            # 冷却时间已过，清除记录
            del self.alerted_pairs[symbol]
            return True
        
        return False
    
    def send_email(self, subject: str, body: str):
        """发送邮件"""
        if not self.email_enabled:
            return False
            
        try:
            # 创建邮件对象
            msg = MIMEMultipart()
            msg['From'] = self.sender_email
            msg['To'] = self.receiver_email
            msg['Subject'] = subject
            
            # 添加邮件正文
            msg.attach(MIMEText(body, 'plain', 'utf-8'))
            
            # 连接SMTP服务器并发送（先尝试TLS）
            try:
                server = smtplib.SMTP(self.smtp_server, self.smtp_port)
                server.starttls()  # 启用TLS加密
                server.login(self.sender_email, self.sender_password)
                server.send_message(msg)
                server.quit()
                logger.info(f"邮件发送成功（TLS）: {subject}")
                return True
            except Exception as e1:
                logger.warning(f"TLS方式发送失败，尝试SSL: {e1}")
                # 如果587端口失败，尝试使用465端口（SSL）
                server = smtplib.SMTP_SSL(self.smtp_server, 465)
                server.login(self.sender_email, self.sender_password)
                server.send_message(msg)
                server.quit()
                logger.info(f"邮件发送成功（SSL）: {subject}")
                return True
                
        except Exception as e:
            logger.error(f"邮件发送失败: {e}")
            return False
    
    def send_telegram(self, message: str):
        """发送Telegram消息"""
        if not self.telegram_enabled or not self.telegram_api_url:
            return False
        
        try:
            url = f"{self.telegram_api_url}/sendMessage"
            data = {
                'chat_id': self.telegram_chat_id,
                'text': message,
                'parse_mode': 'HTML'
            }
            response = self.session.post(url, json=data, timeout=10)
            response.raise_for_status()
            result = response.json()
            
            if result.get('ok'):
                logger.info(f"Telegram消息发送成功")
                return True
            else:
                logger.error(f"Telegram发送失败: {result.get('description', '未知错误')}")
                return False
                
        except Exception as e:
            logger.error(f"Telegram消息发送失败: {e}")
            return False
    
    def send_alert(self, symbol: str, change: float):
        """发送提醒（控制台 + 邮件 + Telegram）"""
        # 控制台输出
        alert_msg = f"[ALERT] {symbol} 在30分钟内涨幅 {change:.2f}%"
        logger.warning(alert_msg)
        print(f"\n{'='*60}")
        print(f"🚨 价格提醒 🚨")
        print(f"交易对: {symbol}")
        print(f"涨幅: {change:.2f}%")
        print(f"时间窗口: 30分钟（1800秒）")
        print(f"提醒时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*60}\n")
        
        # 准备提醒内容
        alert_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # 发送邮件
        subject = f"币安价格提醒 - {symbol} 涨幅超过30%"
        body = f"""币安现货价格监控提醒

交易对: {symbol}
涨幅: {change:.2f}%
时间窗口: 30分钟（1800秒）
提醒时间: {alert_time}

请及时关注市场变化！
        """
        self.send_email(subject, body)
        
        # 发送Telegram消息
        telegram_message = f"""🚨 <b>币安价格提醒</b> 🚨

<b>交易对:</b> {symbol}
<b>涨幅:</b> {change:.2f}%
<b>时间窗口:</b> 30分钟（1800秒）
<b>提醒时间:</b> {alert_time}

请及时关注市场变化！"""
        self.send_telegram(telegram_message)
        
        # 记录提醒时间
        self.alerted_pairs[symbol] = time.time()
    
    def monitor_loop(self):
        """主监控循环"""
        logger.info("="*60)
        logger.info("币安USDT现货价格监控程序启动")
        logger.info("="*60)
        
        print("\n正在获取USDT交易对列表...")
        try:
            self.usdt_pairs = self.get_usdt_pairs()
            print(f"✅ 找到 {len(self.usdt_pairs)} 个USDT交易对\n")
        except Exception as e:
            logger.error(f"初始化失败: {e}")
            print(f"❌ 初始化失败: {e}")
            return
        
        print("开始监控价格变化...")
        print(f"监控配置:")
        print(f"  - 更新间隔: {self.update_interval}秒")
        print(f"  - 时间窗口: {self.time_window}秒（30分钟）")
        print(f"  - 涨幅阈值: {self.alert_threshold}%")
        print(f"  - 冷却时间: {self.alert_cooldown}秒（6小时）")
        print(f"  - 邮件提醒: {'已启用' if self.email_enabled else '已禁用'}")
        print(f"  - Telegram提醒: {'已启用' if self.telegram_enabled else '已禁用'}")
        print("\n监控中，按 Ctrl+C 停止...\n")
        
        cycle_count = 0
        while True:
            try:
                cycle_count += 1
                cycle_start = time.time()
                
                # 获取所有价格
                prices = self.get_all_prices()
                
                # 统计信息
                alerted_count = 0
                checked_count = 0
                
                # 只处理USDT交易对
                for symbol in self.usdt_pairs:
                    if symbol not in prices:
                        continue
                    
                    price = prices[symbol]
                    self.record_price(symbol, price)
                    
                    # 计算涨跌幅
                    change = self.calculate_change(symbol)
                    checked_count += 1
                    
                    # 检查是否需要提醒
                    if change > self.alert_threshold and self.should_alert(symbol):
                        self.send_alert(symbol, change)
                        alerted_count += 1
                
                # 每10次循环输出一次统计信息
                if cycle_count % 10 == 0:
                    elapsed = time.time() - cycle_start
                    logger.info(f"第 {cycle_count} 次检查完成 | "
                              f"检查交易对: {checked_count} | "
                              f"触发提醒: {alerted_count} | "
                              f"耗时: {elapsed:.2f}秒")
                
                # 计算剩余等待时间
                elapsed = time.time() - cycle_start
                sleep_time = max(0, self.update_interval - elapsed)
                time.sleep(sleep_time)
                
            except KeyboardInterrupt:
                logger.info("\n收到停止信号，正在退出...")
                print("\n\n程序已停止")
                break
            except Exception as e:
                logger.error(f"监控循环错误: {e}", exc_info=True)
                print(f"⚠️ 错误: {e}")
                time.sleep(self.update_interval)  # 出错后等待再重试


if __name__ == "__main__":
    monitor = BinancePriceMonitor()
    try:
        monitor.monitor_loop()
    except Exception as e:
        logger.error(f"程序异常退出: {e}", exc_info=True)
        print(f"❌ 程序异常: {e}")

