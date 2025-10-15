# Git 仓库配置示例
# 将此文件重命名为 config.py 并修改以下路径

# 默认的Git仓库路径
# 请将此路径修改为您要分析的Git仓库的绝对路径
DEFAULT_GIT_REPO_PATH = "/path/to/your/git/repository"

# 示例：
# DEFAULT_GIT_REPO_PATH = "/Users/username/projects/my-project"
# DEFAULT_GIT_REPO_PATH = "/home/user/workspace/project"

# 如果您有多个常用的仓库，可以在这里列出：
COMMON_REPOSITORIES = {
    "项目A": "/path/to/project-a",
    "项目B": "/path/to/project-b",
    "项目C": "/path/to/project-c",
}
