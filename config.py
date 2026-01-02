"""
配置管理模块
负责读取和管理YAML配置文件
"""
import yaml
import os
from pathlib import Path
from typing import Dict, Any, Optional


class Config:
    """配置管理类"""
    
    def __init__(self, config_file: str = 'config.yaml'):
        """
        初始化配置管理器
        
        Args:
            config_file: 配置文件路径，默认为 config.yaml
        """
        self.config_path = Path(config_file)
        self.config = self.load_config()
    
    def load_config(self) -> Dict[str, Any]:
        """加载配置文件"""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config = yaml.safe_load(f)
                    print(f"✅ 配置文件加载成功: {self.config_path}")
                    return config
            except yaml.YAMLError as e:
                print(f"⚠️ 配置文件格式错误: {e}，使用默认配置")
                return self.get_default_config()
            except Exception as e:
                print(f"⚠️ 配置文件加载失败: {e}，使用默认配置")
                return self.get_default_config()
        else:
            print(f"⚠️ 配置文件不存在: {self.config_path}，使用默认配置")
            print(f"💡 提示: 请复制 config.example.yaml 为 config.yaml 并配置")
            return self.get_default_config()
    
    def get_default_config(self) -> Dict[str, Any]:
        """返回默认配置"""
        return {
            'monitor': {
                'update_interval': 10,
                'time_window': 1800,
                'alert_threshold': 30.0,
                'alert_cooldown': 21600
            },
            'email': {
                'enabled': False,
                'smtp_server': '',
                'smtp_port': 587,
                'sender_email': '',
                'sender_password': '',
                'receiver_email': ''
            },
            'telegram': {
                'enabled': False,
                'bot_token': '',
                'chat_id': ''
            }
        }
    
    def get(self, *keys, default: Any = None) -> Any:
        """
        获取配置值，支持嵌套键
        
        Args:
            *keys: 配置键，支持嵌套访问，如 get('monitor', 'update_interval')
            default: 默认值，如果键不存在时返回
        
        Returns:
            配置值
        """
        value = self.config
        try:
            for key in keys:
                value = value[key]
            return value
        except (KeyError, TypeError):
            return default
    
    def get_monitor_config(self) -> Dict[str, Any]:
        """获取监控配置"""
        return self.get('monitor', default={})
    
    def get_email_config(self) -> Dict[str, Any]:
        """获取邮件配置"""
        return self.get('email', default={})
    
    def get_telegram_config(self) -> Dict[str, Any]:
        """获取Telegram配置"""
        return self.get('telegram', default={})


# 全局配置实例
_global_config: Optional[Config] = None


def get_config(config_file: str = 'config.yaml') -> Config:
    """
    获取全局配置实例（单例模式）
    
    Args:
        config_file: 配置文件路径
    
    Returns:
        Config实例
    """
    global _global_config
    if _global_config is None:
        _global_config = Config(config_file)
    return _global_config

