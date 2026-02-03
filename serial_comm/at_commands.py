"""
AT命令处理模块
提供可配置的AT命令发送、响应解析和重试机制
"""
import json
import os
import re
import time
from typing import Optional, List, Dict, Any, Tuple
from .serial_manager import SerialManager


class ATCommandHandler:
    """AT命令处理器"""

    # 默认AT命令模板
    DEFAULT_TEMPLATES = {
        "wifi_set": {
            "command": "AT+WIFI={ssid},{password}",
            "description": "设置WiFi SSID和密码",
            "response_pattern": r"OK|ERROR",
            "timeout": 5.0
        },
        "ip_config": {
            "command": "AT+IP={mode},{ip},{mask},{gateway}",
            "description": "配置IP地址（mode: 0=DHCP, 1=静态）",
            "response_pattern": r"OK|ERROR",
            "timeout": 5.0
        },
        "dhcp_enable": {
            "command": "AT+DHCP={enable}",
            "description": "启用/禁用DHCP（0=禁用, 1=启用）",
            "response_pattern": r"OK|ERROR",
            "timeout": 3.0
        },
        "save_config": {
            "command": "AT+SAVE",
            "description": "保存配置到Flash",
            "response_pattern": r"OK|ERROR",
            "timeout": 5.0
        },
        "reset_device": {
            "command": "AT+RESET",
            "description": "重启设备",
            "response_pattern": r"OK|ERROR",
            "timeout": 3.0
        },
        "get_status": {
            "command": "AT+STATUS?",
            "description": "获取设备状态",
            "response_pattern": r".+",
            "timeout": 3.0
        },
        "scan_wifi": {
            "command": "AT+SCAN",
            "description": "扫描WiFi网络",
            "response_pattern": r".+",
            "timeout": 15.0
        }
    }

    def __init__(self, serial_manager: SerialManager, config_path: Optional[str] = None):
        """
        初始化AT命令处理器

        Args:
            serial_manager: 串口管理器实例
            config_path: 自定义命令模板配置文件路径
        """
        self.serial_manager = serial_manager
        self.templates = self.DEFAULT_TEMPLATES.copy()
        self.last_response = ""
        self.response_buffer = []

        # 加载自定义配置
        if config_path and os.path.exists(config_path):
            self.load_templates(config_path)

    def load_templates(self, config_path: str) -> bool:
        """
        从JSON文件加载命令模板

        Args:
            config_path: 配置文件路径

        Returns:
            是否加载成功
        """
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                custom_templates = json.load(f)
                self.templates.update(custom_templates)
            return True

        except Exception as e:
            print(f"加载配置文件失败: {e}")
            return False

    def save_templates(self, config_path: str) -> bool:
        """
        保存当前命令模板到JSON文件

        Args:
            config_path: 配置文件路径

        Returns:
            是否保存成功
        """
        try:
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(self.templates, f, indent=4, ensure_ascii=False)
            return True

        except Exception as e:
            print(f"保存配置文件失败: {e}")
            return False

    def get_template(self, command_name: str) -> Optional[Dict[str, Any]]:
        """
        获取命令模板

        Args:
            command_name: 命令名称

        Returns:
            命令模板字典，如果不存在返回None
        """
        return self.templates.get(command_name)

    def list_templates(self) -> List[str]:
        """
        获取所有可用的命令模板名称

        Returns:
            命令名称列表
        """
        return list(self.templates.keys())

    def send_command(
        self,
        command: str,
        timeout: float = 5.0,
        wait_for_response: bool = True,
        retry_count: int = 0,
        retry_delay: float = 0.5
    ) -> Dict[str, Any]:
        """
        发送AT命令

        Args:
            command: 要发送的命令字符串
            timeout: 响应超时时间（秒）
            wait_for_response: 是否等待响应
            retry_count: 失败重试次数
            retry_delay: 重试延迟时间（秒）

        Returns:
            包含 success, response, error 的字典
        """
        if not self.serial_manager.is_open:
            return {
                "success": False,
                "response": "",
                "error": "串口未打开"
            }

        self.last_response = ""
        self.response_buffer = []

        # 添加换行符
        if not command.endswith(('\r', '\n')):
            command += '\r\n'

        for attempt in range(retry_count + 1):
            try:
                # 清空接收缓冲区
                self.serial_manager.clear_buffers()

                # 发送命令
                self.serial_manager.send_text(command)

                if not wait_for_response:
                    return {
                        "success": True,
                        "response": "",
                        "error": None
                    }

                # 等待响应
                response = self._wait_for_response(timeout)

                # 解析响应
                success, error_msg = self._parse_response(response)

                if success:
                    return {
                        "success": True,
                        "response": response,
                        "error": None
                    }
                elif attempt < retry_count:
                    time.sleep(retry_delay)
                    continue
                else:
                    return {
                        "success": False,
                        "response": response,
                        "error": error_msg
                    }

            except Exception as e:
                if attempt < retry_count:
                    time.sleep(retry_delay)
                    continue
                return {
                    "success": False,
                    "response": "",
                    "error": str(e)
                }

    def send_template_command(
        self,
        template_name: str,
        params: Dict[str, Any],
        **kwargs
    ) -> Dict[str, Any]:
        """
        使用模板发送命令

        Args:
            template_name: 模板名称
            params: 命令参数字典
            **kwargs: 传递给send_command的其他参数

        Returns:
            包含 success, response, error 的字典
        """
        template = self.get_template(template_name)
        if not template:
            return {
                "success": False,
                "response": "",
                "error": f"未找到命令模板: {template_name}"
            }

        try:
            # 格式化命令
            command = template["command"].format(**params)

            # 使用模板的默认超时
            if "timeout" not in kwargs:
                kwargs["timeout"] = template.get("timeout", 5.0)

            return self.send_command(command, **kwargs)

        except KeyError as e:
            return {
                "success": False,
                "response": "",
                "error": f"缺少参数: {e}"
            }

    def _wait_for_response(self, timeout: float) -> str:
        """
        等待响应数据

        Args:
            timeout: 超时时间（秒）

        Returns:
            接收到的响应字符串
        """
        start_time = time.time()
        response = ""

        while (time.time() - start_time) < timeout:
            data = self.serial_manager.get_received_data()
            if data:
                response += data
                self.response_buffer.append(data)

                # 检查是否有完整响应（包含OK或ERROR）
                if re.search(r'OK|ERROR', response, re.IGNORECASE):
                    break

            time.sleep(0.05)

        self.last_response = response
        return response

    def _parse_response(self, response: str) -> Tuple[bool, Optional[str]]:
        """
        解析响应结果

        Args:
            response: 响应字符串

        Returns:
            (是否成功, 错误信息)
        """
        if not response:
            return False, "无响应"

        # 检查是否有ERROR
        if re.search(r'ERROR', response, re.IGNORECASE):
            return False, "设备返回错误"

        # 检查是否有OK
        if re.search(r'OK', response, re.IGNORECASE):
            return True, None

        # 有数据但无明确状态
        if response.strip():
            return True, None

        return False, "无效响应"

    # ===== WiFi配置相关便捷方法 =====

    def set_wifi(self, ssid: str, password: str, **kwargs) -> Dict[str, Any]:
        """
        设置WiFi连接

        Args:
            ssid: WiFi名称
            password: WiFi密码
            **kwargs: 其他参数

        Returns:
            命令执行结果
        """
        return self.send_template_command(
            "wifi_set",
            {"ssid": ssid, "password": password},
            **kwargs
        )

    def set_static_ip(
        self,
        ip: str,
        mask: str = "255.255.255.0",
        gateway: str = "",
        **kwargs
    ) -> Dict[str, Any]:
        """
        设置静态IP

        Args:
            ip: IP地址
            mask: 子网掩码
            gateway: 网关地址
            **kwargs: 其他参数

        Returns:
            命令执行结果
        """
        return self.send_template_command(
            "ip_config",
            {"mode": 1, "ip": ip, "mask": mask, "gateway": gateway},
            **kwargs
        )

    def enable_dhcp(self, enable: bool = True, **kwargs) -> Dict[str, Any]:
        """
        启用/禁用DHCP

        Args:
            enable: 是否启用
            **kwargs: 其他参数

        Returns:
            命令执行结果
        """
        return self.send_template_command(
            "dhcp_enable",
            {"enable": 1 if enable else 0},
            **kwargs
        )

    def save_config(self, **kwargs) -> Dict[str, Any]:
        """
        保存配置

        Args:
            **kwargs: 其他参数

        Returns:
            命令执行结果
        """
        return self.send_template_command("save_config", {}, **kwargs)

    def reset_device(self, **kwargs) -> Dict[str, Any]:
        """
        重启设备

        Args:
            **kwargs: 其他参数

        Returns:
            命令执行结果
        """
        return self.send_template_command("reset_device", {}, **kwargs)

    def scan_wifi(self, **kwargs) -> Dict[str, Any]:
        """
        扫描WiFi网络

        Args:
            **kwargs: 其他参数

        Returns:
            命令执行结果
        """
        return self.send_template_command("scan_wifi", {}, **kwargs)

    def get_status(self, **kwargs) -> Dict[str, Any]:
        """
        获取设备状态

        Args:
            **kwargs: 其他参数

        Returns:
            命令执行结果
        """
        return self.send_template_command("get_status", {}, **kwargs)
