"""配置加载模块"""

import yaml
import os
import sys
import re
from typing import Dict, Any, Optional


def _get_pyinstaller_dir() -> Optional[str]:
    """获取 PyInstaller 打包后的临时解压目录"""
    if getattr(sys, 'frozen', False):
        return sys._MEIPASS
    return None


class ConfigLoader:
    """配置加载器，支持环境变量替换

    配置加载优先级（从高到低）：
    1. 工作目录下的 config/*.yaml（外部覆盖，运维可直接修改）
    2. PyInstaller 打包内置的 config/*.yaml（编译时打入的默认配置）
    3. 开发模式下的 config/*.yaml（源码运行）
    """

    def __init__(self, config_dir: str = "config"):
        self.config_dir = config_dir
        self._pyinstaller_dir = _get_pyinstaller_dir()

    def _find_config_file(self, filename: str) -> str:
        """按优先级查找配置文件"""
        # 1. 工作目录外部配置（最高优先级，运维可修改）
        external_path = os.path.join(self.config_dir, filename)
        if os.path.isfile(external_path):
            return external_path

        # 2. PyInstaller 打包内置配置
        if self._pyinstaller_dir:
            bundled_path = os.path.join(self._pyinstaller_dir, self.config_dir, filename)
            if os.path.isfile(bundled_path):
                return bundled_path

        # 3. 兜底：返回外部路径（开发模式或报错）
        return external_path

    def load_settings(self) -> Dict[str, Any]:
        """加载系统配置"""
        path = self._find_config_file("settings.yaml")
        with open(path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f)
        return self._resolve_env_vars(config)

    def load_commands(self) -> Dict[str, Any]:
        """加载命令白名单"""
        path = self._find_config_file("commands.yaml")
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)["commands"]

    def load_verification(self) -> Dict[str, Any]:
        """加载验证阈值配置"""
        path = self._find_config_file("verification.yaml")
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def _resolve_env_vars(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """递归替换环境变量 ${VAR_NAME}"""
        if isinstance(config, dict):
            return {k: self._resolve_env_vars(v) for k, v in config.items()}
        elif isinstance(config, list):
            return [self._resolve_env_vars(item) for item in config]
        elif isinstance(config, str):
            return self._resolve_env_var(config)
        return config

    def _resolve_env_var(self, value: str) -> str:
        """替换字符串中的环境变量"""
        pattern = r'\$\{([^}]+)\}'
        matches = re.findall(pattern, value)
        for match in matches:
            env_value = os.environ.get(match, "")
            value = value.replace(f"${{{match}}}", env_value)
        return value