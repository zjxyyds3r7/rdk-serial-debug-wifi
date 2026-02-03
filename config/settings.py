"""
配置管理模块
负责保存和加载应用程序配置
"""
import json
import os
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, asdict


@dataclass
class SerialConfig:
    """串口配置"""
    port: str = ""
    baudrate: int = 115200
    bytesize: int = 8
    parity: str = 'N'
    stopbits: int = 1


@dataclass
class WiFiConfig:
    """WiFi配置"""
    ssid: str = ""
    password: str = ""
    use_dhcp: bool = True
    static_ip: str = ""
    subnet_mask: str = "255.255.255.0"
    gateway: str = ""
    dns: str = ""


@dataclass
class UISettings:
    """界面设置"""
    window_width: int = 900
    window_height: int = 700
    log_max_lines: int = 1000
    show_timestamp: bool = True
    font_family: str = "Consolas"
    font_size: int = 10


class SettingsManager:
    """配置管理器"""

    def __init__(self, config_file: str = "config/app_settings.json"):
        """
        初始化配置管理器

        Args:
            config_file: 配置文件路径
        """
        self.config_file = config_file
        self.serial_history: List[SerialConfig] = []
        self.wifi_history: List[WiFiConfig] = []
        self.ui_settings = UISettings()
        self.current_serial_config = SerialConfig()

        # 确保配置目录存在
        os.makedirs(os.path.dirname(config_file), exist_ok=True)

        # 加载配置
        self.load()

    def load(self) -> bool:
        """
        从文件加载配置

        Returns:
            是否加载成功
        """
        if not os.path.exists(self.config_file):
            return True  # 文件不存在不是错误

        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 加载串口历史
            if 'serial_history' in data:
                self.serial_history = [
                    SerialConfig(**item) for item in data['serial_history']
                ]

            # 加载WiFi历史
            if 'wifi_history' in data:
                self.wifi_history = [
                    WiFiConfig(**item) for item in data['wifi_history']
                ]

            # 加载界面设置
            if 'ui_settings' in data:
                self.ui_settings = UISettings(**data['ui_settings'])

            # 加载当前串口配置
            if 'current_serial_config' in data:
                self.current_serial_config = SerialConfig(**data['current_serial_config'])

            return True

        except Exception as e:
            print(f"加载配置失败: {e}")
            return False

    def save(self) -> bool:
        """
        保存配置到文件

        Returns:
            是否保存成功
        """
        try:
            data = {
                'serial_history': [asdict(item) for item in self.serial_history],
                'wifi_history': [asdict(item) for item in self.wifi_history],
                'ui_settings': asdict(self.ui_settings),
                'current_serial_config': asdict(self.current_serial_config)
            }

            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4, ensure_ascii=False)

            return True

        except Exception as e:
            print(f"保存配置失败: {e}")
            return False

    def add_serial_config(self, config: SerialConfig, max_history: int = 10) -> None:
        """
        添加串口配置到历史记录

        Args:
            config: 串口配置
            max_history: 最大历史记录数量
        """
        # 检查是否已存在
        for i, existing in enumerate(self.serial_history):
            if (existing.port == config.port and
                existing.baudrate == config.baudrate):
                # 移到最前面
                self.serial_history.pop(i)
                self.serial_history.insert(0, config)
                return

        # 添加到最前面
        self.serial_history.insert(0, config)

        # 限制历史记录数量
        if len(self.serial_history) > max_history:
            self.serial_history = self.serial_history[:max_history]

        self.current_serial_config = config

    def add_wifi_config(self, config: WiFiConfig, max_history: int = 10) -> None:
        """
        添加WiFi配置到历史记录

        Args:
            config: WiFi配置
            max_history: 最大历史记录数量
        """
        # 检查是否已存在
        for i, existing in enumerate(self.wifi_history):
            if existing.ssid == config.ssid:
                # 移到最前面
                self.wifi_history.pop(i)
                self.wifi_history.insert(0, config)
                return

        # 添加到最前面
        self.wifi_history.insert(0, config)

        # 限制历史记录数量
        if len(self.wifi_history) > max_history:
            self.wifi_history = self.wifi_history[:max_history]

    def get_serial_history_ports(self) -> List[str]:
        """
        获取历史串口端口列表

        Returns:
            串口端口列表
        """
        return [config.port for config in self.serial_history]

    def get_wifi_history_ssids(self) -> List[str]:
        """
        获取历史WiFi SSID列表

        Returns:
            SSID列表
        """
        return [config.ssid for config in self.wifi_history if config.ssid]

    def get_wifi_config_by_ssid(self, ssid: str) -> Optional[WiFiConfig]:
        """
        根据SSID获取WiFi配置

        Args:
            ssid: WiFi名称

        Returns:
            WiFi配置，如果不存在返回None
        """
        for config in self.wifi_history:
            if config.ssid == ssid:
                return config
        return None

    def get_unique_baudrates(self) -> List[int]:
        """
        获取历史使用过的波特率列表（去重）

        Returns:
            波特率列表
        """
        baudrates = set(config.baudrate for config in self.serial_history)
        return sorted(baudrates, reverse=True)
