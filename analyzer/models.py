"""
数据模型定义

包含Git分析相关的数据库模型：
- AnalysisSession: 分析会话记录
- CommitAnalysis: 提交分析结果
- ProjectInfo: 项目信息
"""

from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
import json


class ProjectInfo(models.Model):
    """
    项目信息模型 - 存储被分析的Git项目基本信息
    """
    
    # 项目基本信息
    name = models.CharField(max_length=200, verbose_name="项目名称", help_text="Git项目的名称")
    repo_path = models.TextField(verbose_name="仓库路径", help_text="Git仓库的绝对路径")
    repo_url = models.URLField(blank=True, null=True, verbose_name="仓库URL", help_text="远程仓库地址（如果有）")
    description = models.TextField(blank=True, verbose_name="项目描述", help_text="项目的详细描述")
    
    # 项目统计信息
    total_commits = models.IntegerField(default=0, verbose_name="总提交数", help_text="项目的总提交数量")
    total_contributors = models.IntegerField(default=0, verbose_name="贡献者数量", help_text="项目的贡献者总数")
    main_language = models.CharField(max_length=50, blank=True, verbose_name="主要编程语言")
    
    # 时间戳
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")
    last_analyzed = models.DateTimeField(null=True, blank=True, verbose_name="最后分析时间")
    
    class Meta:
        verbose_name = "项目信息"
        verbose_name_plural = "项目信息"
        ordering = ['-updated_at']
        indexes = [
            models.Index(fields=['repo_path']),
            models.Index(fields=['created_at']),
        ]
    
    def __str__(self):
        return f"{self.name} ({self.repo_path})"
    
    def update_last_analyzed(self):
        """更新最后分析时间"""
        self.last_analyzed = timezone.now()
        self.save(update_fields=['last_analyzed'])


class AnalysisSession(models.Model):
    """
    分析会话模型 - 存储每次分析的会话信息
    
    一个会话可能包含多个提交的分析结果
    """
    
    # 会话基本信息
    session_id = models.CharField(max_length=64, unique=True, verbose_name="会话ID", 
                                  help_text="唯一标识一次分析会话")
    project = models.ForeignKey(ProjectInfo, on_delete=models.CASCADE, 
                               verbose_name="关联项目", related_name="analysis_sessions")
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True,
                            verbose_name="执行用户", help_text="执行分析的用户（如果有）")
    
    # 分析参数
    project_numbers = models.JSONField(verbose_name="专案号列表", 
                                      help_text="本次分析搜索的专案号列表")
    search_criteria = models.JSONField(default=dict, verbose_name="搜索条件",
                                      help_text="其他搜索条件和参数")
    
    # 分析结果统计
    total_commits_found = models.IntegerField(default=0, verbose_name="找到的提交数")
    successful_analyses = models.IntegerField(default=0, verbose_name="成功分析数")
    failed_analyses = models.IntegerField(default=0, verbose_name="失败分析数")
    
    # 分析配置
    ai_enabled = models.BooleanField(default=False, verbose_name="是否启用AI分析")
    ai_model_used = models.CharField(max_length=100, blank=True, verbose_name="使用的AI模型")
    
    # 时间信息
    started_at = models.DateTimeField(auto_now_add=True, verbose_name="开始时间")
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name="完成时间")
    duration_seconds = models.FloatField(null=True, blank=True, verbose_name="分析耗时（秒）")
    
    # 状态信息
    STATUS_CHOICES = [
        ('running', '分析中'),
        ('completed', '已完成'),
        ('failed', '失败'),
        ('cancelled', '已取消'),
    ]
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='running',
                             verbose_name="分析状态")
    error_message = models.TextField(blank=True, verbose_name="错误信息")
    
    class Meta:
        verbose_name = "分析会话"
        verbose_name_plural = "分析会话"
        ordering = ['-started_at']
        indexes = [
            models.Index(fields=['session_id']),
            models.Index(fields=['project', 'started_at']),
            models.Index(fields=['status']),
        ]
    
    def __str__(self):
        return f"会话 {self.session_id} - {self.project.name}"
    
    def mark_completed(self, duration_seconds: float = None):
        """标记会话为完成状态"""
        self.status = 'completed'
        self.completed_at = timezone.now()
        if duration_seconds:
            self.duration_seconds = duration_seconds
        self.save(update_fields=['status', 'completed_at', 'duration_seconds'])
    
    def mark_failed(self, error_message: str):
        """标记会话为失败状态"""
        self.status = 'failed'
        self.completed_at = timezone.now()
        self.error_message = error_message
        self.save(update_fields=['status', 'completed_at', 'error_message'])


