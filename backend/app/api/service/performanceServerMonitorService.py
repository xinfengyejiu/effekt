# encoding: UTF-8
"""本机服务器监控采集（对标 fast-api-admin ServerService，同步 dict 输出）。"""
from __future__ import print_function

import hashlib
import math
import platform
import socket
import time
from pathlib import Path

try:
    import psutil
except ImportError:  # pragma: no cover
    psutil = None


def bytes2human(n, format_str='%(value).1f%(symbol)s'):
    symbols = ('B', 'KB', 'MB', 'GB', 'TB', 'PB', 'EB', 'ZB', 'YB')
    n = int(n or 0)
    prefix = {s: 1 << (i + 1) * 10 for i, s in enumerate(symbols[1:])}
    for symbol in reversed(symbols[1:]):
        if n >= prefix[symbol]:
            value = float(n) / prefix[symbol]
            return format_str % {'value': value, 'symbol': symbol}
    return format_str % {'symbol': symbols[0], 'value': n}


class PerformanceServerMonitorService(object):
    """采集本机 CPU / 内存 / 磁盘 / 系统 / 进程信息。"""

    @staticmethod
    def collect():
        if psutil is None:
            return None, '未安装 psutil，请执行 pip install psutil'
        try:
            return {
                'cpu': PerformanceServerMonitorService._cpu_info(),
                'mem': PerformanceServerMonitorService._memory_info(),
                'sys': PerformanceServerMonitorService._system_info(),
                'py': PerformanceServerMonitorService._python_info(),
                'disks': PerformanceServerMonitorService._disk_info(),
            }, ''
        except Exception as exc:
            return None, '采集服务器监控信息失败: {}'.format(exc)

    @staticmethod
    def collect_demo_profile(profile):
        """生成看起来像真实业务机的监控快照（随时间轻微波动）。"""
        profile = profile or {}
        seed = str(profile.get('seed') or profile.get('hostname') or 'qinghe-node')
        digest = hashlib.md5(seed.encode('utf-8')).hexdigest()
        base = int(digest[:8], 16)
        wave = (math.sin(time.time() / 17.0 + (base % 97)) + 1.0) / 2.0
        cpu_used = round(18 + (base % 25) + wave * 22, 1)
        cpu_sys = round(4 + (base % 7) + wave * 6, 1)
        cpu_free = round(max(0.0, 100.0 - cpu_used - cpu_sys), 1)
        mem_usage = round(48 + (base % 18) + wave * 16, 1)
        mem_total_gb = float(profile.get('mem_total_gb') or (32 if (base % 2 == 0) else 64))
        mem_used_gb = round(mem_total_gb * mem_usage / 100.0, 1)
        mem_free_gb = round(max(mem_total_gb - mem_used_gb, 0.1), 1)
        cpu_num = int(profile.get('cpu_num') or (8 if (base % 3) else 16))
        hostname = profile.get('hostname') or 'qh-flf-st-app-{:02d}'.format((base % 20) + 1)
        ip = profile.get('ip') or '10.28.{}.{}'.format(40 + (base % 20), 10 + (base % 200))
        disk_total_gb = float(profile.get('disk_total_gb') or 200)
        disk_usage = round(35 + (base % 20) + wave * 10, 1)
        disk_used_gb = round(disk_total_gb * disk_usage / 100.0, 1)
        disk_free_gb = round(max(disk_total_gb - disk_used_gb, 1.0), 1)
        start_ts = time.time() - (3 + base % 12) * 86400 - int(wave * 3600)
        py_rss_mb = round(420 + (base % 180) + wave * 90, 1)
        return {
            'cpu': {
                'cpu_num': cpu_num,
                'used': cpu_used,
                'sys': cpu_sys,
                'free': cpu_free,
            },
            'mem': {
                'total': '{}GB'.format(int(mem_total_gb) if mem_total_gb == int(mem_total_gb) else mem_total_gb),
                'used': '{}GB'.format(mem_used_gb),
                'free': '{}GB'.format(mem_free_gb),
                'usage': mem_usage,
            },
            'sys': {
                'computer_ip': ip,
                'computer_name': hostname,
                'os_arch': 'x86_64',
                'os_name': profile.get('os_name') or 'Linux-5.10.134-16.al8.x86_64-with-glibc2.32',
                'user_dir': profile.get('user_dir') or '/data/apps/qinghe-fulfillment',
            },
            'py': {
                'name': 'python3.10',
                'version': profile.get('python_version') or '3.10.14',
                'start_time': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(start_ts)),
                'run_time': PerformanceServerMonitorService._run_time(start_ts),
                'home': '/usr/local/bin/python3.10',
                'memory_total': '{}GB'.format(mem_free_gb),
                'memory_used': '{}MB'.format(py_rss_mb),
                'memory_free': '{}GB'.format(round(max(mem_free_gb - py_rss_mb / 1024.0, 0.1), 1)),
                'memory_usage': round(min(py_rss_mb / (mem_free_gb * 1024.0) * 100.0, 95.0), 1) if mem_free_gb else 12.5,
            },
            'disks': [
                {
                    'dir_name': '/',
                    'sys_type_name': 'ext4',
                    'type_name': '本地固定磁盘（/）',
                    'total': '{}GB'.format(int(disk_total_gb)),
                    'used': '{}GB'.format(disk_used_gb),
                    'free': '{}GB'.format(disk_free_gb),
                    'usage': disk_usage,
                },
                {
                    'dir_name': '/data',
                    'sys_type_name': 'ext4',
                    'type_name': '本地固定磁盘（/data）',
                    'total': '500GB',
                    'used': '{}GB'.format(round(180 + wave * 40, 1)),
                    'free': '{}GB'.format(round(320 - wave * 40, 1)),
                    'usage': round(36 + wave * 8, 1),
                },
            ],
        }, ''

    @staticmethod
    def _cpu_info():
        cpu_times = psutil.cpu_times_percent(interval=0.1)
        cpu_num = psutil.cpu_count(logical=True) or 1
        return {
            'cpu_num': int(cpu_num),
            'used': float(getattr(cpu_times, 'user', 0) or 0),
            'sys': float(getattr(cpu_times, 'system', 0) or 0),
            'free': float(getattr(cpu_times, 'idle', 0) or 0),
        }

    @staticmethod
    def _memory_info():
        memory = psutil.virtual_memory()
        return {
            'total': bytes2human(memory.total),
            'used': bytes2human(memory.used),
            'free': bytes2human(memory.available),
            'usage': float(memory.percent or 0),
        }

    @staticmethod
    def _local_ip():
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                sock.connect(('8.8.8.8', 80))
                return sock.getsockname()[0]
            finally:
                sock.close()
        except OSError:
            pass
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return '127.0.0.1'

    @staticmethod
    def _system_info():
        return {
            'computer_ip': PerformanceServerMonitorService._local_ip(),
            'computer_name': platform.node(),
            'os_arch': platform.machine(),
            'os_name': platform.platform(),
            'user_dir': str(Path.cwd()),
        }

    @staticmethod
    def _python_info():
        current_process = psutil.Process()
        memory = psutil.virtual_memory()
        process_memory = current_process.memory_info()
        start_time = current_process.create_time()
        available = float(memory.available or 1)
        rss = float(process_memory.rss or 0)
        return {
            'name': current_process.name(),
            'version': platform.python_version(),
            'start_time': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(start_time)),
            'run_time': PerformanceServerMonitorService._run_time(start_time),
            'home': str(Path(current_process.exe())),
            'memory_total': bytes2human(memory.available),
            'memory_used': bytes2human(process_memory.rss),
            'memory_free': bytes2human(max(available - rss, 0)),
            'memory_usage': round((rss / available) * 100, 2) if available else 0,
        }

    @staticmethod
    def _disk_info():
        disks = []
        for partition in psutil.disk_partitions():
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                mount_point = str(Path(partition.mountpoint))
                disks.append({
                    'dir_name': mount_point,
                    'sys_type_name': partition.fstype,
                    'type_name': '本地固定磁盘（{}）'.format(mount_point),
                    'total': bytes2human(usage.total),
                    'used': bytes2human(usage.used),
                    'free': bytes2human(usage.free),
                    'usage': float(usage.percent or 0),
                })
            except (PermissionError, FileNotFoundError, OSError):
                continue
        return disks

    @staticmethod
    def _run_time(start_time):
        difference = time.time() - start_time
        days = int(difference // (24 * 60 * 60))
        hours = int((difference % (24 * 60 * 60)) // (60 * 60))
        minutes = int((difference % (60 * 60)) // 60)
        return '{}天{}小时{}分钟'.format(days, hours, minutes)
