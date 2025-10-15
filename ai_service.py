"""
AI分析服务模块

提供基于大语言模型的代码变更智能分析功能，包括：
- 代码变更语义分析
- 风险评估
- 测试建议生成
- 影响范围分析
"""

import json
import time
from typing import Dict, List, Any, Optional, Tuple
import requests
from config import Config


class AIAnalysisService:
    """AI分析服务类 - 使用大语言模型进行代码变更分析"""
    
    def __init__(self):
        """初始化AI分析服务"""
        self.config = Config.get_ai_config()
        self.api_key = self.config['OPENAI_API_KEY']
        self.model = self.config['OPENAI_MODEL']
        self.base_url = self.config['OPENAI_BASE_URL']
        self.max_tokens = self.config['OPENAI_MAX_TOKENS']
        self.temperature = self.config['OPENAI_TEMPERATURE']
        self.timeout = self.config['AI_TIMEOUT']
        self.retry_count = self.config['AI_RETRY_COUNT']
        
        # 验证配置
        if not self.api_key:
            raise ValueError("OpenAI API密钥未配置")
    
    def analyze_commit_changes(self, commit_data: Dict, project_context: str = "") -> Dict[str, Any]:
        """
        使用AI分析单个提交的变更
        
        参数:
            commit_data: 提交数据，包含hash、message、files_changed、diff等
            project_context: 项目上下文信息（可选）
            
        返回:
            包含AI分析结果的字典
        """
        try:
            # 准备分析提示词
            prompt = self._build_analysis_prompt(commit_data, project_context)
            
            # 调用AI API进行分析
            ai_response = self._call_openai_api(prompt)
            
            # 解析AI响应
            analysis_result = self._parse_ai_response(ai_response, commit_data)
            
            return analysis_result
            
        except Exception as e:
            # AI分析失败时返回基础分析结果
            print(f"AI分析失败，使用基础分析: {str(e)}")
            return self._fallback_analysis(commit_data)
    
    def analyze_multiple_commits(self, commits_data: List[Dict], project_context: str = "") -> List[Dict[str, Any]]:
        """
        批量分析多个提交的变更
        
        参数:
            commits_data: 提交数据列表
            project_context: 项目上下文信息
            
        返回:
            分析结果列表
        """
        results = []
        
        for commit_data in commits_data:
            try:
                # 为每个提交进行AI分析
                analysis = self.analyze_commit_changes(commit_data, project_context)
                results.append(analysis)
                
                # 添加延迟以避免API限制
                time.sleep(0.5)
                
            except Exception as e:
                print(f"分析提交 {commit_data.get('hash', 'unknown')} 失败: {str(e)}")
                results.append(self._fallback_analysis(commit_data))
        
        return results
    
    def _build_analysis_prompt(self, commit_data: Dict, project_context: str) -> str:
        """
        构建AI分析的提示词
        
        参数:
            commit_data: 提交数据
            project_context: 项目上下文
            
        返回:
            格式化的提示词字符串
        """
        # 获取基本信息
        commit_message = commit_data.get('message', '')
        files_changed = commit_data.get('files_changed', [])
        diff_content = commit_data.get('diff', '')
        
        # 限制diff内容长度以避免超出token限制
        max_diff_length = Config.get_analysis_config()['MAX_DIFF_SIZE']
        if len(diff_content) > max_diff_length:
            diff_content = diff_content[:max_diff_length] + "\n... (内容过长，已截断)"
        
        # 构建文件变更摘要
        files_summary = []
        for file_change in files_changed[:20]:  # 限制文件数量
            status_map = {'A': '新增', 'M': '修改', 'D': '删除', 'R': '重命名'}
            status = status_map.get(file_change.get('status', ''), file_change.get('status', ''))
            filename = file_change.get('filename', '')
            files_summary.append(f"{status}: {filename}")
        
        # 构建完整提示词
        prompt = f"""
请分析以下Git提交的代码变更，并提供详细的分析报告。

项目上下文: {project_context or '无特定上下文'}

提交信息:
- 提交消息: {commit_message}
- 变更文件数: {len(files_changed)}

文件变更摘要:
{chr(10).join(files_summary)}

代码差异 (部分):
```
{diff_content[:2000]}  
```

请按照以下JSON格式返回分析结果:
{{
    "change_summary": ["变更摘要1", "变更摘要2", ...],
    "risk_level": "low|medium|high",
    "risk_reasons": ["风险原因1", "风险原因2", ...],
    "testing_scope": ["测试建议1", "测试建议2", ...],
    "affected_components": ["组件1", "组件2", ...],
    "business_impact": "对业务的影响描述",
    "deployment_notes": "部署注意事项",
    "code_quality": {{
        "complexity": "low|medium|high",
        "maintainability": "good|fair|poor",
        "security_concerns": ["安全问题1", "安全问题2", ...]
    }},
    "ai_confidence": 0.0-1.0
}}

分析要点:
1. 基于代码变更的实际内容进行分析，不要仅凭文件名判断
2. 考虑变更的复杂性、影响范围和潜在风险
3. 提供具体、可执行的测试建议
4. 识别可能的安全风险和性能影响
5. 评估代码质量和可维护性
"""
        
        return prompt
    
    def _call_openai_api(self, prompt: str) -> str:
        """
        调用OpenAI API进行分析
        
        参数:
            prompt: 分析提示词
            
        返回:
            AI响应内容
        """
        headers = {
            'Authorization': f'Bearer {self.api_key}',
            'Content-Type': 'application/json'
        }
        
        data = {
            'model': self.model,
            'messages': [
                {
                    'role': 'system',
                    'content': '你是一个专业的代码分析专家，擅长分析Git提交的代码变更并评估其影响。'
                },
                {
                    'role': 'user', 
                    'content': prompt
                }
            ],
            'max_tokens': self.max_tokens,
            'temperature': self.temperature
        }
        
        # 重试机制
        for attempt in range(self.retry_count):
            try:
                response = requests.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=data,
                    timeout=self.timeout
                )
                
                if response.status_code == 200:
                    result = response.json()
                    return result['choices'][0]['message']['content']
                else:
                    print(f"OpenAI API错误 (尝试 {attempt + 1}): {response.status_code} - {response.text}")
                    if attempt < self.retry_count - 1:
                        time.sleep(2 ** attempt)  # 指数退避
                        
            except requests.exceptions.Timeout:
                print(f"OpenAI API超时 (尝试 {attempt + 1})")
                if attempt < self.retry_count - 1:
                    time.sleep(2 ** attempt)
                    
            except requests.exceptions.RequestException as e:
                print(f"OpenAI API请求错误 (尝试 {attempt + 1}): {str(e)}")
                if attempt < self.retry_count - 1:
                    time.sleep(2 ** attempt)
        
        raise Exception("OpenAI API调用失败，已达到最大重试次数")
    
    def _parse_ai_response(self, ai_response: str, commit_data: Dict) -> Dict[str, Any]:
        """
        解析AI响应并格式化结果
        
        参数:
            ai_response: AI原始响应
            commit_data: 原始提交数据
            
        返回:
            格式化的分析结果
        """
        try:
            # 尝试解析JSON响应
            # 清理响应内容，移除可能的markdown格式
            clean_response = ai_response.strip()
            if clean_response.startswith('```json'):
                clean_response = clean_response[7:]
            if clean_response.endswith('```'):
                clean_response = clean_response[:-3]
            clean_response = clean_response.strip()
            
            ai_analysis = json.loads(clean_response)
            
            # 验证和补充必要字段
            result = {
                'change_summary': ai_analysis.get('change_summary', []),
                'risk_level': ai_analysis.get('risk_level', 'medium'),
                'risk_reasons': ai_analysis.get('risk_reasons', []),
                'testing_scope': ai_analysis.get('testing_scope', []),
                'affected_components': ai_analysis.get('affected_components', []),
                'business_impact': ai_analysis.get('business_impact', ''),
                'deployment_notes': ai_analysis.get('deployment_notes', ''),
                'code_quality': ai_analysis.get('code_quality', {}),
                'ai_confidence': ai_analysis.get('ai_confidence', 0.8),
                'analysis_type': 'ai',
                'analysis_timestamp': int(time.time())
            }
            
            # 添加文件统计信息
            files_changed = commit_data.get('files_changed', [])
            result['file_stats'] = self._calculate_file_stats(files_changed)
            
            return result
            
        except json.JSONDecodeError as e:
            print(f"AI响应JSON解析失败: {str(e)}")
            print(f"原始响应: {ai_response[:500]}...")
            return self._fallback_analysis(commit_data)
        except Exception as e:
            print(f"AI响应处理失败: {str(e)}")
            return self._fallback_analysis(commit_data)
    
    def _fallback_analysis(self, commit_data: Dict) -> Dict[str, Any]:
        """
        AI分析失败时的备选基础分析
        
        参数:
            commit_data: 提交数据
            
        返回:
            基础分析结果
        """
        files_changed = commit_data.get('files_changed', [])
        file_stats = self._calculate_file_stats(files_changed)
        
        # 基于文件统计的简单风险评估
        total_files = len(files_changed)
        risk_level = 'low'
        if total_files > 15:
            risk_level = 'high'
        elif total_files > 5:
            risk_level = 'medium'
        
        return {
            'change_summary': [f"变更了 {total_files} 个文件"],
            'risk_level': risk_level,
            'risk_reasons': ['基于文件变更数量的基础评估'],
            'testing_scope': ['建议进行完整的回归测试'],
            'affected_components': ['未知组件'],
            'business_impact': '影响程度需要进一步评估',
            'deployment_notes': '请谨慎部署并做好回滚准备',
            'code_quality': {
                'complexity': 'unknown',
                'maintainability': 'unknown',
                'security_concerns': []
            },
            'file_stats': file_stats,
            'ai_confidence': 0.3,
            'analysis_type': 'fallback',
            'analysis_timestamp': int(time.time())
        }
    
    def _calculate_file_stats(self, files_changed: List[Dict]) -> Dict[str, int]:
        """
        计算文件变更统计信息
        
        参数:
            files_changed: 文件变更列表
            
        返回:
            文件统计字典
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


