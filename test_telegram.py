#!/usr/bin/env python3
"""
Telegram通知测试脚本
用于测试Telegram Bot是否能正常发送消息
"""
import requests
from config import get_config

def test_telegram():
    """测试Telegram消息发送"""
    print("=" * 60)
    print("Telegram通知测试")
    print("=" * 60)
    
    # 加载配置
    config = get_config('config.yaml')
    telegram_config = config.get_telegram_config()
    
    bot_token = telegram_config.get('bot_token', '')
    chat_id = telegram_config.get('chat_id', '')
    enabled = telegram_config.get('enabled', False)
    
    print(f"\n配置信息:")
    print(f"  - Telegram启用: {enabled}")
    print(f"  - Bot Token: {bot_token[:20]}..." if bot_token else "  - Bot Token: (未配置)")
    print(f"  - Chat ID: {chat_id}")
    
    if not enabled:
        print("\n❌ Telegram未启用，请在config.yaml中设置 enabled: true")
        return False
    
    if not bot_token or not chat_id:
        print("\n❌ Bot Token或Chat ID未配置")
        return False
    
    # 确保chat_id是字符串或数字
    if isinstance(chat_id, str) and chat_id.isdigit():
        chat_id = int(chat_id)
    
    # 测试发送消息
    print("\n正在发送测试消息...")
    print(f"   使用Chat ID: {chat_id} (类型: {type(chat_id).__name__})")
    
    try:
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        
        # 先尝试发送简单的纯文本消息
        test_message = """✅ 测试消息 ✅

这是一条来自币安价格监控系统的测试消息。

如果你收到这条消息，说明Telegram通知配置成功！

配置信息:
• Bot Token: 已配置
• Chat ID: {}
• 状态: 正常

监控系统已就绪，等待价格提醒...
        """.format(chat_id)
        
        # 先尝试纯文本（不使用HTML）
        data = {
            'chat_id': chat_id,
            'text': test_message
        }
        
        print("   尝试1: 发送纯文本消息...")
        
        response = requests.post(url, json=data, timeout=10)
        
        # 获取详细错误信息
        try:
            result = response.json()
        except:
            result = {'error': '无法解析响应', 'status_code': response.status_code}
        
        if response.status_code == 200 and result.get('ok'):
            print("✅ Telegram消息发送成功！")
            print(f"   请检查你的Telegram，应该已经收到测试消息")
            return True
        else:
            print(f"   尝试1失败: {result.get('description', '未知错误')}")
            
            # 如果chat_id是字符串，尝试转换为数字
            if isinstance(chat_id, str):
                print(f"   尝试2: 使用数字格式的Chat ID...")
                try:
                    chat_id_int = int(chat_id)
                    data['chat_id'] = chat_id_int
                    response = requests.post(url, json=data, timeout=10)
                    result = response.json()
                    if response.status_code == 200 and result.get('ok'):
                        print("✅ Telegram消息发送成功！")
                        print(f"   请检查你的Telegram，应该已经收到测试消息")
                        # 更新配置文件中的chat_id为数字
                        print(f"\n💡 提示: Chat ID应该使用数字格式，建议在config.yaml中修改为: {chat_id_int}")
                        return True
                except:
                    pass
            
            print(f"\n❌ Telegram发送失败")
            print(f"   状态码: {response.status_code}")
            print(f"   错误详情: {result}")
            if result.get('description'):
                print(f"\n💡 解决方案:")
                if 'chat not found' in result.get('description', '').lower():
                    print(f"   1. 请先在Telegram中找到你的Bot（用户名在Bot Token中）")
                    print(f"   2. 向Bot发送任意消息（例如: /start 或 hello）")
                    print(f"   3. 然后再运行此测试脚本")
                print(f"   4. 确认Chat ID是否正确（当前: {chat_id}）")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"❌ 网络请求失败: {e}")
        print("   请检查:")
        print("   1. 网络连接是否正常")
        print("   2. Bot Token是否正确")
        print("   3. 是否能访问 api.telegram.org")
        return False
    except Exception as e:
        print(f"❌ 发送失败: {e}")
        return False

if __name__ == "__main__":
    success = test_telegram()
    if success:
        print("\n" + "=" * 60)
        print("✅ 测试完成！Telegram通知功能正常")
        print("=" * 60)
    else:
        print("\n" + "=" * 60)
        print("❌ 测试失败，请检查配置")
        print("=" * 60)
        exit(1)

