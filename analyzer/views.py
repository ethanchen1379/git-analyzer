"""
Django视图模块

处理Web请求并提供Git分析功能的HTTP接口，包括：
- 主页渲染
- Git提交分析API
- 分析历史查询（新增）
"""

from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import json
import os
import time
from .git_service import GitAnalyzer

# 导入配置模块
try:
    from config import Config
except ImportError:
    Config = None
    print("警告: 未找到config.py，将使用默认配置")


def index(request):
    """
    渲染主页面，包含专案号输入表单
    
    参数:
        request: Django HTTP请求对象
        
    返回:
        渲染后的HTML页面响应
    """
    # 获取配置信息传递给前端
    context = {
        'ai_enabled': Config.is_ai_enabled() if Config else False,
        'ai_model': Config.get_ai_config().get('OPENAI_MODEL', '') if Config else '',
    }
    return render(request, 'analyzer/index.html', context)


@csrf_exempt
@require_http_methods(["POST"])
def analyze(request):
    """
    基于专案号分析Git提交记录的API接口
    
    接受POST请求，包含以下参数：
    - project_numbers: 专案号列表
    - git_repo_path: Git仓库路径
    - enable_ai: 是否启用AI分析（可选）
    - project_context: 项目上下文信息（可选，用于AI分析）
    
    返回:
        JSON格式的分析结果，包含提交信息和详细分析
    """
    analysis_start_time = time.time()
    git_analyzer = None
    
    try:
        # 解析请求数据
        data = json.loads(request.body)
        project_numbers = data.get('project_numbers', [])
        git_repo_path = data.get('git_repo_path', '')
        enable_ai = data.get('enable_ai', None)  # None表示使用默认配置
        project_context = data.get('project_context', '')  # 项目上下文信息
        
        # 验证必需参数
        if not project_numbers:
            return JsonResponse({
                'error': '请提供至少一个专案号',
                'error_code': 'MISSING_PROJECT_NUMBERS'
            }, status=400)
        
        if not git_repo_path:
            return JsonResponse({
                'error': '请提供Git仓库路径',
                'error_code': 'MISSING_REPO_PATH'
            }, status=400)
            
        if not os.path.exists(git_repo_path):
            return JsonResponse({
                'error': f'Git仓库路径不存在: {git_repo_path}',
                'error_code': 'INVALID_REPO_PATH'
            }, status=400)
        
        # 验证是否为Git仓库
        if not os.path.exists(os.path.join(git_repo_path, '.git')):
            return JsonResponse({
                'error': f'指定路径不是Git仓库: {git_repo_path}',
                'error_code': 'NOT_GIT_REPO'
            }, status=400)
        
        print(f"🚀 开始分析请求:")
        print(f"   - 仓库路径: {git_repo_path}")
        print(f"   - 专案号: {', '.join(project_numbers)}")
        print(f"   - AI分析: {enable_ai}")
        
        # 初始化Git分析器
        try:
            git_analyzer = GitAnalyzer(
                repo_path=git_repo_path, 
                enable_ai=enable_ai,
                enable_storage=True
            )
        except Exception as e:
            return JsonResponse({
                'error': f'初始化Git分析器失败: {str(e)}',
                'error_code': 'ANALYZER_INIT_FAILED'
            }, status=500)
        
        # 搜索包含专案号的提交
        try:
            commits = git_analyzer.find_commits_by_project_numbers(project_numbers)
        except Exception as e:
            return JsonResponse({
                'error': f'搜索提交记录失败: {str(e)}',
                'error_code': 'COMMIT_SEARCH_FAILED'
            }, status=500)
        
        # 检查是否找到提交
        if not commits:
            # 完成会话（即使没有找到提交）
            if git_analyzer:
                git_analyzer.complete_analysis_session(time.time() - analysis_start_time)
                
            return JsonResponse({
                'message': '未找到包含指定专案号的提交记录',
                'commits': [],
                'detailed_analysis': [],
                'analysis_summary': {
                    'total_commits': 0,
                    'successful_analyses': 0,
                    'failed_analyses': 0,
                    'ai_enabled': git_analyzer.ai_enabled if git_analyzer else False,
                    'duration_seconds': time.time() - analysis_start_time
                }
            })
        
        # 分析每个提交
        detailed_analysis = []
        successful_count = 0
        failed_count = 0
        
        print(f"📊 开始详细分析 {len(commits)} 个提交...")
        
        for i, commit in enumerate(commits, 1):
            print(f"\\n--- 分析提交 {i}/{len(commits)} ---")
            try:
                # 获取提交的详细变更信息
                commit_changes = git_analyzer.get_commit_changes(commit['hash'])
                
                # 使用AI或基础方法进行分析
                analysis = git_analyzer.analyze_changes(
                    commit_changes, 
                    project_context=project_context
                )
                
                detailed_analysis.append({
                    'commit': commit,
                    'changes': commit_changes,
                    'analysis': analysis,
                    'analysis_success': True
                })
                
                successful_count += 1
                
            except Exception as e:
                error_msg = f"分析提交 {commit['hash'][:8]} 时出错: {str(e)}"
                print(f"    ❌ {error_msg}")
                
                detailed_analysis.append({
                    'commit': commit,
                    'error': error_msg,
                    'analysis_success': False
                })
                
                failed_count += 1
        
        # 计算总分析时间
        total_duration = time.time() - analysis_start_time
        
        # 完成分析会话
        if git_analyzer:
            git_analyzer.complete_analysis_session(total_duration)
        
        # 构建响应数据
        response_data = {
            'message': f'分析完成：找到 {len(commits)} 个相关提交',
            'commits': commits,
            'detailed_analysis': detailed_analysis,
            'analysis_summary': {
                'total_commits': len(commits),
                'successful_analyses': successful_count,
                'failed_analyses': failed_count,
                'ai_enabled': git_analyzer.ai_enabled if git_analyzer else False,
                'ai_model': git_analyzer.config.get('OPENAI_MODEL', '') if git_analyzer and git_analyzer.ai_enabled else '',
                'duration_seconds': round(total_duration, 2),
                'repo_path': git_repo_path,
                'project_numbers': project_numbers
            }
        }
        
        print(f"\\n✅ 分析完成:")
        print(f"   - 总提交数: {len(commits)}")
        print(f"   - 成功分析: {successful_count}")
        print(f"   - 失败分析: {failed_count}")
        print(f"   - 总耗时: {total_duration:.2f}秒")
        
        return JsonResponse(response_data)
        
    except json.JSONDecodeError:
        return JsonResponse({
            'error': '无效的JSON数据格式',
            'error_code': 'INVALID_JSON'
        }, status=400)
        
    except Exception as e:
        # 记录详细错误信息
        error_msg = f'服务器内部错误: {str(e)}'
        print(f"❌ {error_msg}")
        
        # 如果有分析器实例，尝试标记会话失败
        if git_analyzer and hasattr(git_analyzer, '_current_session') and git_analyzer._current_session:
            try:
                git_analyzer._current_session.mark_failed(error_msg)
            except:
                pass  # 忽略会话标记失败的错误
        
        return JsonResponse({
            'error': error_msg,
            'error_code': 'INTERNAL_SERVER_ERROR'
        }, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def analysis_history(request):
    """
    获取分析历史记录的API接口
    
    参数:
        - repo_path: Git仓库路径（查询参数）
        - limit: 返回记录数量限制（查询参数，默认10）
        
    返回:
        JSON格式的历史记录列表
    """
    try:
        # 获取查询参数
        repo_path = request.GET.get('repo_path', '')
        limit = int(request.GET.get('limit', 10))
        
        if not repo_path:
            return JsonResponse({
                'error': '请提供Git仓库路径',
                'error_code': 'MISSING_REPO_PATH'
            }, status=400)
            
        if not os.path.exists(repo_path):
            return JsonResponse({
                'error': f'Git仓库路径不存在: {repo_path}',
                'error_code': 'INVALID_REPO_PATH'
            }, status=400)
        
        # 创建分析器实例获取历史记录
        git_analyzer = GitAnalyzer(repo_path, enable_ai=False, enable_storage=True)
        history = git_analyzer.get_analysis_history(limit=limit)
        
        return JsonResponse({
            'history': history,
            'total_records': len(history),
            'repo_path': repo_path
        })
        
    except ValueError:
        return JsonResponse({
            'error': '无效的limit参数，必须为数字',
            'error_code': 'INVALID_LIMIT'
        }, status=400)
        
    except Exception as e:
        return JsonResponse({
            'error': f'获取分析历史失败: {str(e)}',
            'error_code': 'HISTORY_FETCH_FAILED'
        }, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def config_info(request):
    """
    获取系统配置信息的API接口
    
    返回:
        JSON格式的配置信息
    """
    try:
        if Config:
            config_info = {
                'ai_enabled': Config.is_ai_enabled(),
                'ai_model': Config.get_ai_config().get('OPENAI_MODEL', ''),
                'max_commits_per_request': Config.get_analysis_config().get('MAX_COMMITS_PER_REQUEST', 10),
                'storage_enabled': Config.get_database_config().get('ENABLE_HISTORY', True),
                'version': '2.0.0'  # 更新版本号
            }
        else:
            config_info = {
                'ai_enabled': False,
                'ai_model': '',
                'max_commits_per_request': 10,
                'storage_enabled': False,
                'version': '2.0.0'
            }
            
        return JsonResponse(config_info)
        
    except Exception as e:
        return JsonResponse({
            'error': f'获取配置信息失败: {str(e)}',
            'error_code': 'CONFIG_FETCH_FAILED'
        }, status=500)