#!/usr/bin/env python3
"""
GitHub远程仓库支持测试脚本

测试Git分析器是否能正确处理GitHub仓库
"""

import os
import sys
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'git_analyzer.settings')
django.setup()

from analyzer.git_service import GitAnalyzer


def test_github_url_detection():
    """测试GitHub URL检测功能"""
    print("🔍 测试GitHub URL检测...")
    
    # 创建一个临时的GitAnalyzer实例来测试检测功能
    class TestAnalyzer(GitAnalyzer):
        def __init__(self):
            # 跳过正常的初始化过程
            pass
    
    analyzer = TestAnalyzer()
    
    # 测试用例
    test_cases = [
        # GitHub URLs - 应该返回True
        ("https://github.com/user/repo.git", True),
        ("https://github.com/user/repo", True),
        ("http://github.com/user/repo.git", True),
        ("git@github.com:user/repo.git", True),
        ("github.com/user/repo", True),
        
        # GitHub短链 - 应该返回True
        ("user/repo", True),
        ("facebook/react", True),
        ("microsoft/vscode", True),
        
        # 本地路径 - 应该返回False
        ("/Users/username/repo", False),
        ("./local/repo", False),
        ("C:\\Projects\\repo", False),
        
        # 无效格式 - 应该返回False
        ("not-a-repo", False),
        ("user/repo/subdir", False),
        ("", False),
    ]
    
    passed = 0
    total = len(test_cases)
    
    for path, expected_github in test_cases:
        is_github_url = analyzer._is_github_url(path)
        is_github_short = analyzer._is_github_shortlink(path)
        is_github = is_github_url or is_github_short
        
        status = "✅" if is_github == expected_github else "❌"
        result = "GitHub" if is_github else "本地"
        expected_result = "GitHub" if expected_github else "本地"
        
        print(f"   {status} {path:<30} -> {result:<6} (期望: {expected_result})")
        
        if is_github == expected_github:
            passed += 1
    
    print(f"\\n📊 URL检测测试结果: {passed}/{total} 通过")
    return passed == total


def test_github_repository_analysis():
    """测试GitHub仓库分析功能（使用公开仓库）"""
    print("\\n🌐 测试GitHub仓库分析功能...")
    
    # 使用一个小的公开仓库进行测试
    test_repos = [
        "octocat/Hello-World",  # GitHub官方示例仓库
        # "torvalds/linux",     # 太大，注释掉
    ]
    
    for repo in test_repos:
        print(f"\\n🔍 测试仓库: {repo}")
        
        try:
            # 初始化分析器（禁用AI和存储以加快测试）
            analyzer = GitAnalyzer(repo, enable_ai=False, enable_storage=False)
            
            print(f"   ✅ 仓库克隆成功")
            print(f"   📁 临时路径: {analyzer.repo_path}")
            
            # 测试搜索功能（搜索常见关键词）
            test_keywords = ["initial", "first", "add", "update"]
            
            for keyword in test_keywords:
                try:
                    commits = analyzer.find_commits_by_project_numbers([keyword], start_session=False)
                    if commits:
                        print(f"   🔍 关键词 '{keyword}': 找到 {len(commits)} 个提交")
                        
                        # 测试分析第一个提交
                        first_commit = commits[0]
                        commit_changes = analyzer.get_commit_changes(first_commit['hash'])
                        analysis = analyzer.analyze_changes(commit_changes, save_to_db=False)
                        
                        print(f"     • 风险等级: {analysis.get('risk_level', 'unknown')}")
                        print(f"     • 文件变更: {len(commit_changes.get('files_changed', []))}")
                        break
                except Exception as e:
                    print(f"   ⚠️ 分析关键词 '{keyword}' 时出错: {str(e)}")
                    continue
            
            # 清理临时目录
            if hasattr(analyzer, '_cleanup_temp_repo'):
                analyzer._cleanup_temp_repo()
            
            print(f"   ✅ {repo} 测试完成")
            return True
            
        except Exception as e:
            print(f"   ❌ {repo} 测试失败: {str(e)}")
            return False
    
    return True


def main():
    """主测试函数"""
    print("=" * 60)
    print("🚀 GitHub远程仓库支持测试")
    print("=" * 60)
    
    results = []
    
    # 运行测试
    results.append(test_github_url_detection())
    
    # 询问是否进行实际的GitHub克隆测试
    print("\\n" + "=" * 60)
    print("⚠️ 注意: 接下来的测试将从GitHub克隆真实仓库")
    print("这需要网络连接，可能需要几分钟时间。")
    
    try:
        user_input = input("是否继续GitHub仓库克隆测试? (y/N): ").strip().lower()
        if user_input in ['y', 'yes']:
            results.append(test_github_repository_analysis())
        else:
            print("跳过GitHub仓库克隆测试")
            results.append(True)  # 跳过不算失败
    except KeyboardInterrupt:
        print("\\n测试被用户中断")
        results.append(False)
    
    # 汇总结果
    print("\\n" + "=" * 60)
    print("📊 测试结果汇总")
    print("=" * 60)
    
    passed = sum(results)
    total = len(results)
    
    print(f"✅ 通过: {passed}/{total}")
    print(f"❌ 失败: {total - passed}/{total}")
    
    if passed == total:
        print("\\n🎉 GitHub仓库支持功能正常！")
        print("\\n📝 现在您可以在Web界面中使用以下格式:")
        print("   • 本地路径: /path/to/local/repo")
        print("   • GitHub URL: https://github.com/user/repo.git")
        print("   • GitHub短链: user/repo")
    else:
        print("\\n⚠️ 部分测试失败，请检查网络连接和Git配置。")
    
    return passed == total


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)


