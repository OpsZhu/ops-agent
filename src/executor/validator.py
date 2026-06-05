"""参数安全验证模块"""

import re
from typing import Dict, Any

# 扩展的字符黑名单
FORBIDDEN_CHARS = [
    ';', '|', '&', '$', '`', '>', '<', '\n', '\r', '\\',
    '(', ')', '{', '}', '[', ']', '!', '?', '*',
    '\x00', '\t',  # 控制字符
]

# 路径黑名单 - 禁止访问敏感文件
FORBIDDEN_PATHS = [
    '/etc/passwd', '/etc/shadow', '/etc/ssh',
    '/root/.ssh', '/root/.bash_history',
    '/home', '/proc', '/sys',
    '..', '~', '$HOME',
]


class SecurityError(Exception):
    """安全验证异常"""
    pass


class ParamValidator:
    """参数安全验证器"""

    def contains_forbidden_chars(self, value: str) -> bool:
        """检查是否包含危险字符"""
        for char in FORBIDDEN_CHARS:
            if char in value:
                return True
        return False

    def validate_value(self, value: Any, param_type: str, rules: Dict[str, Any] = None) -> bool:
        """验证参数值"""
        rules = rules or {}

        # URL 类型单独处理，不经过通用黑名单（查询字符串含 ? & 等合法字符）
        if param_type == "url":
            value_str = str(value)
            if not value_str.startswith(('http://', 'https://')):
                return False
            pattern = rules.get("pattern", r'^https?://[\w\.\-/:@%_+~#=]+(\?[\w\.\-/:@%_+~#=&]*)?$')
            return bool(re.match(pattern, value_str))

        # 字符黑名单检查（非 url 类型）
        if isinstance(value, str) and self.contains_forbidden_chars(value):
            return False

        # 类型验证
        if param_type == "alphanumeric":
            pattern = rules.get("pattern", "^[\w\-]+$")
            return bool(re.match(pattern, str(value)))

        elif param_type == "integer":
            if not isinstance(value, int):
                try:
                    value = int(value)
                except (ValueError, TypeError):
                    return False
            min_val = rules.get("min", 1)
            max_val = rules.get("max", 65535)
            return min_val <= value <= max_val

        elif param_type == "hostname" or param_type == "hostname_or_ip":
            pattern = rules.get("pattern", "^[\w\.\-]+$")
            return bool(re.match(pattern, str(value)))

        elif param_type == "ip_address":
            pattern = rules.get("pattern", "^[\d\.]+$")
            return bool(re.match(pattern, str(value)))

        elif param_type == "path" or param_type == "filepath":
            value_str = str(value)
            # 路径黑名单检查
            for forbidden in FORBIDDEN_PATHS:
                if forbidden in value_str:
                    return False
            # 不允许绝对路径访问敏感目录
            if value_str.startswith('/'):
                for forbidden in ['/etc/', '/root/', '/home/', '/proc/', '/sys/']:
                    if value_str.startswith(forbidden):
                        return False
            # 正则验证
            pattern = rules.get("pattern", "^[\w\-./]+$")
            return bool(re.match(pattern, value_str))

        return True

    def validate_params(self, params: Dict[str, Any], param_rules: Dict[str, Any]) -> bool:
        """验证所有参数"""
        # 参数数量限制
        if len(params) > len(param_rules):
            return False

        # 只允许定义的参数
        for param_name, value in params.items():
            if param_name not in param_rules:
                return False

            rule = param_rules[param_name]
            param_type = rule.get("type", "alphanumeric")

            if not self.validate_value(value, param_type, rule):
                return False

        return True