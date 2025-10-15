#!/usr/bin/env python3
"""
Git分析器v2.0功能测试脚本

测试新增的AI分析和存储功能
"""

import os
import sys
import django

# 设置Django环境
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'git_analyzer.settings')
django.setup()

from analyzer.git_service import GitAnalyzer
from config import Config


def test_configuration():
    """测试配置功能"""
    print("🔧 测试配置功能...")
    
    try:
        # 测试配置验证
        errors = Config.validate_config()
        if errors:
            print("   ⚠️ 配置验证发现问题:")
            for key, error in errors.items():
                print(f"     - {key}: {error}")
        else:
            print("   ✅ 配置验证通过")
        
        # 显示当前配置
        print(f"   - AI分析启用: {Config.is_ai_enabled()}")
        print(f"   - AI模型: {Config.get_ai_config().get('OPENAI_MODEL', '未设置')}")
        print(f"   - 存储启用: {Config.get_database_config().get('ENABLE_HISTORY', True)}")
        
        return True
        
    except Exception as e:
        print(f"   ❌ 配置测试失败: {str(e)}")
        return False


def test_basic_analysis():
    """测试基础分析功能"""
    print("\\n📊 测试基础分析功能...")
    
    try:
        # 使用当前项目作为测试仓库
        current_repo = os.getcwd()
        
        # 初始化分析器（禁用AI以测试基础功能）
        analyzer = GitAnalyzer(current_repo, enable_ai=False, enable_storage=True)
        
        # 测试搜索功能（搜索一些常见的关键词）
        test_keywords = ["fix", "add", "update"]
        
        for keyword in test_keywords:
            try:
                commits = analyzer.find_commits_by_project_numbers([keyword], start_session=False)
                print(f"   - 关键词 '{keyword}': 找到 {len(commits)} 个提交")
                
                if commits:
                    # 测试分析第一个提交
                    first_commit = commits[0]
                    commit_changes = analyzer.get_commit_changes(first_commit['hash'])
                    analysis = analyzer.analyze_changes(commit_changes, save_to_db=False)
                    
                    print(f"     * 分析方法: {analysis.get('analysis_method', 'unknown')}")
                    print(f"     * 风险等级: {analysis.get('risk_level', 'unknown')}")
                    print(f"     * 文件变更: {len(commit_changes.get('files_changed', []))}")
                    break
                    
            except Exception as e:
                print(f"   ⚠️ 分析关键词 '{keyword}' 时出错: {str(e)}")
                continue
        
        print("   ✅ 基础分析功能测试完成")
        return True
        
    except Exception as e:
        print(f"   ❌ 基础分析测试失败: {str(e)}")
        return False


def test_database_models():
    """测试数据库模型"""
    print("\\n💾 测试数据库模型...")
    
    try:
        from analyzer.models import ProjectInfo, AnalysisSession, CommitAnalysis
        
        # 测试模型是否正常工作
        project_count = ProjectInfo.objects.count()
        session_count = AnalysisSession.objects.count()
        analysis_count = CommitAnalysis.objects.count()
        
        print(f"   - 项目记录: {project_count}")
        print(f"   - 分析会话: {session_count}")
        print(f"   - 提交分析: {analysis_count}")
        
        print("   ✅ 数据库模型测试完成")
        return True
        
    except Exception as e:
        print(f"   ❌ 数据库模型测试失败: {str(e)}")
        return False


def test_ai_availability():
    """测试AI功能可用性"""
    print("\\n🤖 测试AI功能可用性...")
    
    try:
        if Config.is_ai_enabled():
            from ai_service import AIAnalysisService
            
            # 尝试初始化AI服务
            ai_service = AIAnalysisService()
            print("   ✅ AI服务初始化成功")
            print(f"   - 模型: {ai_service.model}")
            print(f"   - 最大令牌: {ai_service.max_tokens}")
            print("   ⚠️ 注意: 实际AI调用需要有效的API密钥")
        else:
            print("   ℹ️ AI分析未启用（需要配置OPENAI_API_KEY）")
        
        return True
        
    except ImportError:
        print("   ⚠️ AI服务模块未找到")
        return False
    except Exception as e:
        print(f"   ❌ AI功能测试失败: {str(e)}")
        return False


def main():
    """主测试函数"""
    print("=" * 60)
    print("🚀 Git分析器 v2.0 功能测试")
    print("=" * 60)
    
    test_results = []
    
    # 运行所有测试
    test_results.append(test_configuration())
    test_results.append(test_database_models())
    test_results.append(test_basic_analysis())
    test_results.append(test_ai_availability())
    
    # 汇总结果
    print("\\n" + "=" * 60)
    print("📊 测试结果汇总")
    print("=" * 60)
    
    passed = sum(test_results)
    total = len(test_results)
    
    print(f"✅ 通过: {passed}/{total}")
    print(f"❌ 失败: {total - passed}/{total}")
    
    if passed == total:
        print("\\n🎉 所有测试通过！Git分析器v2.0功能正常。")
        print("\\n📝 下一步:")
        print("   1. 配置OpenAI API密钥以启用AI分析")
        print("   2. 启动Django服务器: python3 manage.py runserver")
        print("   3. 访问 http://127.0.0.1:8000 开始使用")
    else:
        print("\\n⚠️ 部分测试失败，请检查配置和依赖。")
    
    return passed == total


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)


