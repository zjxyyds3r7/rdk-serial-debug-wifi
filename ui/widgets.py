"""
自定义UI控件模块
提供应用程序中使用的自定义控件
"""
import tkinter as tk
from tkinter import ttk, scrolledtext
from datetime import datetime
from typing import Optional, Callable


class StatusIndicator(tk.Canvas):
    """状态指示灯控件"""

    def __init__(self, parent, size=20, **kwargs):
        """
        初始化状态指示灯

        Args:
            parent: 父容器
            size: 指示灯大小
            **kwargs: 其他参数
        """
        super().__init__(parent, width=size, height=size, **kwargs)
        self.size = size
        self.center = size // 2
        self.radius = (size // 2) - 2
        self.current_color = "gray"
        self.draw()

    def draw(self) -> None:
        """绘制指示灯"""
        self.delete("all")
        self.create_oval(
            2, 2, self.size - 2, self.size - 2,
            fill=self.current_color,
            outline="gray40"
        )

        # 添加高光效果
        self.create_oval(
            self.center - self.radius // 2,
            self.center - self.radius // 2,
            self.center + self.radius // 4,
            self.center + self.radius // 4,
            fill="white",
            outline="",
            stipple="gray50"
        )

    def set_status(self, status: str) -> None:
        """
        设置状态

        Args:
            status: 状态 ('connected', 'disconnected', 'error', 'busy')
        """
        color_map = {
            "connected": "#00ff00",  # 绿色
            "disconnected": "gray",   # 灰色
            "error": "#ff0000",       # 红色
            "busy": "#ffaa00"         # 橙色
        }
        self.current_color = color_map.get(status, "gray")
        self.draw()


class LogViewer(scrolledtext.ScrolledText):
    """日志查看器控件"""

    # 定义日志类型和对应颜色
    LOG_TYPES = {
        "send": "#0066cc",      # 蓝色 - 发送
        "receive": "#009900",   # 绿色 - 接收
        "error": "#cc0000",     # 红色 - 错误
        "info": "#666666",      # 灰色 - 信息
        "success": "#00aa00",   # 深绿色 - 成功
        "warning": "#cc6600"    # 橙色 - 警告
    }

    def __init__(self, parent, **kwargs):
        """
        初始化日志查看器

        Args:
            parent: 父容器
            **kwargs: 其他参数
        """
        super().__init__(
            parent,
            wrap=tk.WORD,
            font=("Consolas", 9),
            **kwargs
        )

        # 配置文本标签
        self._configure_tags()

        # 设置为只读
        self.configure(state="disabled")

    def _configure_tags(self) -> None:
        """配置文本标签颜色"""
        for log_type, color in self.LOG_TYPES.items():
            self.tag_config(log_type, foreground=color)
        self.tag_config("timestamp", foreground="#888888")

    def log(
        self,
        message: str,
        log_type: str = "info",
        show_timestamp: bool = True
    ) -> None:
        """
        添加日志

        Args:
            message: 日志消息
            log_type: 日志类型 ('send', 'receive', 'error', 'info', 'success', 'warning')
            show_timestamp: 是否显示时间戳
        """
        self.configure(state="normal")

        # 添加时间戳
        if show_timestamp:
            timestamp = datetime.now().strftime("%H:%M:%S")
            self.insert(tk.END, f"[{timestamp}] ", "timestamp")

        # 添加消息
        self.insert(tk.END, message + "\n", log_type)

        # 自动滚动到底部
        self.see(tk.END)

        # 限制行数
        self._limit_lines()

        self.configure(state="disabled")

    def _limit_lines(self, max_lines: int = 1000) -> None:
        """
        限制日志行数

        Args:
            max_lines: 最大行数
        """
        line_count = int(self.index("end-1c").split(".")[0])
        if line_count > max_lines:
            delete_lines = line_count - max_lines
            self.delete(1.0, f"{delete_lines + 1}.0")

    def clear(self) -> None:
        """清空日志"""
        self.configure(state="normal")
        self.delete(1.0, tk.END)
        self.configure(state="disabled")

    def get_text(self) -> str:
        """
        获取所有日志文本

        Returns:
            日志文本内容
        """
        return self.get(1.0, tk.END)


class PasswordEntry(ttk.Entry):
    """带显示/隐藏功能的密码输入框"""

    def __init__(self, parent, show="*", **kwargs):
        """
        初始化密码输入框

        Args:
            parent: 父容器
            show: 隐藏字符
            **kwargs: 其他参数
        """
        self._password = ""
        super().__init__(parent, show=show, **kwargs)
        self._show_char = show

    def get_password(self) -> str:
        """
        获取实际密码

        Returns:
            密码字符串
        """
        # 直接获取输入框的内容
        return self.get()

    def set_password(self, password: str) -> None:
        """
        设置密码

        Args:
            password: 密码字符串
        """
        self._password = password
        self.delete(0, tk.END)
        self.insert(0, password)

    def clear(self) -> None:
        """清空密码"""
        self._password = ""
        self.delete(0, tk.END)


class IPAddressEntry(ttk.Frame):
    """IP地址输入框"""

    def __init__(self, parent, **kwargs):
        """
        初始化IP地址输入框

        Args:
            parent: 父容器
            **kwargs: 其他参数
        """
        super().__init__(parent, **kwargs)

        self.entries = []
        self.dots = []

        # 创建4个输入框和3个点
        for i in range(4):
            if i > 0:
                dot = ttk.Label(self, text=".")
                dot.pack(side=tk.LEFT)
                self.dots.append(dot)

            entry = ttk.Entry(self, width=3, justify=tk.CENTER)
            entry.pack(side=tk.LEFT, padx=1)
            self.entries.append(entry)

            # 限制只能输入数字和最多3位
            entry.bind("<KeyPress>", self._on_key_press)
            entry.bind("<KeyRelease>", self._on_key_release)

    def _on_key_press(self, event) -> None:
        """限制只能输入数字和删除键"""
        if event.char.isdigit() or event.keysym in (
            "BackSpace", "Delete", "Left", "Right", "Tab", "Return"
        ):
            return None
        return "break"

    def _on_key_release(self, event) -> None:
        """处理自动跳转和值限制"""
        entry = event.widget
        value = entry.get()

        # 限制每个段不超过255
        if value and int(value) > 255:
            entry.delete(0, tk.END)
            entry.insert(0, "255")

        # 自动跳到下一个输入框
        if len(value) == 3:
            index = self.entries.index(entry)
            if index < 3:
                self.entries[index + 1].focus_set()

    def get(self) -> str:
        """
        获取IP地址字符串

        Returns:
            IP地址 (如 "192.168.1.1")
        """
        parts = [e.get() or "0" for e in self.entries]
        return ".".join(parts)

    def set(self, ip: str) -> None:
        """
        设置IP地址

        Args:
            ip: IP地址字符串 (如 "192.168.1.1")
        """
        parts = ip.split(".")
        for i, entry in enumerate(self.entries):
            entry.delete(0, tk.END)
            if i < len(parts):
                entry.insert(0, parts[i])

    def clear(self) -> None:
        """清空所有输入框"""
        for entry in self.entries:
            entry.delete(0, tk.END)


class CollapsibleFrame(ttk.Frame):
    """可折叠的面板"""

    def __init__(self, parent, title: str, collapsed: bool = False, **kwargs):
        """
        初始化可折叠面板

        Args:
            parent: 父容器
            title: 面板标题
            collapsed: 是否默认折叠
            **kwargs: 其他参数
        """
        super().__init__(parent, **kwargs)

        self._collapsed = collapsed
        self._content_visible = not collapsed

        # 标题栏
        self._header = ttk.Frame(self)
        self._header.pack(fill=tk.X, padx=5, pady=2)

        # 展开/折叠按钮
        self._toggle_btn = ttk.Label(
            self._header,
            text="▼" if not collapsed else "▶",
            cursor="hand2"
        )
        self._toggle_btn.pack(side=tk.LEFT, padx=(0, 5))
        self._toggle_btn.bind("<Button-1>", self._toggle)

        # 标题
        self._title_label = ttk.Label(self._header, text=title, font=("", 10, "bold"))
        self._title_label.pack(side=tk.LEFT)

        # 内容区域
        self._content = ttk.Frame(self)
        if not collapsed:
            self._content.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

    def _toggle(self, event=None) -> None:
        """切换折叠状态"""
        self._collapsed = not self._collapsed

        if self._collapsed:
            self._toggle_btn.config(text="▶")
            self._content.forget()
        else:
            self._toggle_btn.config(text="▼")
            self._content.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

    def is_collapsed(self) -> bool:
        """是否折叠"""
        return self._collapsed

    def get_content(self) -> ttk.Frame:
        """获取内容框架"""
        return self._content


class ATCommandInput(ttk.Frame):
    """AT命令输入框"""

    def __init__(self, parent, send_callback: Callable[[str], None], **kwargs):
        """
        初始化AT命令输入框

        Args:
            parent: 父容器
            send_callback: 发送回调函数
            **kwargs: 其他参数
        """
        super().__init__(parent, **kwargs)
        self.send_callback = send_callback

        # 输入框
        self._entry = ttk.Entry(self)
        self._entry.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        self._entry.bind("<Return>", self._on_send)

        # 发送按钮
        self._send_btn = ttk.Button(self, text="发送", width=8, command=self._on_send)
        self._send_btn.pack(side=tk.LEFT)

    def _on_send(self, event=None) -> None:
        """发送命令"""
        command = self._entry.get().strip()
        if command and self.send_callback:
            self.send_callback(command)

    def set_command(self, command: str) -> None:
        """
        设置命令

        Args:
            command: 命令字符串
        """
        self._entry.delete(0, tk.END)
        self._entry.insert(0, command)

    def get_command(self) -> str:
        """
        获取命令

        Returns:
            命令字符串
        """
        return self._entry.get()

    def clear(self) -> None:
        """清空输入框"""
        self._entry.delete(0, tk.END)
