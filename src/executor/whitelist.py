"""命令白名单加载模块"""

from typing import Dict, Any, Optional, List
from src.config.loader import ConfigLoader


class WhitelistLoader:
    """命令白名单加载器"""

    def __init__(self):
        self.config_loader = ConfigLoader()
        self._whitelist: Dict[str, Any] = None

    def load(self) -> Dict[str, Any]:
        """加载白名单配置"""
        if self._whitelist is None:
            self._whitelist = self.config_loader.load_commands()
        return self._whitelist

    def get_command(self, name: str) -> Optional[Dict[str, Any]]:
        """获取指定命令配置"""
        whitelist = self.load()
        return whitelist.get(name)

    def exists(self, name: str) -> bool:
        """检查命令是否在白名单中"""
        return name in self.load()

    def get_all_commands(self) -> List[str]:
        """获取所有命令名称列表"""
        return list(self.load().keys())