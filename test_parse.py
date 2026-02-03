"""
WiFi扫描结果解析测试
"""
import re

# 模拟的扫描结果数据
SCAN_DATA = """IN-USE  BSSID              SSID                MODE   CHAN  RATE        SIGNAL  BARS  SECURITY

       74:39:89:0B:5C:B4  WXKJ-5G             Infra  36    270 Mbit/s  97      ▂▄▆█  WPA1 WPA2
*       74:39:89:0B:5C:B3  WXKJ                Infra  1     270 Mbit/s  87      ▂▄▆█  WPA1 WPA2
       00:1A:E6:28:EE:02  HHRJ                Infra  11    270 Mbit/s  54      ▂▄__  WPA2
       5A:1C:F8:B8:E3:EF  DIRECT_LO_o3QDeGX0  Infra  1     130 Mbit/s  49      ▂▄__  WPA2
root@ubuntu:~#"""

# 带ANSI颜色码的扫描结果（使用真实的ANSI转义序列）
SCAN_DATA_WITH_ANSI = "\x1b[32m \x1b[0m       \x1b[32m74:39:89:0B:5C:B4\x1b[0m  \x1b[32mWXKJ-5G\x1b[0m             \x1b[32mInfra\x1b[0m\n[13:40:40] \x1b[32m36\x1b[0m    \x1b[32m270 Mbit/s\x1b[0m  \x1b[32m97\x1b[0m      \x1b[32m▂▄▆█\x1b[0m  \x1b[32mWPA1 WPA2\x1b[0m\n\x1b[32m*\x1b[0m       \x1b[32m74:39:89:0B:5C:B3\x1b[0m  \x1b[32mWXKJ\x1b[0m                \x1b[32mInfra\x1b[0m\n  \x1b[32m1\x1b[0m     \x1b[32m270 Mbit/s\x1b[0m  \x1b[32m87\x1b[0m      \x1b[32m▂▄▆█\x1b[0m  \x1b[32mWPA1 WPA2\x1b[0m\n\x1b[35m \x1b[0m       \x1b[35m00:1A:E6:28:EE:02\x1b[0m  \x1b[35mHHRJ\x1b[0m\n[13:40:40] \x1b[35mInfra\x1b[0m\n  \x1b[35m11\x1b[0m    \x1b[35m270 Mbit/s\x1b[0m  \x1b[35m54\x1b[0m      \x1b[35m▂▄__\x1b[0m  \x1b[35mWPA2\x1b[0m\n\x1b[35m \x1b[0m       \x1b[35m5A:1C:F8:B8:E3:EF\x1b[0m  \x1b[35mDIRECT_LO_o3QDeGX0\x1b[0m  \x1b[35mInfra\x1b[0m\nroot@ubuntu:~#"


def parse_ssids_v1(data: str) -> list:
    """版本1: 原始解析逻辑"""
    ssids = set()
    lines = data.split('\n')

    for line in lines:
        # 跳过表头
        if 'IN-USE' in line or 'BSSID' in line or 'SSID' in line or 'MODE' in line:
            continue
        # 跳过空行
        if not line.strip():
            continue

        # 使用正则提取SSID
        match = re.search(r'([0-9A-Fa-f:]{17})\s+(\S+)\s+', line)
        if match:
            ssid = match.group(2)
            ssid = re.sub(r'\x1b\[[0-9;]*m', '', ssid)  # 移除ANSI颜色码
            ssid = ssid.strip()
            if ssid and ssid not in ['Infra', 'Ad-Hoc', 'Mode']:
                ssids.add(ssid)

    return list(ssids)


