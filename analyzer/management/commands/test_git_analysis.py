from django.core.management.base import BaseCommand
from analyzer.git_service import GitAnalyzer
import os


class Command(BaseCommand):
    help = '测试Git分析功能'

    def add_arguments(self, parser):
        parser.add_argument('repo_path', type=str, help='Git仓库路径')
        parser.add_argument('project_numbers', nargs='+', help='专案号列表')

    def handle(self, *args, **options):
        repo_path = options['repo_path']
        project_numbers = options['project_numbers']
        
        if not os.path.exists(repo_path):
            self.stdout.write(
                self.style.ERROR(f'仓库路径不存在: {repo_path}')
            )
            return
        
        try:
            analyzer = GitAnalyzer(repo_path)
            
            self.stdout.write(
                self.style.SUCCESS(f'正在分析仓库: {repo_path}')
            )
            self.stdout.write(f'搜索专案号: {", ".join(project_numbers)}')
            
            # Find commits
            commits = analyzer.find_commits_by_project_numbers(project_numbers)
            
            if not commits:
                self.stdout.write(
                    self.style.WARNING('未找到包含指定专案号的提交记录')
                )
                return
            
            self.stdout.write(
                self.style.SUCCESS(f'找到 {len(commits)} 个相关提交:')
            )
            
            for i, commit in enumerate(commits, 1):
                self.stdout.write(f'\n提交 #{i}:')
                self.stdout.write(f'  哈希: {commit["hash"]}')
                self.stdout.write(f'  消息: {commit["message"]}')
                self.stdout.write(f'  作者: {commit["author"]}')
                self.stdout.write(f'  日期: {commit["date"]}')
                self.stdout.write(f'  专案号: {commit["project_number"]}')
                
                # Get detailed analysis
                try:
                    changes = analyzer.get_commit_changes(commit['hash'])
                    analysis = analyzer.analyze_changes(changes)
                    
                    self.stdout.write(f'  变更文件数: {len(changes["files_changed"])}')
                    self.stdout.write(f'  风险等级: {analysis["risk_level"]}')
                    self.stdout.write(f'  影响组件: {", ".join(analysis["affected_components"])}')
                    
                except Exception as e:
                    self.stdout.write(
                        self.style.ERROR(f'  分析失败: {str(e)}')
                    )
            
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f'分析过程中出错: {str(e)}')
            )
