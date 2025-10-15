#!/usr/bin/env python3
"""
AI模型切换工具

快速切换Git分析器使用的AI模型
"""

import os
import sys

# 支持的模型列表
SUPPORTED_MODELS = {
    '1': ('gpt-3.5-turbo', 'GPT-3.5 Turbo - 快速、经济（推荐）'),
    '2': ('gpt-4', 'GPT-4 - 更智能，但较慢较贵'),
    '3': ('gpt-4-turbo-preview', 'GPT-4 Turbo - GPT-4的快速版本'),
    '4': ('gpt-3.5-turbo-16k', 'GPT-3.5 Turbo 16K - 支持更长上下文'),
    '5': ('gpt-4-1106-preview', 'GPT-4 1106 - 最新版本'),
}

def read_env_file():
    """读取现有的.env文件"""
    env_path = '.env'
    env_vars = {}
    
    if os.path.exists(env_path):
        with open(env_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    env_vars[key] = value
    
    return env_vars

def write_env_file(env_vars):
    """写入.env文件"""
    env_path = '.env'
    
    # 如果.env不存在，从示例文件复制
    if not os.path.exists(env_path):
        if os.path.exists('env_example.txt'):
            with open('env_example.txt', 'r', encoding='utf-8') as f:
                content = f.read()
            with open(env_path, 'w', encoding='utf-8') as f:
                f.write(content)
            print("📄 已从 env_example.txt 创建 .env 文件")
    
    # 读取现有内容
    lines = []
    if os.path.exists(env_path):
        with open(env_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
    
    # 更新环境变量
    updated = False
    for i, line in enumerate(lines):
        if line.strip().startswith('OPENAI_MODEL='):
            lines[i] = f"OPENAI_MODEL={env_vars['OPENAI_MODEL']}\\n"
            updated = True
            break
    
    # 如果没找到OPENAI_MODEL行，添加一个
    if not updated:
        # 找到OpenAI配置段落
        insert_index = len(lines)
        for i, line in enumerate(lines):
            if 'OPENAI_API_KEY' in line:
                insert_index = i + 1
                break
        lines.insert(insert_index, f"OPENAI_MODEL={env_vars['OPENAI_MODEL']}\\n")
    
    # 写入文件
    with open(env_path, 'w', encoding='utf-8') as f:
        f.writelines(lines)

def get_current_model():
    """获取当前使用的模型"""
    env_vars = read_env_file()
    return env_vars.get('OPENAI_MODEL', 'gpt-3.5-turbo')

def main():
    print("🤖 Git分析器 - AI模型切换工具")
    print("=" * 50)
    
    # 显示当前模型
    current_model = get_current_model()
    print(f"📍 当前模型: {current_model}")
    print()
    
    # 显示可用模型
    print("📋 可用模型:")
    for key, (model, description) in SUPPORTED_MODELS.items():
        marker = "👉" if model == current_model else "  "
        print(f"{marker} {key}. {description}")
    print()
    
    # 用户选择
    try:
        choice = input("请选择要切换的模型 (1-5, 或按Enter保持当前): ").strip()
        
        if not choice:
            print("💡 保持当前模型不变")
            return
        
        if choice not in SUPPORTED_MODELS:
            print("❌ 无效选择")
            return
        
        new_model, description = SUPPORTED_MODELS[choice]
        
        # 确认切换
        print(f"\\n🔄 准备切换到: {description}")
        confirm = input("确认切换? (y/N): ").strip().lower()
        
        if confirm in ['y', 'yes']:
            # 更新环境变量
            env_vars = read_env_file()
            env_vars['OPENAI_MODEL'] = new_model
            write_env_file(env_vars)
            
            print(f"✅ 模型已切换为: {new_model}")
            print("\\n📝 注意事项:")
            print("   1. 请重启Django服务器使配置生效")
            print("   2. 确保您的OpenAI API密钥支持所选模型")
            print("   3. 不同模型的费用和速度不同，请根据需要选择")
            
            # 显示重启命令
            print("\\n🚀 重启服务器:")
            print("   python3 manage.py runserver")
        else:
            print("❌ 取消切换")
    
    except KeyboardInterrupt:
        print("\\n\\n👋 退出模型切换工具")
    except Exception as e:
        print(f"❌ 发生错误: {str(e)}")

if __name__ == "__main__":
    main()