def parse_ssids_v2(data: str) -> list:
    """版本2: 改进的解析逻辑 - 处理多行数据"""
    ssids = set()

    # 先移除ANSI颜色码
    data = re.sub(r'\x1b\[[0-9;]*m', '', data)

    # 移除时间戳，合并行
    lines = []
    for line in data.split('\n'):
        # 如果这一行以时间戳开头，移除时间戳
        if re.search(r'^\[\d{2}:\d{2}:\d{2}\]', line):
            clean_line = re.sub(r'^\[\d{2}:\d{2}:\d{2}\]\s*', '', line)
            # 尝试合并到上一行
            if lines and not lines[-1].strip().endswith(('Infra', 'Ad-Hoc')):
                lines[-1] += ' ' + clean_line
            else:
                lines.append(clean_line)
        else:
            lines.append(line)

    # 合并以大量空格开头的行（可能是上一行的延续）
    i = 0
    while i < len(lines):
        line = lines[i]
        # 如果这一行以超过15个空格开头，可能是上一行的延续
        if i > 0 and re.match(r'^\s{15,}', line):
            lines[i-1] += ' ' + line.strip()
            lines.pop(i)
        else:
            i += 1

    for line in lines:
        # 跳过表头
        if 'IN-USE' in line or 'BSSID' in line or 'SSID' in line or 'MODE' in line or 'SIGNAL' in line:
            continue
        # 跳过空行
        if not line.strip():
            continue

        # 匹配包含BSSID和SSID的行
        # 格式可能为：BSSID(17字符) + 空格 + SSID + 空格 + MODE
        match = re.search(r'([0-9A-Fa-f:]{17})\s+(\S+)\s+', line)
        if match:
            ssid = match.group(2).strip()
            # 过滤掉纯数字的列（如频道号）和已知的模式名称
            if ssid and ssid not in ['Infra', 'Ad-Hoc', 'Mode', 'Mbit/s'] and not re.match(r'^\d+$', ssid):
                # 进一步检查SSID后面跟着的内容或整个行
                remaining = line[match.end():]
                # 如果后面跟着Infra或Ad-Hoc，或者整行包含Infra
                if 'Infra' in remaining or 'Ad-Hoc' in remaining or 'Infra' in line:
                    ssids.add(ssid)

    return list(ssids)


def parse_ssids_v3(data: str) -> list:
    """版本3: 更精确的解析逻辑 - 基于列位置"""
    ssids = set()

    # 先移除ANSI颜色码
    data = re.sub(r'\x1b\[[0-9;]*m', '', data)

    # 合并多行（有些SSID被分成多行显示）
    # 将数据重新组合成更易处理的格式
    data = re.sub(r'\n(?=\s{20,})', '', data)  # 合并以大量空格开头的行

    lines = data.split('\n')

    for line in lines:
        # 跳过表头
        if 'IN-USE' in line or 'BSSID' in line or 'SSID' in line or 'MODE' in line or 'SIGNAL' in line:
            continue
        # 跳过空行
        if not line.strip():
            continue

        # 尝试多种模式匹配

        # 模式1: 标准格式 - BSSID后跟SSID
        # BSSID位置：大约在第10-30列之间
        match = re.search(r'([0-9A-Fa-f:]{17})\s+([A-Za-z0-9_-]+)\s+', line)
        if match:
            potential_ssid = match.group(2)
            # 验证：这行或下一行应该包含Infra
            if 'Infra' in line or 'Infra' in (lines[lines.index(line)+1] if lines.index(line)+1 < len(lines) else ''):
                ssids.add(potential_ssid)
                continue

        # 模式2: SSID后直接跟Infra
        match = re.search(r'([A-Za-z0-9_-]+)\s+Infra', line)
        if match:
            potential_ssid = match.group(1)
            # 确保不是速率或信号强度列
            if not re.match(r'^\d+.*Mbit/s$', potential_ssid) and not re.match(r'^[▂▄▆_]+$', potential_ssid):
                ssids.add(potential_ssid)

    return list(ssids)


def run_tests():
    """运行测试"""
    print("=" * 60)
    print("WiFi扫描结果解析测试")
    print("=" * 60)

    print("\n【测试1】无ANSI颜色码的数据:")
    print("-" * 60)
    result1 = parse_ssids_v1(SCAN_DATA)
    print(f"版本1结果: {result1}")

    result2 = parse_ssids_v2(SCAN_DATA)
    print(f"版本2结果: {result2}")

    result3 = parse_ssids_v3(SCAN_DATA)
    print(f"版本3结果: {result3}")

    print("\n【测试2】带ANSI颜色码的数据:")
    print("-" * 60)
    result1 = parse_ssids_v1(SCAN_DATA_WITH_ANSI)
    print(f"版本1结果: {result1}")

    result2 = parse_ssids_v2(SCAN_DATA_WITH_ANSI)
    print(f"版本2结果: {result2}")

    result3 = parse_ssids_v3(SCAN_DATA_WITH_ANSI)
    print(f"版本3结果: {result3}")

    print("\n【预期结果】")
    print("['WXKJ-5G', 'WXKJ', 'HHRJ', 'DIRECT_LO_o3QDeGX0']")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    run_tests()
