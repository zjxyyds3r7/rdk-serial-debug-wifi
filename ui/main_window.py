"""
主窗口模块
应用程序的主界面
"""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import sys
import os

# 添加父目录到路径以导入其他模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from serial_comm.serial_manager import SerialManager
from serial_comm.at_commands import ATCommandHandler
from config.settings import SettingsManager, SerialConfig, WiFiConfig
from ui.widgets import (
    StatusIndicator, LogViewer, PasswordEntry,
    IPAddressEntry, ATCommandInput, CollapsibleFrame
)


class MainWindow:
    """主窗口类"""

    def __init__(self):
        """初始化主窗口"""
        self.root = tk.Tk()
        self.root.title("串口WiFi配置工具")
        self.root.geometry("900x700")
        self.root.minsize(800, 600)

        # 初始化管理器
        self.serial_manager = SerialManager()
        self.at_handler = ATCommandHandler(
            self.serial_manager,
            "serial_comm/at_commands.json"
        )
        self.settings = SettingsManager()

        # 设置串口接收回调
        self.serial_manager.set_receive_callback(self._on_serial_receive)

        # WiFi扫描结果缓冲区
        self._scan_buffer = ""
        self._is_scanning = False

        # WiFi连接响应缓冲区
        self._connect_buffer = ""
        self._is_connecting = False

        # 获取IP响应缓冲区
        self._ip_buffer = ""
        self._is_getting_ip = False

        # 创建界面
        self._create_ui()
        self._refresh_ports()
        self._load_settings_to_ui()

        # 窗口关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)

    def _create_ui(self) -> None:
        """创建用户界面"""
        # 主容器
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 顶部串口配置区
        self._create_serial_config_section(main_frame)

        # 中间配置区（左右分栏）
        content_frame = ttk.Frame(main_frame)
        content_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 0))

        # 左侧WiFi配置
        self._create_wifi_config_section(content_frame)

        # 右侧操作按钮
        self._create_action_section(content_frame)

        # 底部日志区
        self._create_log_section(main_frame)

    def _create_serial_config_section(self, parent) -> None:
        """创建串口配置区域"""
        frame = ttk.LabelFrame(parent, text="串口配置", padding="10")
        frame.pack(fill=tk.X)

        # 配置网格
        for i in range(6):
            frame.columnconfigure(i, weight=1)

        # 串口选择
        ttk.Label(frame, text="串口:").grid(row=0, column=0, sticky=tk.W, padx=5)
        self._port_var = tk.StringVar()
        self._port_combo = ttk.Combobox(
            frame,
            textvariable=self._port_var,
            width=20,
            state="readonly"
        )
        self._port_combo.grid(row=0, column=1, sticky=tk.W, padx=5)

        # 刷新按钮
        ttk.Button(
            frame,
            text="刷新",
            width=8,
            command=self._refresh_ports
        ).grid(row=0, column=2, sticky=tk.W, padx=5)

        # 波特率
        ttk.Label(frame, text="波特率:").grid(row=0, column=3, sticky=tk.W, padx=5)
        self._baudrate_var = tk.StringVar(value="115200")
        baudrate_combo = ttk.Combobox(
            frame,
            textvariable=self._baudrate_var,
            values=[str(b) for b in SerialManager.get_common_baudrates()],
            width=10,
            state="readonly"
        )
        baudrate_combo.grid(row=0, column=4, sticky=tk.W, padx=5)

        # 打开/关闭按钮和状态指示灯
        button_frame = ttk.Frame(frame)
        button_frame.grid(row=0, column=5, sticky=tk.E, padx=5)

        self._open_btn = ttk.Button(
            button_frame,
            text="打开串口",
            command=self._toggle_serial
        )
        self._open_btn.pack(side=tk.LEFT, padx=(0, 10))

        self._status_indicator = StatusIndicator(button_frame)
        self._status_indicator.pack(side=tk.LEFT)

    def _create_wifi_config_section(self, parent) -> None:
        """创建WiFi配置区域"""
        frame = ttk.LabelFrame(parent, text="WiFi配置", padding="10")
        frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

        # SSID
        ssid_frame = ttk.Frame(frame)
        ssid_frame.pack(fill=tk.X, pady=5)
        ttk.Label(ssid_frame, text="SSID:", width=12).pack(side=tk.LEFT)
        self._ssid_var = tk.StringVar()
        self._ssid_entry = ttk.Combobox(
            ssid_frame,
            textvariable=self._ssid_var,
            width=25
        )
        self._ssid_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # 密码
        pwd_frame = ttk.Frame(frame)
        pwd_frame.pack(fill=tk.X, pady=5)
        ttk.Label(pwd_frame, text="密码:", width=12).pack(side=tk.LEFT)
        self._password_entry = PasswordEntry(pwd_frame, width=25, show="*")
        self._password_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)

        # 显示密码复选框
        self._show_pwd_var = tk.BooleanVar()
        ttk.Checkbutton(
            pwd_frame,
            text="显示",
            variable=self._show_pwd_var,
            command=self._toggle_password_visibility
        ).pack(side=tk.LEFT, padx=(5, 0))

    def _create_action_section(self, parent) -> None:
        """创建操作按钮区域"""
        frame = ttk.LabelFrame(parent, text="操作", padding="10")
        frame.pack(side=tk.RIGHT, fill=tk.Y, padx=(5, 0))

        # 按钮样式
        btn_width = 15

        # 1. 扫描WiFi
        ttk.Button(
            frame,
            text="扫描WiFi",
            width=btn_width,
            command=self._scan_wifi
        ).pack(pady=5)

        # 2. 连接WiFi (原发送WiFi配置)
        ttk.Button(
            frame,
            text="连接WiFi",
            width=btn_width,
            command=self._send_wifi_config
        ).pack(pady=5)

        # 3. 重启设备
        ttk.Button(
            frame,
            text="重启设备",
            width=btn_width,
            command=self._reset_device
        ).pack(pady=5)

        # 4. 获取IP
        ttk.Button(
            frame,
            text="获取IP",
            width=btn_width,
            command=self._get_ip
        ).pack(pady=5)

        # 5. 清空日志
        ttk.Button(
            frame,
            text="清空日志",
            width=btn_width,
            command=self._clear_log
        ).pack(pady=5)

    def _create_log_section(self, parent) -> None:
        """创建日志区域（可折叠）"""
        # 使用CollapsibleFrame创建可折叠的日志区域，默认折叠
        self._log_frame = CollapsibleFrame(parent, title="日志 & 命令", collapsed=True)
        self._log_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 0))

        content = self._log_frame.get_content()

        # 顶部工具栏（保存日志按钮）
        toolbar = ttk.Frame(content)
        toolbar.pack(fill=tk.X, pady=(0, 5))

        ttk.Button(
            toolbar,
            text="保存日志",
            width=10,
            command=self._save_log
        ).pack(side=tk.RIGHT)

        # 日志查看器
        self._log_viewer = LogViewer(content, height=15)
        self._log_viewer.pack(fill=tk.BOTH, expand=True)

        # Shell命令输入区
        input_frame = ttk.Frame(content)
        input_frame.pack(fill=tk.X, pady=(10, 0))

        ttk.Label(input_frame, text="Shell命令:").pack(side=tk.LEFT)
        self._at_input = ATCommandInput(
            input_frame,
            send_callback=self._send_raw_at_command
        )
        self._at_input.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(5, 0))

    # ===== 事件处理方法 =====

    def _refresh_ports(self) -> None:
        """刷新可用串口列表"""
        ports = self.serial_manager.get_available_ports()
        port_list = [p['device'] for p in ports]

        # 添加历史端口
        for port in self.settings.get_serial_history_ports():
            if port not in port_list:
                port_list.append(port)

        self._port_combo['values'] = port_list

        # 如果有保存的端口，选中它
        if self.settings.current_serial_config.port:
            if self.settings.current_serial_config.port in port_list:
                self._port_var.set(self.settings.current_serial_config.port)
        elif port_list:
            self._port_var.set(port_list[0])

    def _toggle_serial(self) -> None:
        """切换串口打开/关闭状态"""
        if self.serial_manager.is_open:
            # 关闭串口
            self.serial_manager.close_port()
            self._open_btn.config(text="打开串口")
            self._status_indicator.set_status("disconnected")
            self._log_viewer.log("串口已关闭", "info")

            # 禁用配置操作
            self._set_action_buttons_state(tk.DISABLED)

        else:
            # 打开串口
            port = self._port_var.get()
            if not port:
                messagebox.showwarning("警告", "请选择串口")
                return

            try:
                baudrate = int(self._baudrate_var.get())
                success = self.serial_manager.open_port(port, baudrate)

                if success:
                    self._open_btn.config(text="关闭串口")
                    self._status_indicator.set_status("connected")
                    self._log_viewer.log(f"串口已打开: {port} @ {baudrate}", "success")

                    # 自动登录
                    self._auto_login()

                    # 保存配置
                    serial_config = SerialConfig(
                        port=port,
                        baudrate=baudrate
                    )
                    self.settings.add_serial_config(serial_config)

                    # 启用配置操作
                    self._set_action_buttons_state(tk.NORMAL)

            except Exception as e:
                messagebox.showerror("错误", f"无法打开串口: {e}")
                self._log_viewer.log(f"打开串口失败: {e}", "error")

    def _set_action_buttons_state(self, state) -> None:
        """设置操作按钮状态"""
        # 这里可以通过保存按钮引用来实现启用/禁用
        pass

    def _auto_login(self) -> None:
        """自动登录到设备 - 直接发送两次 root"""
        import time

        try:
            self._log_viewer.log("正在自动登录...", "info")
            time.sleep(0.3)

            # 第一次发送 root (用户名)
            self.serial_manager.send_text("root\n")
            self._log_viewer.log("发送用户名: root", "send")
            time.sleep(0.3)

            # 第二次发送 root (密码)
            self.serial_manager.send_text("root\n")
            self._log_viewer.log("发送密码: ****", "send")

            time.sleep(0.5)
            self._log_viewer.log("登录完成", "success")

        except Exception as e:
            self._log_viewer.log(f"自动登录失败: {e}", "warning")

    def _on_serial_receive(self, data: str) -> None:
        """串口接收数据回调"""
        import re
        import threading

        if data.strip():
            self._log_viewer.log(data.strip(), "receive")

            # 如果正在扫描，累积数据并尝试解析SSID
            if self._is_scanning:
                self._scan_buffer += data
                # 检查是否包含命令提示符（扫描结束标志）
                # 命令提示符格式: root@hostname:~# 或 root@hostname:~#
                # 使用更严格的模式匹配命令提示符
                if re.search(r'root@\S+:\s*~#?\s*$', self._scan_buffer, re.MULTILINE):
                    self._parse_wifi_scan_result()

            # 如果正在连接WiFi，累积响应并检查结果
            if self._is_connecting:
                self._connect_buffer += data.lower()  # 转为小写方便匹配
                # 检查是否包含成功或失败标志
                if 'successfully' in self._connect_buffer or 'failed' in self._connect_buffer:
                    self._parse_connect_result()
                # 或者检测到命令提示符也认为连接完成
                elif re.search(r'root@\S+:\s*~#?\s*$', data):
                    # 延时检查，确保已经接收到完整响应
                    def check_delayed():
                        import time
                        time.sleep(0.5)
                        if self._is_connecting:
                            self._parse_connect_result()
                    threading.Thread(target=check_delayed, daemon=True).start()

            # 如果正在获取IP，累积响应
            if self._is_getting_ip:
                self._ip_buffer += data
                # 检测到命令提示符认为接收完成
                if re.search(r'root@\S+:\s*~#?\s*$', self._ip_buffer, re.MULTILINE):
                    self._parse_ip_result()

    def _parse_wifi_scan_result(self) -> None:
        """解析WiFi扫描结果，提取SSID并更新下拉框"""
        import re

        # 检测扫描结果结束标志（命令提示符，如 root@xxx:~#）
        if re.search(r'root@\S+:\s*~#?\s*$', self._scan_buffer, re.MULTILINE):
            self._is_scanning = False

            self._log_viewer.log("=== 开始解析WiFi扫描结果 ===", "info")

            # 解析SSID
            ssids = set()
            data = self._scan_buffer

            # 移除各种控制序列
            # 移除ANSI颜色码
            data = re.sub(r'\x1b\[[0-9;]*m', '', data)
            # 移除终端控制序列如 [?2004l, [?2004h, [K 等
            data = re.sub(r'\[\?[0-9;]*[a-zA-Z]', '', data)
            data = re.sub(r'\[K', '', data)
            data = re.sub(r'\[2004[hl]', '', data)

            # 移除时间戳，合并行
            lines = []
            for line in data.split('\n'):
                # 如果这一行以时间戳开头，移除时间戳
                if re.search(r'^\[\d{2}:\d{2}:\d{2}\]', line):
                    clean_line = re.sub(r'^\[\d{2}:\d{2}:\d{2}\]\s*', '', line)
                    # 尝试合并到上一行
                    if lines and not lines[-1].strip().endswith(('Infra', 'Ad-Hoc', 'WPA1', 'WPA2')):
                        lines[-1] += ' ' + clean_line
                    else:
                        lines.append(clean_line)
                else:
                    lines.append(line)

            # 将所有行连接成一个大的字符串，然后重新分割
            # 这样可以处理因为传输而被拆分的行
            full_text = ' '.join(lines)

            # 使用正则直接匹配 BSSID + SSID + Infra 的模式
            # 这种方式可以跨越换行符匹配
            pattern = r'([0-9A-Fa-f:]{17})\s+([^\[]*?\S)\s*(?:\[?\d+m)?\s*I\s*n\s*f\s*r\s*a'
            matches = re.finditer(pattern, full_text)

            for match in matches:
                ssid = match.group(2).strip()
                # 过滤掉无意义的内容
                if ssid and ssid not in ['Infra', 'Ad-Hoc', 'Mode', 'Mbit/s', 'BSSID', 'SSID', 'IN-USE']:
                    # 进一步验证SSID是否合理（不能是纯数字或特定模式）
                    if not re.match(r'^\d+$', ssid) and len(ssid) > 1:
                        ssids.add(ssid)
                        self._log_viewer.log(f"✓ 确认SSID: {ssid}", "success")

            self._log_viewer.log(f"=== 解析完成，共找到 {len(ssids)} 个SSID ===", "info")

            # 更新SSID下拉框（清空之前的，只显示本次扫描到的）
            if ssids:
                self._ssid_entry['values'] = list(ssids)
                self._log_viewer.log(f"下拉框已更新: {list(ssids)}", "success")

                # 弹出提示框
                messagebox.showinfo("扫描完成", f"共扫描到 {len(ssids)} 个WiFi热点")

            # 清空缓冲区
            self._scan_buffer = ""

    def _parse_connect_result(self) -> None:
        """解析WiFi连接结果"""
        self._is_connecting = False

        if 'successfully' in self._connect_buffer:
            self._status_indicator.set_status("connected")
            self._log_viewer.log("✓ WiFi连接成功！", "success")
            messagebox.showinfo("连接成功", "WiFi已成功连接！")
        elif 'failed' in self._connect_buffer:
            self._status_indicator.set_status("error")
            self._log_viewer.log("✗ WiFi连接失败！", "error")
            messagebox.showerror("连接失败", "WiFi连接失败，请检查SSID和密码是否正确！")
        else:
            # 没有明确的成功或失败标志
            self._status_indicator.set_status("connected")
            self._log_viewer.log("WiFi连接命令已发送，请手动检查连接状态", "info")
            messagebox.showinfo("提示", "WiFi连接命令已发送，请手动检查连接状态")

        # 清空缓冲区
        self._connect_buffer = ""

    def _toggle_password_visibility(self) -> None:
        """切换密码显示/隐藏"""
        if self._show_pwd_var.get():
            self._password_entry.config(show="")
        else:
            self._password_entry.config(show="*")

    # ===== WiFi配置操作 =====

    def _send_wifi_config(self) -> None:
        """连接WiFi"""
        import time
        if not self.serial_manager.is_open:
            messagebox.showwarning("警告", "请先打开串口")
            return

        ssid = self._ssid_var.get().strip()
        password = self._password_entry.get_password()

        if not ssid:
            messagebox.showwarning("警告", "请输入WiFi SSID")
            return

        try:
            self._status_indicator.set_status("busy")
            self._log_viewer.log(f"正在连接WiFi: SSID={ssid}", "send")

            # 清空连接缓冲区并设置连接标志
            self._connect_buffer = ""
            self._is_connecting = True

            # 发送 wifi_connect 命令
            command = f'sudo wifi_connect "{ssid}" "{password}"'
            self.serial_manager.send_text(command + "\n")
            self._log_viewer.log(f"发送命令: {command}", "send")

            # 不再保存WiFi历史记录

        except Exception as e:
            self._log_viewer.log(f"连接WiFi失败: {e}", "error")
            self._status_indicator.set_status("error")
            self._is_connecting = False

    def _send_ip_config(self) -> None:
        """发送IP配置"""
        ip = self._ip_entry.get()
        mask = self._mask_entry.get()
        gateway = self._gateway_entry.get()

        self._log_viewer.log(f"配置静态IP: {ip}, {mask}, {gateway}", "send")

        result = self.at_handler.set_static_ip(ip, mask, gateway)

        if result['success']:
            self._log_viewer.log(f"IP配置成功\n{result['response']}", "success")
        else:
            self._log_viewer.log(f"IP配置失败: {result['error']}", "error")

    def _save_config(self) -> None:
        """保存配置到设备"""
        if not self.serial_manager.is_open:
            messagebox.showwarning("警告", "请先打开串口")
            return

        try:
            self._status_indicator.set_status("busy")
            self._log_viewer.log("保存配置到设备...", "send")

            result = self.at_handler.save_config()

            if result['success']:
                self._log_viewer.log(f"配置已保存\n{result['response']}", "success")
            else:
                self._log_viewer.log(f"保存失败: {result['error']}", "error")

            self._status_indicator.set_status("connected")

        except Exception as e:
            self._log_viewer.log(f"保存配置失败: {e}", "error")
            self._status_indicator.set_status("error")

    def _reset_device(self) -> None:
        """重启设备 - 发送reboot命令"""
        if not self.serial_manager.is_open:
            messagebox.showwarning("警告", "请先打开串口")
            return

        if not messagebox.askyesno("确认", "确定要重启设备吗？"):
            return

        try:
            self._status_indicator.set_status("busy")
            self._log_viewer.log("发送reboot命令...", "send")

            # 发送reboot命令
            self.serial_manager.send_text("reboot\n")
            self._log_viewer.log("发送: reboot", "send")

            self._status_indicator.set_status("connected")
            self._log_viewer.log("重启命令已发送", "success")

        except Exception as e:
            self._log_viewer.log(f"发送reboot命令失败: {e}", "error")
            self._status_indicator.set_status("error")

    def _get_ip(self) -> None:
        """获取IP地址"""
        if not self.serial_manager.is_open:
            messagebox.showwarning("警告", "请先打开串口")
            return

        try:
            self._status_indicator.set_status("busy")
            self._log_viewer.log("获取IP地址...", "send")

            # 清空之前的IP响应缓冲区并设置标志
            self._ip_buffer = ""
            self._is_getting_ip = True

            # 发送ifconfig命令
            self.serial_manager.send_text("ifconfig\n")
            self._log_viewer.log("发送: ifconfig", "send")

        except Exception as e:
            self._log_viewer.log(f"获取IP失败: {e}", "error")
            self._status_indicator.set_status("error")
            self._is_getting_ip = False

    def _parse_ip_result(self) -> None:
        """解析IP地址结果"""
        import re

        self._is_getting_ip = False

        # 使用累积的响应数据
        response = self._ip_buffer
        self._log_viewer.log(f"接收到响应: {len(response)} 字符", "info")

        # 解析IP地址
        ip_info = self._parse_ifconfig(response)

        # 显示结果
        if ip_info:
            result_text = "网络接口信息:\n\n"
            for interface, info in ip_info.items():
                result_text += f"【{interface}】\n"
                if info['ip']:
                    result_text += f"  IP地址: {info['ip']}\n"
                if info['netmask']:
                    result_text += f"  子网掩码: {info['netmask']}\n"
                if info['mac']:
                    result_text += f"  MAC地址: {info['mac']}\n"
                result_text += "\n"

            self._log_viewer.log(result_text.strip(), "success")
            messagebox.showinfo("IP地址信息", result_text.strip())
        else:
            self._log_viewer.log("未能解析到IP地址信息", "warning")
            messagebox.showinfo("提示", "未能解析到IP地址信息\n\n请检查:\n1. 设备是否已连接网络\n2. ifconfig命令是否可用")

        self._status_indicator.set_status("connected")

        # 清空缓冲区
        self._ip_buffer = ""

    def _parse_ifconfig(self, output: str) -> dict:
        """解析ifconfig输出"""
        import re

        interfaces = {}

        # 移除ANSI颜色码和控制序列
        output = re.sub(r'\x1b\[[0-9;]*m', '', output)
        output = re.sub(r'\[\?[0-9;]*[a-zA-Z]', '', output)
        output = re.sub(r'\[K', '', output)

        # 移除时间戳（如果有）
        output = re.sub(r'\[\d{2}:\d{2}:\d{2}\]\s*', '', output)

        lines = output.split('\n')

        current_interface = None

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # 检查是否是新的接口开始
            # 格式: eth0: flags=... 或 wlan0: flags=...
            match = re.match(r'^(\w+(?:\d+)?(?:\.\d+)?):\s+flags=', line)
            if match:
                current_interface = match.group(1)
                interfaces[current_interface] = {
                    'ip': '',
                    'netmask': '',
                    'mac': ''
                }
                # 检查当前行是否已经有IP地址
                ip_match = re.search(r'inet\s+(\d+\.\d+\.\d+\.\d+)', line)
                if ip_match:
                    interfaces[current_interface]['ip'] = ip_match.group(1)
                # 检查子网掩码
                netmask_match = re.search(r'netmask\s+(\d+\.\d+\.\d+\.\d+)', line)
                if netmask_match:
                    interfaces[current_interface]['netmask'] = netmask_match.group(1)
                # 检查MAC地址
                mac_match = re.search(r'ether\s+([0-9A-Fa-f:]{17})', line)
                if mac_match:
                    interfaces[current_interface]['mac'] = mac_match.group(1)
                continue

            # 如果有当前接口，解析其信息（缩进的信息行）
            if current_interface and current_interface in interfaces:
                # 解析IP地址: inet 192.168.1.100
                if not interfaces[current_interface]['ip']:
                    ip_match = re.search(r'inet\s+(\d+\.\d+\.\d+\.\d+)', line)
                    if ip_match:
                        interfaces[current_interface]['ip'] = ip_match.group(1)

                # 解析子网掩码: netmask 255.255.255.0
                if not interfaces[current_interface]['netmask']:
                    netmask_match = re.search(r'netmask\s+(\d+\.\d+\.\d+\.\d+)', line)
                    if netmask_match:
                        interfaces[current_interface]['netmask'] = netmask_match.group(1)

                # 解析MAC地址: ether 00:11:22:33:44:55
                if not interfaces[current_interface]['mac']:
                    mac_match = re.search(r'ether\s+([0-9A-Fa-f:]{17})', line)
                    if mac_match:
                        interfaces[current_interface]['mac'] = mac_match.group(1)

        # 只返回有IP地址的接口
        result = {}
        for iface, info in interfaces.items():
            # 过滤掉没有IP的接口（只保留有IPv4地址的）
            if info['ip'] and not info['ip'].startswith('127.'):
                result[iface] = info

        return result

    def _scan_wifi(self) -> None:
        """扫描WiFi网络"""
        import time
        if not self.serial_manager.is_open:
            messagebox.showwarning("警告", "请先打开串口")
            return

        try:
            self._status_indicator.set_status("busy")
            self._log_viewer.log("扫描WiFi网络...", "send")

            # 清空扫描缓冲区并设置扫描标志
            self._scan_buffer = ""
            self._is_scanning = True

            # 先发送 rescan 命令
            self.serial_manager.send_text("sudo nmcli device wifi rescan\n")
            self._log_viewer.log("发送: sudo nmcli device wifi rescan", "send")

            time.sleep(2)  # 等待扫描完成

            # 发送 list 命令显示扫描结果
            self.serial_manager.send_text("sudo nmcli device wifi list\n")
            self._log_viewer.log("发送: sudo nmcli device wifi list", "send")

            self._status_indicator.set_status("connected")
            self._log_viewer.log("扫描命令已发送，正在解析结果...", "info")

        except Exception as e:
            self._log_viewer.log(f"扫描失败: {e}", "error")
            self._status_indicator.set_status("error")
            self._is_scanning = False

    def _get_status(self) -> None:
        """获取设备状态"""
        if not self.serial_manager.is_open:
            messagebox.showwarning("警告", "请先打开串口")
            return

        try:
            self._status_indicator.set_status("busy")
            self._log_viewer.log("获取设备状态...", "send")

            result = self.at_handler.get_status()

            if result['success']:
                self._log_viewer.log(f"设备状态:\n{result['response']}", "success")
            else:
                self._log_viewer.log(f"获取状态失败: {result['error']}", "error")

            self._status_indicator.set_status("connected")

        except Exception as e:
            self._log_viewer.log(f"获取状态失败: {e}", "error")
            self._status_indicator.set_status("error")

    def _send_raw_at_command(self, command: str) -> None:
        """发送原始shell命令"""
        if not self.serial_manager.is_open:
            messagebox.showwarning("警告", "请先打开串口")
            return

        try:
            self._log_viewer.log(f"发送: {command}", "send")
            self.serial_manager.send_text(command + "\n")

        except Exception as e:
            self._log_viewer.log(f"发送命令失败: {e}", "error")

    def _clear_log(self) -> None:
        """清空日志"""
        self._log_viewer.clear()

    def _save_log(self) -> None:
        """保存日志到文件"""
        from datetime import datetime

        log_content = self._log_viewer.get_text().strip()
        if not log_content:
            messagebox.showinfo("提示", "日志内容为空，无需保存")
            return

        # 生成默认文件名（使用当前时间）
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_filename = f"serial_log_{timestamp}.txt"

        # 弹出保存对话框
        file_path = filedialog.asksaveasfilename(
            title="保存日志",
            defaultextension=".txt",
            initialfile=default_filename,
            filetypes=[
                ("文本文件", "*.txt"),
                ("日志文件", "*.log"),
                ("所有文件", "*.*")
            ]
        )

        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.write(log_content)
                messagebox.showinfo("成功", f"日志已保存到:\n{file_path}")
                self._log_viewer.log(f"日志已保存到: {file_path}", "info")
            except Exception as e:
                messagebox.showerror("错误", f"保存日志失败:\n{e}")

    def _load_settings_to_ui(self) -> None:
        """加载设置到界面"""
        # 加载波特率历史
        if self.settings.current_serial_config.baudrate:
            self._baudrate_var.set(str(self.settings.current_serial_config.baudrate))

    def _on_closing(self) -> None:
        """窗口关闭事件处理"""
        if self.serial_manager.is_open:
            self.serial_manager.close_port()

        self.settings.save()
        self.root.destroy()

    def run(self) -> None:
        """运行应用程序"""
        self.root.mainloop()


def main():
    """主函数"""
    app = MainWindow()
    app.run()


if __name__ == "__main__":
    main()