class CommitAnalysis(models.Model):
    """
    提交分析结果模型 - 存储单个提交的详细分析结果
    """
    
    # 关联信息
    session = models.ForeignKey(AnalysisSession, on_delete=models.CASCADE,
                               verbose_name="所属会话", related_name="commit_analyses")
    project = models.ForeignKey(ProjectInfo, on_delete=models.CASCADE,
                               verbose_name="所属项目", related_name="commit_analyses")
    
    # Git提交信息
    commit_hash = models.CharField(max_length=64, verbose_name="提交哈希值", db_index=True)
    commit_message = models.TextField(verbose_name="提交消息")
    commit_author = models.CharField(max_length=200, verbose_name="提交作者")
    commit_date = models.DateTimeField(verbose_name="提交日期")
    project_number = models.CharField(max_length=50, verbose_name="关联专案号", db_index=True)
    
    # 文件变更信息
    files_changed = models.JSONField(verbose_name="变更文件列表",
                                    help_text="包含文件路径、变更类型等信息的JSON数据")
    file_stats = models.JSONField(verbose_name="文件统计信息",
                                 help_text="新增、修改、删除、重命名文件的统计")
    diff_content = models.TextField(blank=True, verbose_name="代码差异内容")
    
    # AI分析结果
    analysis_type = models.CharField(max_length=20, default='basic', verbose_name="分析类型",
                                    choices=[('ai', 'AI分析'), ('basic', '基础分析'), ('fallback', '备选分析')])
    risk_level = models.CharField(max_length=10, verbose_name="风险等级",
                                 choices=[('low', '低风险'), ('medium', '中风险'), ('high', '高风险')])
    risk_reasons = models.JSONField(default=list, verbose_name="风险原因列表")
    
    # 分析结果详情
    change_summary = models.JSONField(default=list, verbose_name="变更摘要")
    testing_scope = models.JSONField(default=list, verbose_name="测试范围建议")
    affected_components = models.JSONField(default=list, verbose_name="影响组件")
    business_impact = models.TextField(blank=True, verbose_name="业务影响描述")
    deployment_notes = models.TextField(blank=True, verbose_name="部署注意事项")
    
    # 代码质量评估
    code_quality = models.JSONField(default=dict, verbose_name="代码质量评估",
                                   help_text="包含复杂度、可维护性、安全问题等信息")
    
    # AI分析元信息
    ai_model_used = models.CharField(max_length=100, blank=True, verbose_name="使用的AI模型")
    ai_confidence = models.FloatField(null=True, blank=True, verbose_name="AI置信度")
    ai_analysis_time = models.FloatField(null=True, blank=True, verbose_name="AI分析耗时（秒）")
    
    # 时间戳
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")
    
    class Meta:
        verbose_name = "提交分析"
        verbose_name_plural = "提交分析"
        ordering = ['-commit_date']
        unique_together = [['session', 'commit_hash']]  # 同一会话中不能重复分析同一提交
        indexes = [
            models.Index(fields=['commit_hash']),
            models.Index(fields=['project_number']),
            models.Index(fields=['risk_level']),
            models.Index(fields=['commit_date']),
            models.Index(fields=['project', 'commit_date']),
        ]
    
    def __str__(self):
        return f"{self.commit_hash[:8]} - {self.commit_message[:50]}"
    
    def get_risk_level_display_cn(self):
        """获取中文风险等级显示"""
        risk_map = {'low': '低风险', 'medium': '中风险', 'high': '高风险'}
        return risk_map.get(self.risk_level, self.risk_level)
    
    def get_total_files_changed(self):
        """获取总变更文件数"""
        return len(self.files_changed) if self.files_changed else 0
    
    def has_security_concerns(self):
        """检查是否有安全问题"""
        quality = self.code_quality or {}
        security_concerns = quality.get('security_concerns', [])
        return len(security_concerns) > 0
