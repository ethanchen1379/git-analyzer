""" 
Git分析服务模块

提供Git仓库的提交分析功能，包括：
- 根据专案号搜索相关提交
- 获取提交的详细变更信息
- 使用AI进行智能分析（可选）
- 存储分析结果到数据库
"""

import subprocess
import re
import os
import time
import hashlib
from typing import List, Dict, Tuple, Optional
from datetime import datetime
from django.utils import timezone
from django.utils.dateparse import parse_datetime

# 导入配置和AI服务
try:
    from config import Config
    from ai_service import AIAnalysisService
except ImportError:
    Config = None
    AIAnalysisService = None
    print("警告: 未找到config.py或ai_service.py，将使用基础分析模式")

# 导入数据库模型
try:
    from .models import ProjectInfo, AnalysisSession, CommitAnalysis
except ImportError:
    # 在测试或其他环境中可能无法导入Django模型
    ProjectInfo = None
    AnalysisSession = None
    CommitAnalysis = None
    print("警告: 无法导入数据库模型，存储功能将被禁用")


class GitAnalyzer:
    """
    Git分析器类 - 核心分析引擎
    
    提供完整的Git提交分析功能，包括搜索、分析、AI增强和结果存储
    """
    
    def __init__(self, repo_path: str, enable_ai: bool = None, enable_storage: bool = True):
        """
        初始化Git分析器
        
        参数:
            repo_path: Git仓库路径，支持：
                      - 本地路径: /path/to/local/repo
                      - GitHub URL: https://github.com/user/repo.git
                      - GitHub短链: user/repo
            enable_ai: 是否启用AI分析（None表示根据配置自动决定）
            enable_storage: 是否启用数据库存储功能
        """
        self.original_repo_path = repo_path
        self.is_remote_repo = False
        self.temp_repo_path = None
        self.enable_storage = enable_storage and ProjectInfo is not None
        
        # 处理不同类型的仓库路径
        self.repo_path = self._setup_repository(repo_path)
        
        # 初始化AI服务（如果可用且启用）
        self.ai_service = None
        self.ai_enabled = False
        
        if Config and AIAnalysisService:
            if enable_ai is None:
                self.ai_enabled = Config.is_ai_enabled()
            else:
                self.ai_enabled = enable_ai and Config.is_ai_enabled()
                
            if self.ai_enabled:
                try:
                    self.ai_service = AIAnalysisService()
                    print("✅ AI分析服务已启用")
                except Exception as e:
                    print(f"⚠️ AI服务初始化失败，将使用基础分析: {str(e)}")
                    self.ai_enabled = False
        
        # 项目信息缓存
        self._project_info = None
        self._current_session = None
        
        print(f"🔧 Git分析器初始化完成:")
        print(f"   - 仓库路径: {repo_path}")
        print(f"   - AI分析: {'启用' if self.ai_enabled else '禁用'}")
        print(f"   - 数据存储: {'启用' if self.enable_storage else '禁用'}")
        
    def _run_git_command(self, command: List[str]) -> str:
        """
        执行Git命令并返回输出结果
        
        参数:
            command: Git命令参数列表（不包含'git'）
            
        返回:
            命令执行的标准输出内容
            
        异常:
            Exception: 当Git命令执行失败时抛出
        """
        try:
            # 构建完整的Git命令
            full_command = ['git'] + command
            
            # 执行命令
            result = subprocess.run(
                full_command,
                cwd=self.repo_path,  # 在指定的Git仓库目录中执行
                capture_output=True,  # 捕获标准输出和错误输出
                text=True,           # 以文本模式处理输出
                check=True,          # 如果命令失败则抛出异常
                timeout=30           # 30秒超时
            )
            
            return result.stdout.strip()
            
        except subprocess.TimeoutExpired:
            raise Exception(f"Git命令执行超时: {' '.join(full_command)}")
        except subprocess.CalledProcessError as e:
            error_msg = e.stderr.strip() if e.stderr else "未知错误"
            raise Exception(f"Git命令执行失败: {error_msg}")
        except Exception as e:
            raise Exception(f"执行Git命令时发生错误: {str(e)}")
    
    def find_commits_by_project_numbers(self, project_numbers: List[str], 
                                       start_session: bool = True) -> List[Dict]:
        """
        根据专案号列表搜索相关的Git提交记录
        
        参数:
            project_numbers: 要搜索的专案号列表
            start_session: 是否启动新的分析会话（用于数据存储）
            
        返回:
            包含提交信息的字典列表，每个字典包含:
            - hash: 提交哈希值
            - message: 提交消息
            - author: 提交作者
            - date: 提交日期
            - project_number: 匹配的专案号
        """
        print(f"🔍 开始搜索专案号: {', '.join(project_numbers)}")
        
        # 启动分析会话（如果启用存储）
        if start_session and self.enable_storage:
            self._start_analysis_session(project_numbers)
        
        commits = []
        total_found = 0
        
        # 逐个搜索专案号
        for project_num in project_numbers:
            try:
                print(f"  • 搜索专案号: {project_num}")
                
                # 使用git log命令搜索包含专案号的提交
                # --grep: 在提交消息中搜索指定关键词
                # --format: 自定义输出格式 (%H=哈希, %s=消息, %an=作者, %ad=日期)
                # --date=short: 使用短日期格式
                log_output = self._run_git_command([
                    'log', 
                    '--grep=' + project_num, 
                    '--oneline', 
                    '--format=%H|%s|%an|%ad|%ai',  # 添加%ai获取ISO格式日期
                    '--date=short'
                ])
                
                if log_output:
                    # 解析搜索结果
                    project_commits = self._parse_commit_log(log_output, project_num)
                    commits.extend(project_commits)
                    total_found += len(project_commits)
                    print(f"    找到 {len(project_commits)} 个相关提交")
                else:
                    print(f"    未找到包含 '{project_num}' 的提交")
                    
            except Exception as e:
                error_msg = f"搜索专案号 {project_num} 时发生错误: {str(e)}"
                print(f"    ❌ {error_msg}")
                # 记录错误到会话（如果启用）
                if self._current_session:
                    self._current_session.error_message += f"\n{error_msg}"
        
        # 去重处理（同一提交可能匹配多个专案号）
        unique_commits = self._deduplicate_commits(commits)
        
        print(f"✅ 搜索完成: 共找到 {len(unique_commits)} 个唯一提交（原始 {total_found} 个）")
        
        # 更新会话统计（如果启用）
        if self._current_session:
            self._current_session.total_commits_found = len(unique_commits)
            self._current_session.save()
        
        return unique_commits
    
    def get_commit_changes(self, commit_hash: str) -> Dict:
        """
        获取指定提交的详细变更信息
        
        参数:
            commit_hash: 提交的哈希值（完整或缩短）
            
        返回:
            包含提交详细信息的字典:
            - hash: 完整的提交哈希值
            - message: 提交消息首行
            - author: 提交作者
            - date: 提交日期
            - commit_date: 解析后的日期对象
            - full_message: 完整的提交消息
            - files_changed: 变更文件列表
            - diff: 代码差异内容
        """
        print(f"📄 获取提交变更信息: {commit_hash[:8]}...")
        
        try:
            # 获取提交的基本信息和文件变更状态
            # --format: 自定义输出格式
            # --name-status: 显示文件变更状态（A=新增，M=修改，D=删除）
            commit_info = self._run_git_command([
                'show', 
                '--format=%H|%s|%an|%ad|%ai|%B',  # 添加%ai获取ISO日期
                '--name-status', 
                commit_hash
            ])
            
            lines = commit_info.split('\n')
            if not lines:
                raise Exception("无法获取提交信息")
            
            # 解析提交基本信息（第一行）
            info_line = lines[0]
            parts = info_line.split('|', 5)
            
            if len(parts) < 4:
                raise Exception(f"提交信息格式错误: {info_line}")
            
            # 构建基本提交数据
            commit_data = {
                'hash': parts[0],                    # 完整哈希值
                'message': parts[1],                 # 提交消息首行
                'author': parts[2],                  # 作者名称
                'date': parts[3],                    # 短日期格式
                'iso_date': parts[4] if len(parts) > 4 else '',  # ISO日期格式
                'full_message': parts[5] if len(parts) > 5 else parts[1],  # 完整消息
                'files_changed': [],
                'diff': ''
            }
            
            # 解析日期为Django日期对象
            if commit_data['iso_date']:
                try:
                    commit_data['commit_date'] = parse_datetime(commit_data['iso_date'])
                except:
                    commit_data['commit_date'] = timezone.now()
            else:
                commit_data['commit_date'] = timezone.now()
            
            # 查找文件变更列表的开始位置（在空行之后）
            file_changes_start = -1
            for i, line in enumerate(lines):
                if line.strip() == '' and i > 0:
                    file_changes_start = i + 1
                    break
            
            # 解析文件变更信息
            if file_changes_start > 0 and file_changes_start < len(lines):
                for line in lines[file_changes_start:]:
                    line = line.strip()
                    if line and '\t' in line:
                        # 解析文件状态和文件名
                        parts = line.split('\t', 1)
                        if len(parts) >= 2:
                            status = parts[0]  # A/M/D/R等
                            filename = parts[1]
                            
                            commit_data['files_changed'].append({
                                'status': status,
                                'filename': filename,
                                'status_name': self._get_status_name(status)
                            })
            
            # 获取详细的代码差异
            try:
                diff_output = self._run_git_command(['show', commit_hash])
                commit_data['diff'] = diff_output
            except Exception as e:
                print(f"    ⚠️ 获取代码差异失败: {str(e)}")
                commit_data['diff'] = ''
            
            print(f"    ✅ 成功获取: {len(commit_data['files_changed'])} 个变更文件")
            return commit_data
            
        except Exception as e:
            error_msg = f"获取提交 {commit_hash} 的变更信息失败: {str(e)}"
            print(f"    ❌ {error_msg}")
            raise Exception(error_msg)
    
    def analyze_changes(self, commit_data: Dict, project_context: str = "", 
                       save_to_db: bool = True) -> Dict:
        """
        分析提交变更并生成智能分析报告
        
        参数:
            commit_data: 提交数据（由get_commit_changes返回）
            project_context: 项目上下文信息（用于AI分析）
            save_to_db: 是否将分析结果保存到数据库
            
        返回:
            包含分析结果的详细字典
        """
        print(f"🧠 开始分析提交: {commit_data.get('hash', 'unknown')[:8]}...")
        
        analysis_start_time = time.time()
        
        try:
            # 尝试使用AI分析（如果启用）
            if self.ai_enabled and self.ai_service:
                print(f"    🤖 使用AI进行智能分析...")
                try:
                    analysis = self.ai_service.analyze_commit_changes(commit_data, project_context)
                    analysis['analysis_method'] = 'ai'
                    print(f"    ✅ AI分析完成，置信度: {analysis.get('ai_confidence', 0):.2f}")
                except Exception as e:
                    print(f"    ⚠️ AI分析失败，使用基础分析: {str(e)}")
                    analysis = self._basic_analysis(commit_data)
                    analysis['analysis_method'] = 'fallback'
            else:
                # 使用基础分析
                print(f"    📊 使用基础分析方法...")
                analysis = self._basic_analysis(commit_data)
                analysis['analysis_method'] = 'basic'
            
            # 计算分析耗时
            analysis_duration = time.time() - analysis_start_time
            analysis['analysis_duration'] = analysis_duration
            
            # 保存分析结果到数据库（如果启用）
            if save_to_db and self.enable_storage and self._current_session:
                self._save_commit_analysis(commit_data, analysis)
                
            print(f"    ✅ 分析完成，耗时: {analysis_duration:.2f}秒")
            return analysis
            
        except Exception as e:
            error_msg = f"分析提交变更时发生错误: {str(e)}"
            print(f"    ❌ {error_msg}")
            
            # 返回最基本的分析结果
            return {
                'change_summary': ['分析失败'],
                'risk_level': 'medium',
                'risk_reasons': [error_msg],
                'testing_scope': ['建议进行全面测试'],
                'affected_components': ['未知组件'],
                'file_stats': self._calculate_file_stats(commit_data.get('files_changed', [])),
                'analysis_method': 'error',
                'error': error_msg
            }
    
    def _basic_analysis(self, commit_data: Dict) -> Dict:
        """
        基础分析方法 - 不依赖AI的传统分析逻辑
        
        参数:
            commit_data: 提交数据
            
        返回:
            包含基础分析结果的字典
        """
        analysis = {
            'change_summary': [],
            'testing_scope': [],
            'risk_level': 'low',
            'risk_reasons': [],
            'affected_components': [],
            'business_impact': '',
            'deployment_notes': '',
            'code_quality': {
                'complexity': 'unknown',
                'maintainability': 'unknown',
                'security_concerns': []
            },
            'ai_confidence': 0.6,  # 基础分析的默认置信度
            'file_stats': {
                'added': 0,
                'modified': 0,
                'deleted': 0,
                'renamed': 0
            }
        }
        
        files_changed = commit_data.get('files_changed', [])
        
        # 分析文件类型和变更
        for file_change in files_changed:
            filename = file_change.get('filename', '')
            status = file_change.get('status', '')
            
            # 更新文件统计
            if status == 'A':
                analysis['file_stats']['added'] += 1
                analysis['change_summary'].append(f"新增文件: {filename}")
            elif status == 'M':
                analysis['file_stats']['modified'] += 1
                analysis['change_summary'].append(f"修改文件: {filename}")
            elif status == 'D':
                analysis['file_stats']['deleted'] += 1
                analysis['change_summary'].append(f"删除文件: {filename}")
                analysis['risk_reasons'].append(f"删除文件可能影响功能: {filename}")
            elif status.startswith('R'):
                analysis['file_stats']['renamed'] += 1
                analysis['change_summary'].append(f"重命名文件: {filename}")
            
            # 根据文件类型和位置确定测试范围
            file_lower = filename.lower()
            
            # 编程语言文件
            if file_lower.endswith(('.py', '.java', '.js', '.ts', '.go', '.rb', '.php', '.c', '.cpp', '.cs')):
                analysis['testing_scope'].append(f"单元测试: {filename}")
                analysis['affected_components'].append('业务逻辑')
                
                # 检查特定模式
                if 'test' in file_lower or 'spec' in file_lower:
                    analysis['testing_scope'].append(f"测试文件更新: {filename}")
                    analysis['affected_components'].append('测试套件')
                elif 'api' in file_lower or 'controller' in file_lower or 'handler' in file_lower:
                    analysis['testing_scope'].append(f"API测试: {filename}")
                    analysis['affected_components'].append('API接口')
                elif 'model' in file_lower or 'entity' in file_lower or 'dao' in file_lower:
                    analysis['testing_scope'].append(f"数据模型测试: {filename}")
                    analysis['affected_components'].append('数据模型')
                elif 'service' in file_lower or 'business' in file_lower:
                    analysis['testing_scope'].append(f"业务逻辑测试: {filename}")
                    analysis['affected_components'].append('业务服务')
                    
            # 前端文件
            elif file_lower.endswith(('.html', '.css', '.scss', '.less', '.jsx', '.vue', '.tsx', '.svelte')):
                analysis['testing_scope'].append(f"UI测试: {filename}")
                analysis['affected_components'].append('用户界面')
                
            # 数据库相关文件
            elif file_lower.endswith(('.sql', '.migration', '.alembic', '.flyway')):
                analysis['testing_scope'].append(f"数据库测试: {filename}")
                analysis['affected_components'].append('数据库')
                analysis['risk_reasons'].append("数据库变更需要谨慎处理")
                # 数据库变更总是中等风险
                if analysis['risk_level'] == 'low':
                    analysis['risk_level'] = 'medium'
                    
            # 配置文件
            elif file_lower.endswith(('.config', '.yml', '.yaml', '.json', '.ini', '.env', '.properties')):
                analysis['testing_scope'].append(f"配置测试: {filename}")
                analysis['affected_components'].append('系统配置')
                analysis['risk_reasons'].append("配置变更可能影响系统行为")
                
            # 部署相关文件
            elif file_lower.endswith(('.dockerfile', 'docker-compose')) or 'docker' in file_lower:
                analysis['testing_scope'].append(f"部署测试: {filename}")
                analysis['affected_components'].append('部署配置')
                analysis['risk_reasons'].append("部署配置变更需要验证")
                
            # 文档文件
            elif file_lower.endswith(('.md', '.txt', '.rst', '.doc', '.docx')):
                analysis['testing_scope'].append(f"文档更新: {filename}")
                analysis['affected_components'].append('项目文档')
                
            else:
                analysis['testing_scope'].append(f"功能测试: {filename}")
                analysis['affected_components'].append('其他组件')
        
        # 根据多个因素确定风险等级
        total_files = len(files_changed)
        has_db_changes = any(f['filename'].lower().endswith(('.sql', '.migration', '.alembic')) 
                           for f in files_changed)
        has_config_changes = any(f['filename'].lower().endswith(('.config', '.yml', '.yaml', '.env', '.properties')) 
                               for f in files_changed)
        has_deletions = analysis['file_stats']['deleted'] > 0
        has_core_changes = any('core' in f['filename'].lower() or 'main' in f['filename'].lower() 
                             for f in files_changed)
        
        # 风险等级评估逻辑
        if (total_files > 15 or 
            (has_db_changes and total_files > 5) or 
            analysis['file_stats']['deleted'] > 3 or
            has_core_changes):
            analysis['risk_level'] = 'high'
            analysis['risk_reasons'].append(f"大规模变更（{total_files}个文件）")
        elif (total_files > 8 or 
              has_db_changes or 
              has_config_changes or 
              has_deletions or
              total_files > 5):
            analysis['risk_level'] = 'medium'
            if total_files > 5:
                analysis['risk_reasons'].append(f"中等规模变更（{total_files}个文件）")
        
        # 生成业务影响和部署注意事项
        if analysis['risk_level'] == 'high':
            analysis['business_impact'] = '高风险变更，建议在低峰时段部署并做好回滚准备'
            analysis['deployment_notes'] = '建议先在测试环境充分验证，部署时分批次进行'
        elif analysis['risk_level'] == 'medium':
            analysis['business_impact'] = '中等风险变更，建议进行充分测试'
            analysis['deployment_notes'] = '部署前请确认相关功能正常工作'
        else:
            analysis['business_impact'] = '低风险变更，影响范围有限'
            analysis['deployment_notes'] = '按正常流程部署即可'
        
        # 去重并排序
        analysis['affected_components'] = sorted(list(set(analysis['affected_components'])))
        analysis['testing_scope'] = list(set(analysis['testing_scope']))
        
        return analysis
    
    def _calculate_file_stats(self, files_changed: List[Dict]) -> Dict[str, int]:
        """
        计算文件变更统计信息
        
        参数:
            files_changed: 文件变更列表
            
        返回:
            包含统计信息的字典
        """
        stats = {
            'added': 0,
            'modified': 0,
            'deleted': 0,
            'renamed': 0
        }
        
        for file_change in files_changed:
            status = file_change.get('status', '')
            if status == 'A':
                stats['added'] += 1
            elif status == 'M':
                stats['modified'] += 1
            elif status == 'D':
                stats['deleted'] += 1
            elif status.startswith('R'):
                stats['renamed'] += 1
        
        return stats
    
    def _get_status_name(self, status: str) -> str:
        """
        获取文件状态的中文名称
        
        参数:
            status: Git文件状态码（A/M/D/R等）
            
        返回:
            中文状态名称
        """
        status_map = {
            'A': '新增',
            'M': '修改',
            'D': '删除',
            'R': '重命名',
            'C': '复制',
            'T': '类型变更'
        }
        
        # 处理复合状态（如R100）
        if len(status) > 1 and status[0] in status_map:
            return status_map[status[0]]
        
        return status_map.get(status, status)
    
    def _parse_commit_log(self, log_output: str, project_number: str) -> List[Dict]:
        """
        解析Git log输出为提交信息列表
        
        参数:
            log_output: git log命令的输出
            project_number: 关联的专案号
            
        返回:
            解析后的提交信息列表
        """
        commits = []
        
        for line in log_output.split('\n'):
            line = line.strip()
            if not line:
                continue
                
            # 解析每一行的提交信息
            parts = line.split('|')
            if len(parts) >= 5:  # hash|message|author|date|iso_date
                commit_info = {
                    'hash': parts[0],
                    'message': parts[1],
                    'author': parts[2],
                    'date': parts[3],
                    'iso_date': parts[4],
                    'project_number': project_number
                }
                
                # 解析日期
                try:
                    if commit_info['iso_date']:
                        commit_info['commit_date'] = parse_datetime(commit_info['iso_date'])
                    else:
                        commit_info['commit_date'] = timezone.now()
                except:
                    commit_info['commit_date'] = timezone.now()
                
                commits.append(commit_info)
        
        return commits
    
    def _deduplicate_commits(self, commits: List[Dict]) -> List[Dict]:
        """
        去除重复的提交记录（基于哈希值）
        
        参数:
            commits: 原始提交列表
            
        返回:
            去重后的提交列表
        """
        seen_hashes = set()
        unique_commits = []
        
        for commit in commits:
            commit_hash = commit.get('hash', '')
            if commit_hash and commit_hash not in seen_hashes:
                seen_hashes.add(commit_hash)
                unique_commits.append(commit)
        
        # 按日期排序（最新的在前）
        unique_commits.sort(key=lambda x: x.get('commit_date') or timezone.now(), reverse=True)
        
        return unique_commits
    
    def _setup_repository(self, repo_path: str) -> str:
        """
        设置仓库路径，支持本地路径和远程GitHub仓库
        
        参数:
            repo_path: 仓库路径（本地路径、GitHub URL或短链）
            
        返回:
            处理后的本地仓库路径
        """
        import tempfile
        import shutil
        
        # 检查是否为GitHub URL
        if self._is_github_url(repo_path):
            print(f"🌐 检测到GitHub远程仓库: {repo_path}")
            return self._clone_remote_repository(repo_path)
        
        # 检查是否为GitHub短链格式 (user/repo)
        elif self._is_github_shortlink(repo_path):
            github_url = f"https://github.com/{repo_path}.git"
            print(f"🌐 转换GitHub短链为完整URL: {github_url}")
            return self._clone_remote_repository(github_url)
        
        # 本地路径处理
        else:
            if not os.path.exists(repo_path):
                raise ValueError(f"Git仓库路径不存在: {repo_path}")
            if not os.path.exists(os.path.join(repo_path, '.git')):
                raise ValueError(f"指定路径不是Git仓库: {repo_path}")
            
            print(f"📁 使用本地Git仓库: {repo_path}")
            return repo_path
    
    def _is_github_url(self, path: str) -> bool:
        """检查是否为GitHub URL"""
        github_patterns = [
            'https://github.com/',
            'http://github.com/',
            'git@github.com:',
            'github.com/'
        ]
        return any(path.startswith(pattern) for pattern in github_patterns)
    
    def _is_github_shortlink(self, path: str) -> bool:
        """检查是否为GitHub短链格式 (user/repo)"""
        # 简单检查：包含一个斜杠，不包含其他路径分隔符，不以斜杠开头
        if '/' in path and not path.startswith('/') and path.count('/') == 1:
            parts = path.split('/')
            # 用户名和仓库名都应该是有效的标识符
            return len(parts) == 2 and all(part.replace('-', '').replace('_', '').replace('.', '').isalnum() for part in parts)
        return False
    
    def _clone_remote_repository(self, github_url: str) -> str:
        """
        克隆远程GitHub仓库到临时目录
        
        参数:
            github_url: GitHub仓库URL
            
        返回:
            临时目录路径
        """
        import tempfile
        import shutil
        
        try:
            # 创建临时目录
            self.temp_repo_path = tempfile.mkdtemp(prefix='git_analyzer_')
            self.is_remote_repo = True
            
            print(f"📥 正在克隆远程仓库到临时目录...")
            print(f"   源: {github_url}")
            print(f"   目标: {self.temp_repo_path}")
            
            # 执行git clone命令（浅克隆以提高速度）
            clone_result = subprocess.run([
                'git', 'clone', '--depth', '1000',  # 只克隆最近1000个提交
                github_url, self.temp_repo_path
            ], capture_output=True, text=True, timeout=300)  # 5分钟超时
            
            if clone_result.returncode != 0:
                # 如果浅克隆失败，尝试完整克隆
                print("   ⚠️ 浅克隆失败，尝试完整克隆...")
                shutil.rmtree(self.temp_repo_path)
                self.temp_repo_path = tempfile.mkdtemp(prefix='git_analyzer_')
                
                clone_result = subprocess.run([
                    'git', 'clone', github_url, self.temp_repo_path
                ], capture_output=True, text=True, timeout=600)  # 10分钟超时
            
            if clone_result.returncode != 0:
                error_msg = f"克隆远程仓库失败: {clone_result.stderr}"
                self._cleanup_temp_repo()
                raise Exception(error_msg)
            
            print(f"   ✅ 远程仓库克隆成功")
            return self.temp_repo_path
            
        except subprocess.TimeoutExpired:
            error_msg = "克隆远程仓库超时，请检查网络连接或仓库大小"
            self._cleanup_temp_repo()
            raise Exception(error_msg)
        except Exception as e:
            self._cleanup_temp_repo()
            raise Exception(f"处理远程仓库时发生错误: {str(e)}")
    
    def _cleanup_temp_repo(self):
        """清理临时仓库目录"""
        if self.temp_repo_path and os.path.exists(self.temp_repo_path):
            try:
                import shutil
                shutil.rmtree(self.temp_repo_path)
                print(f"🧹 已清理临时目录: {self.temp_repo_path}")
            except Exception as e:
                print(f"⚠️ 清理临时目录失败: {str(e)}")
            finally:
                self.temp_repo_path = None
    
    def __del__(self):
        """析构函数，自动清理临时仓库"""
        if hasattr(self, 'is_remote_repo') and self.is_remote_repo:
            self._cleanup_temp_repo()
    
    def _start_analysis_session(self, project_numbers: List[str]) -> Optional['AnalysisSession']:
        """
        启动新的分析会话并保存到数据库
        
        参数:
            project_numbers: 本次分析的专案号列表
            
        返回:
            创建的分析会话对象，如果创建失败则返回None
        """
        if not self.enable_storage or not AnalysisSession:
            return None
            
        try:
            # 获取或创建项目信息
            project_info = self._get_or_create_project_info()
            if not project_info:
                return None
            
            # 生成会话ID
            session_id = self._generate_session_id(project_numbers)
            
            # 创建分析会话
            session = AnalysisSession.objects.create(
                session_id=session_id,
                project=project_info,
                project_numbers=project_numbers,
                search_criteria={
                    'repo_path': self.repo_path,
                    'analysis_time': timezone.now().isoformat()
                },
                ai_enabled=self.ai_enabled,
                ai_model_used=self.config.get('OPENAI_MODEL', '') if self.ai_enabled else ''
            )
            
            self._current_session = session
            print(f"📊 分析会话已创建: {session_id}")
            
            return session
            
        except Exception as e:
            print(f"⚠️ 创建分析会话失败: {str(e)}")
            return None
    
    def _get_or_create_project_info(self) -> Optional['ProjectInfo']:
        """
        获取或创建项目信息记录
        
        返回:
            项目信息对象，如果创建失败则返回None
        """
        if not self.enable_storage or not ProjectInfo:
            return None
            
        try:
            # 尝试根据仓库路径查找现有项目
            project_info = ProjectInfo.objects.filter(repo_path=self.repo_path).first()
            
            if not project_info:
                # 创建新的项目信息
                project_name = os.path.basename(self.repo_path)
                
                # 尝试获取项目统计信息
                try:
                    # 获取总提交数
                    commit_count_output = self._run_git_command(['rev-list', '--count', 'HEAD'])
                    total_commits = int(commit_count_output) if commit_count_output.isdigit() else 0
                    
                    # 获取贡献者数量
                    contributors_output = self._run_git_command(['shortlog', '-sn', 'HEAD'])
                    total_contributors = len(contributors_output.split('\n')) if contributors_output else 0
                    
                except:
                    total_commits = 0
                    total_contributors = 0
                
                project_info = ProjectInfo.objects.create(
                    name=project_name,
                    repo_path=self.repo_path,
                    total_commits=total_commits,
                    total_contributors=total_contributors
                )
                
                print(f"📁 项目信息已创建: {project_name}")
            else:
                # 更新最后分析时间
                project_info.update_last_analyzed()
                print(f"📁 使用现有项目: {project_info.name}")
            
            self._project_info = project_info
            return project_info
            
        except Exception as e:
            print(f"⚠️ 获取项目信息失败: {str(e)}")
            return None
    
    def _generate_session_id(self, project_numbers: List[str]) -> str:
        """
        生成唯一的会话ID
        
        参数:
            project_numbers: 专案号列表
            
        返回:
            唯一的会话ID字符串
        """
        # 基于时间戳、仓库路径和专案号生成唯一ID
        timestamp = str(int(time.time() * 1000))  # 毫秒级时间戳
        content = f"{self.repo_path}_{','.join(sorted(project_numbers))}_{timestamp}"
        
        # 使用MD5生成短哈希
        session_hash = hashlib.md5(content.encode('utf-8')).hexdigest()[:16]
        
        return f"session_{session_hash}"
    
    def _save_commit_analysis(self, commit_data: Dict, analysis: Dict) -> Optional['CommitAnalysis']:
        """
        保存单个提交的分析结果到数据库
        
        参数:
            commit_data: 提交数据
            analysis: 分析结果
            
        返回:
            保存的提交分析对象，如果保存失败则返回None
        """
        if not self.enable_storage or not CommitAnalysis or not self._current_session:
            return None
            
        try:
            # 检查是否已存在相同的分析记录
            existing = CommitAnalysis.objects.filter(
                session=self._current_session,
                commit_hash=commit_data.get('hash', '')
            ).first()
            
            if existing:
                print(f"    ℹ️ 提交分析记录已存在，跳过保存")
                return existing
            
            # 创建新的分析记录
            commit_analysis = CommitAnalysis.objects.create(
                session=self._current_session,
                project=self._project_info,
                
                # Git提交信息
                commit_hash=commit_data.get('hash', ''),
                commit_message=commit_data.get('message', ''),
                commit_author=commit_data.get('author', ''),
                commit_date=commit_data.get('commit_date') or timezone.now(),
                project_number=commit_data.get('project_number', ''),
                
                # 文件变更信息
                files_changed=commit_data.get('files_changed', []),
                file_stats=analysis.get('file_stats', {}),
                diff_content=commit_data.get('diff', ''),
                
                # 分析结果
                analysis_type=analysis.get('analysis_method', 'basic'),
                risk_level=analysis.get('risk_level', 'medium'),
                risk_reasons=analysis.get('risk_reasons', []),
                change_summary=analysis.get('change_summary', []),
                testing_scope=analysis.get('testing_scope', []),
                affected_components=analysis.get('affected_components', []),
                business_impact=analysis.get('business_impact', ''),
                deployment_notes=analysis.get('deployment_notes', ''),
                code_quality=analysis.get('code_quality', {}),
                
                # AI分析信息
                ai_model_used=self.config.get('OPENAI_MODEL', '') if self.ai_enabled else '',
                ai_confidence=analysis.get('ai_confidence'),
                ai_analysis_time=analysis.get('analysis_duration')
            )
            
            # 更新会话统计
            self._current_session.successful_analyses += 1
            self._current_session.save()
            
            print(f"    💾 分析结果已保存到数据库")
            return commit_analysis
            
        except Exception as e:
            print(f"    ⚠️ 保存分析结果失败: {str(e)}")
            
            # 更新会话失败统计
            if self._current_session:
                self._current_session.failed_analyses += 1
                self._current_session.save()
            
            return None
    
    def complete_analysis_session(self, duration_seconds: float = None):
        """
        完成分析会话并更新状态
        
        参数:
            duration_seconds: 总分析耗时（秒）
        """
        if self._current_session:
            try:
                self._current_session.mark_completed(duration_seconds)
                print(f"✅ 分析会话已完成: {self._current_session.session_id}")
            except Exception as e:
                print(f"⚠️ 完成分析会话时出错: {str(e)}")
    
    def get_analysis_history(self, limit: int = 10) -> List[Dict]:
        """
        获取分析历史记录
        
        参数:
            limit: 返回记录的最大数量
            
        返回:
            历史记录列表
        """
        if not self.enable_storage or not AnalysisSession:
            return []
            
        try:
            project_info = self._get_or_create_project_info()
            if not project_info:
                return []
            
            sessions = AnalysisSession.objects.filter(
                project=project_info
            ).order_by('-started_at')[:limit]
            
            history = []
            for session in sessions:
                history.append({
                    'session_id': session.session_id,
                    'project_numbers': session.project_numbers,
                    'started_at': session.started_at,
                    'completed_at': session.completed_at,
                    'status': session.status,
                    'total_commits_found': session.total_commits_found,
                    'successful_analyses': session.successful_analyses,
                    'failed_analyses': session.failed_analyses,
                    'ai_enabled': session.ai_enabled,
                    'duration_seconds': session.duration_seconds
                })
            
            return history
            
        except Exception as e:
            print(f"⚠️ 获取分析历史失败: {str(e)}")
            return []
