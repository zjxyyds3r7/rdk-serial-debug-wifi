"""
串口管理模块
提供串口检测、打开、关闭和数据收发功能
"""
import serial
import serial.tools.list_ports
import threading
import queue
from typing import Optional, Callable, List


class SerialManager:
    """串口管理类"""

    def __init__(self):
        self.serial_port: Optional[serial.Serial] = None
        self.is_open = False
        self.receive_thread: Optional[threading.Thread] = None
        self.receive_queue = queue.Queue()
        self.receive_callback: Optional[Callable] = None
        self._stop_receiving = False

    @staticmethod
    def get_available_ports() -> List[dict]:
        """
        获取可用串口列表

        Returns:
            串口信息列表，每个元素包含 device, description, hwid
        """
        ports = serial.tools.list_ports.comports()
        return [
            {
                'device': port.device,
                'description': port.description,
                'hwid': port.hwid
            }
            for port in ports
        ]

    @staticmethod
    def get_common_baudrates() -> List[int]:
        """获取常用波特率列表"""
        return [
            9600,
            19200,
            38400,
            57600,
            115200,
            230400,
            460800,
            921600
        ]

    def open_port(
        self,
        port: str,
        baudrate: int = 115200,
        bytesize: int = 8,
        parity: str = 'N',
        stopbits: int = 1,
        timeout: float = 1.0
    ) -> bool:
        """
        打开串口

        Args:
            port: 串口名称 (如 'COM1' 或 '/dev/ttyUSB0')
            baudrate: 波特率
            bytesize: 数据位 (5-8)
            parity: 校验位 ('N'=无, 'E'=偶, 'O'=奇, 'M'=标记, 'S'=空格)
            stopbits: 停止位 (1, 1.5, 2)
            timeout: 读取超时时间(秒)

        Returns:
            是否成功打开
        """
        if self.is_open:
            self.close_port()

        try:
            self.serial_port = serial.Serial(
                port=port,
                baudrate=baudrate,
                bytesize=bytesize,
                parity=parity,
                stopbits=stopbits,
                timeout=timeout
            )
            self.is_open = True
            self._stop_receiving = False

            # 启动接收线程
            self.receive_thread = threading.Thread(
                target=self._receive_loop,
                daemon=True
            )
            self.receive_thread.start()

            return True

        except serial.SerialException as e:
            self.is_open = False
            raise Exception(f"无法打开串口 {port}: {e}")

    def close_port(self) -> None:
        """关闭串口"""
        self._stop_receiving = True
        self.is_open = False

        if self.receive_thread and self.receive_thread.is_alive():
            self.receive_thread.join(timeout=1.0)

        if self.serial_port and self.serial_port.is_open:
            self.serial_port.close()
            self.serial_port = None

    def send_data(self, data: bytes) -> bool:
        """
        发送数据

        Args:
            data: 要发送的字节数据

        Returns:
            是否发送成功
        """
        if not self.is_open or not self.serial_port:
            raise Exception("串口未打开")

        try:
            self.serial_port.write(data)
            self.serial_port.flush()
            return True

        except serial.SerialException as e:
            raise Exception(f"发送数据失败: {e}")

    def send_text(self, text: str, encoding: str = 'utf-8') -> bool:
        """
        发送文本数据

        Args:
            text: 要发送的文本
            encoding: 编码方式

        Returns:
            是否发送成功
        """
        data = text.encode(encoding)
        return self.send_data(data)

    def set_receive_callback(self, callback: Callable[[str], None]) -> None:
        """
        设置接收回调函数

        Args:
            callback: 接收到数据时调用的函数，参数为接收到的文本
        """
        self.receive_callback = callback

    def _receive_loop(self) -> None:
        """接收数据线程"""
        while not self._stop_receiving and self.is_open:
            try:
                if self.serial_port and self.serial_port.in_waiting > 0:
                    data = self.serial_port.read(self.serial_port.in_waiting)
                    text = data.decode('utf-8', errors='replace')

                    # 调用回调函数
                    if self.receive_callback:
                        self.receive_callback(text)

                    # 放入队列
                    self.receive_queue.put(text)

                # 避免CPU占用过高
                import time
                time.sleep(0.01)

            except Exception as e:
                if self.receive_callback:
                    self.receive_callback(f"[接收错误] {e}\n")
                break

    def get_received_data(self) -> Optional[str]:
        """
        从队列获取接收到的数据（非阻塞）

        Returns:
            接收到的数据，如果没有则返回None
        """
        try:
            return self.receive_queue.get_nowait()
        except queue.Empty:
            return None

    def clear_buffers(self) -> None:
        """清空发送和接收缓冲区"""
        if self.serial_port and self.serial_port.is_open:
            self.serial_port.reset_input_buffer()
            self.serial_port.reset_output_buffer()

    def check_received_contains(self, pattern: str, timeout: float = 3.0) -> bool:
        """
        检查接收到的数据中是否包含指定字符串

        Args:
            pattern: 要查找的字符串
            timeout: 超时时间（秒）

        Returns:
            是否找到匹配的字符串
        """
        import time
        start_time = time.time()
        accumulated = ""

        while (time.time() - start_time) < timeout:
            # 检查队列中的数据
            try:
                while True:
                    data = self.receive_queue.get_nowait()
                    accumulated += data
            except queue.Empty:
                pass

            # 检查是否包含目标字符串
            if pattern.lower() in accumulated.lower():
                return True

            time.sleep(0.05)

        return False
