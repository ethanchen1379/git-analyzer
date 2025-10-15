#!/usr/bin/env python3
"""
Git 提交分析工具演示脚本

这个脚本演示如何使用Git分析功能。
你可以通过修改下面的变量来测试不同的仓库和专案号。
"""

import os
import sys
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'git_analyzer.settings')
django.setup()

from analyzer.git_service import GitAnalyzer


def demo_analysis():
    """演示Git分析功能"""
    
    # 配置参数 - 请修改这些值来测试你的仓库
    repo_path = "/path/to/your/git/repository"  # 修改为你的Git仓库路径
    project_numbers = ["PROJ-001", "ISSUE-123"]  # 修改为你要搜索的专案号
    
    print("=== Git 提交分析工具演示 ===\n")
    
    # 检查仓库路径
    if not os.path.exists(repo_path):
        print(f"❌ 错误: 仓库路径不存在: {repo_path}")
        print("请修改 demo.py 文件中的 repo_path 变量")
        return
    
    if not os.path.exists(os.path.join(repo_path, '.git')):
        print(f"❌ 错误: 指定路径不是Git仓库: {repo_path}")
        return
    
    try:
        # 初始化分析器
        analyzer = GitAnalyzer(repo_path)
        
        print(f"🔍 正在分析仓库: {repo_path}")
        print(f"🔍 搜索专案号: {', '.join(project_numbers)}\n")
        
        # 查找提交
        commits = analyzer.find_commits_by_project_numbers(project_numbers)
        
        if not commits:
            print("⚠️  未找到包含指定专案号的提交记录")
            print("请尝试以下操作：")
            print("1. 检查专案号是否正确")
            print("2. 确认Git仓库中存在包含这些专案号的提交消息")
            return
        
        print(f"✅ 找到 {len(commits)} 个相关提交:\n")
        
        # 分析每个提交
        for i, commit in enumerate(commits, 1):
            print(f"📋 提交 #{i}:")
            print(f"   哈希: {commit['hash']}")
            print(f"   消息: {commit['message']}")
            print(f"   作者: {commit['author']}")
            print(f"   日期: {commit['date']}")
            print(f"   专案号: {commit['project_number']}")
            
            try:
                # 获取详细变更
                changes = analyzer.get_commit_changes(commit['hash'])
                analysis = analyzer.analyze_changes(changes)
                
                print(f"   📊 文件统计:")
                stats = analysis['file_stats']
                print(f"      新增: {stats['added']}, 修改: {stats['modified']}, 删除: {stats['deleted']}, 重命名: {stats['renamed']}")
                
                print(f"   ⚠️  风险等级: {analysis['risk_level']}")
                print(f"   🎯 影响组件: {', '.join(analysis['affected_components'])}")
                
                print(f"   📝 变更摘要:")
                for change in analysis['change_summary'][:5]:  # 只显示前5个
                    print(f"      - {change}")
                if len(analysis['change_summary']) > 5:
                    print(f"      ... 还有 {len(analysis['change_summary']) - 5} 个变更")
                
                print(f"   🧪 建议测试:")
                for test in analysis['testing_scope'][:5]:  # 只显示前5个
                    print(f"      - {test}")
                if len(analysis['testing_scope']) > 5:
                    print(f"      ... 还有 {len(analysis['testing_scope']) - 5} 个测试项")
                
            except Exception as e:
                print(f"   ❌ 分析失败: {str(e)}")
            
            print("-" * 60)
        
        print(f"\n🎉 分析完成! 共分析了 {len(commits)} 个提交记录")
        
    except Exception as e:
        print(f"❌ 分析过程中出错: {str(e)}")


if __name__ == "__main__":
    print("如果要修改测试参数，请编辑此文件中的 repo_path 和 project_numbers 变量\n")
    demo_analysis()
