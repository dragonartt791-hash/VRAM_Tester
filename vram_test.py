#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Тестер видеопамяти VRAM Tester v2.0
OpenCL + ADL + полный сбор сведений о видеокартах
WMI / Реестр / nvidia-smi / vulkaninfo / детали OpenCL
"""

from __future__ import annotations

import sys
import os
import time
import re
import datetime
import traceback
from typing import Optional, Callable

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import numpy as np

try:
    from gpu_inventory import (
        collect_wmi_gpus, collect_wmi_pnpc_display, collect_registry_gpu,
        collect_nvidia_smi, collect_vulkaninfo, collect_opencl_full, human_size as inv_human_size,
    )
    HAS_INVENTORY = True
except ImportError:
    HAS_INVENTORY = False

try:
    import pyopencl as cl
except ImportError:
    print("ОШИБКА: модуль pyopencl не установлен.")
    print("Запустите run.bat — зависимости установятся автоматически.")
    input("Нажмите Enter для выхода...")
    sys.exit(1)

import ctypes
from ctypes import (
    c_int, c_longlong, c_char, c_void_p, POINTER, Structure,
    CFUNCTYPE, byref, sizeof
)


VERSION = "2.0"
LOG_DIR = "logs"


# ============================================================
#  Вспомогательные функции
# ============================================================

def human_size(nbytes: int | float) -> str:
    n = float(nbytes)
    for unit in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
        if n < 1024.0:
            return f"{n:.2f} {unit}"
        n /= 1024.0
    return f"{n:.2f} ПБ"


def safe_input(prompt: str, default: str = "") -> str:
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return default


def ensure_log_dir() -> str:
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), LOG_DIR)
    os.makedirs(path, exist_ok=True)
    return path


def log_path(prefix: str = "vram_test") -> str:
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    return os.path.join(ensure_log_dir(), f"{prefix}_{ts}.txt")


def progress_bar(current: int, total: int, width: int = 28) -> str:
    if total <= 0:
        return "[" + " " * width + "]   0%"
    ratio = min(1.0, current / total)
    filled = int(width * ratio)
    bar = "#" * filled + "-" * (width - filled)
    return f"[{bar}] {int(ratio * 100):3d}%"


# ============================================================
#  ADL
# ============================================================

ADL_OK = 0
ADL_MAX_PATH = 256


class ADLMemoryInfo2(Structure):
    _fields_ = [
        ("iMemorySize", c_longlong),
        ("strMemoryType", c_char * ADL_MAX_PATH),
        ("iMemoryBandwidth", c_longlong),
        ("iHyperMemorySize", c_longlong),
        ("iInvisibleMemorySize", c_longlong),
        ("iVisibleMemorySize", c_longlong),
    ]


class AdapterInfo(Structure):
    _fields_ = [
        ("iSize", c_int),
        ("iAdapterIndex", c_int),
        ("strUDID", c_char * ADL_MAX_PATH),
        ("iBusNumber", c_int),
        ("iDeviceNumber", c_int),
        ("iFunctionNumber", c_int),
        ("iVendorID", c_int),
        ("strAdapterName", c_char * ADL_MAX_PATH),
        ("strDisplayName", c_char * ADL_MAX_PATH),
        ("iPresent", c_int),
        ("iExist", c_int),
        ("strDriverPath", c_char * ADL_MAX_PATH),
        ("strDriverPathExt", c_char * ADL_MAX_PATH),
        ("strPNPString", c_char * ADL_MAX_PATH),
        ("iOSDisplayIndex", c_int),
    ]


ADL_MAIN_MALLOC_CALLBACK = CFUNCTYPE(c_void_p, c_int)


def _adl_alloc(size: int):
    return ctypes.cast(ctypes.create_string_buffer(size), c_void_p).value


_adl_alloc_cb = ADL_MAIN_MALLOC_CALLBACK(_adl_alloc)


def get_adl_memory_info() -> list[dict]:
    results: list[dict] = []
    context = c_void_p()
    destroy = None
    try:
        hdll = None
        for name in ("atiadlxx.dll", "atiadlxy.dll"):
            try:
                hdll = ctypes.WinDLL(name)
                break
            except OSError:
                continue
        if hdll is None:
            return results

        create = hdll.ADL2_Main_Control_Create
        create.argtypes = [ADL_MAIN_MALLOC_CALLBACK, c_int, POINTER(c_void_p)]
        create.restype = c_int
        destroy = hdll.ADL2_Main_Control_Destroy
        destroy.argtypes = [c_void_p]
        destroy.restype = c_int
        num_get = hdll.ADL2_Adapter_NumberOfAdapters_Get
        num_get.argtypes = [c_void_p, POINTER(c_int)]
        num_get.restype = c_int
        info_get = hdll.ADL2_Adapter_AdapterInfo_Get
        info_get.argtypes = [c_void_p, POINTER(AdapterInfo), c_int]
        info_get.restype = c_int
        mem_get = hdll.ADL2_Adapter_MemoryInfo2_Get
        mem_get.argtypes = [c_void_p, c_int, POINTER(ADLMemoryInfo2)]
        mem_get.restype = c_int

        if create(_adl_alloc_cb, 1, byref(context)) != ADL_OK:
            return results
        n_adapters = c_int(0)
        if num_get(context, byref(n_adapters)) != ADL_OK or n_adapters.value <= 0:
            destroy(context)
            return results
        n = n_adapters.value
        arr = (AdapterInfo * n)()
        for i in range(n):
            arr[i].iSize = sizeof(AdapterInfo)
        if info_get(context, arr, sizeof(AdapterInfo) * n) != ADL_OK:
            destroy(context)
            return results

        seen = set()
        for i in range(n):
            info = arr[i]
            if not info.iPresent:
                continue
            name = info.strAdapterName.decode("utf-8", errors="ignore").strip()
            if not name or name in seen:
                continue
            seen.add(name)
            mi = ADLMemoryInfo2()
            if mem_get(context, info.iAdapterIndex, byref(mi)) == ADL_OK:
                mtype = mi.strMemoryType.decode("utf-8", errors="ignore").strip()
                if mtype:
                    results.append({
                        "name": name,
                        "memory_type": mtype,
                        "memory_size": int(mi.iMemorySize),
                        "bandwidth": int(mi.iMemoryBandwidth),
                    })
        destroy(context)
    except Exception:
        try:
            if destroy and context.value:
                destroy(context)
        except Exception:
            pass
    return results


def match_adl_type(opencl_name: str, adl_list: list[dict]) -> Optional[str]:
    if not adl_list:
        return None
    if len(adl_list) == 1:
        return adl_list[0]["memory_type"]
    ocl = opencl_name.lower()
    for item in adl_list:
        adl = item["name"].lower()
        for key in ("radeon", "rx ", "vega", "firepro", "instinct", "graphics"):
            if key in ocl and key in adl:
                return item["memory_type"]
    if "gfx" in ocl:
        return adl_list[0]["memory_type"]
    return adl_list[0]["memory_type"]


# ============================================================
#  Определение вендора и типа памяти
# ============================================================

MEMORY_RULES = [
    (r"gfx12\d{2}", "GDDR6 (RDNA 4)"),
    (r"gfx11\d{2}", "GDDR6 (RDNA 3)"),
    (r"gfx10[3-9]\d", "GDDR6 (RDNA 2)"),
    (r"gfx101\d", "GDDR6 (RDNA 1 / Navi 10)"),
    (r"gfx90[a-c]|gfx908|gfx90a", "HBM2e / HBM3 (CDNA)"),
    (r"gfx9\d{2}", "HBM2 (Vega / CDNA)"),
    (r"gfx8\d{2}", "GDDR5 (Polaris)"),
    (r"rx\s*9\d{3}|rx\s*79|rx\s*78|rx\s*77|rx\s*76", "GDDR6 (RDNA 3)"),
    (r"rx\s*6[5-9]|rx\s*69|rx\s*68|rx\s*67|rx\s*66|rx\s*65", "GDDR6 (RDNA 2)"),
    (r"rx\s*5[5-7]|rx\s*5700|rx\s*5600", "GDDR6 (RDNA 1)"),
    (r"rx\s*5[0-4]|rx\s*4\d{2}|rx\s*580|rx\s*570", "GDDR5 (Polaris)"),
    (r"vega\s*56|vega\s*64|radeon\s*vii", "HBM2"),
    (r"instinct\s*mi|mi100|mi200|mi300", "HBM2e / HBM3"),
    (r"rtx\s*50", "GDDR7 (Blackwell)"),
    (r"rtx\s*40", "GDDR6X (Ada)"),
    (r"rtx\s*30", "GDDR6X (Ampere)"),
    (r"rtx\s*20|gtx\s*16", "GDDR6 (Turing)"),
    (r"gtx\s*10", "GDDR5X / GDDR5 (Pascal)"),
    (r"gtx\s*9", "GDDR5 (Maxwell)"),
    (r"quadro|tesla|a100|h100|l40", "HBM2e / HBM3 / GDDR6"),
    (r"arc\s*b", "GDDR6 (Intel Arc B)"),
    (r"arc\s*a", "GDDR6 (Intel Arc A)"),
    (r"uhd|iris|xe\s*graphics|hd\s*graphics", "Общая системная память"),
]


def detect_vendor(name: str, vendor: str) -> tuple[bool, bool, bool, str]:
    nl, vl = name.lower(), vendor.lower()
    combined = vl + " " + nl
    is_nvidia = any(x in combined for x in ("nvidia", "geforce", "quadro", "tesla", "rtx ", "gtx "))
    is_intel = (not is_nvidia) and any(x in combined for x in ("intel", "uhd", "iris", "arc a", "arc b"))
    is_amd = False
    if not is_nvidia and not is_intel:
        is_amd = any(x in combined for x in (
            "advanced micro devices", "amd ", " amd", "radeon", "gfx", "navi", "rdna", "vega"
        )) or bool(re.search(r"\bati\b", combined))
    label = "AMD" if is_amd else ("NVIDIA" if is_nvidia else ("Intel" if is_intel else "Другое"))
    return is_amd, is_nvidia, is_intel, label


def heuristic_mem_type(name: str, is_amd: bool, is_nvidia: bool, is_intel: bool) -> str:
    nl = name.lower()
    for pat, mtype in MEMORY_RULES:
        if re.search(pat, nl, re.I):
            return mtype
    if is_amd:
        return "GDDR5 / GDDR6 (AMD)"
    if is_nvidia:
        return "GDDR6 / GDDR6X (NVIDIA)"
    if is_intel:
        return "Общая системная память (Intel)" if "arc" not in nl else "GDDR6 (Intel Arc)"
    return "Неизвестно"


# ============================================================
#  Полный отчёт о системе и видеокартах
# ============================================================

def print_and_collect_inventory(save: bool = True) -> str:
    """Собрать и вывести максимум сведений о GPU из всех источников."""
    lines: list[str] = []

    def out(s: str = "") -> None:
        print(s)
        lines.append(s)

    out("=" * 72)
    out(f"  ПОЛНАЯ ИНФОРМАЦИЯ О GPU  |  VRAM Tester v{VERSION}")
    out(f"  {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    out("=" * 72)

    if not HAS_INVENTORY:
        out("\n  Файл gpu_inventory.py не найден — доступны только базовые данные")
        text_out = "\n".join(lines) + "\n"
        if save:
            path = log_path("gpu_inventory")
            try:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(text_out)
                print(f"\nОтчёт сохранён: {path}")
            except Exception as e:
                print(f"\nНе удалось сохранить отчёт: {e}")
        return text_out

    # [1] WMI
    out("\n[1] Windows WMI — Win32_VideoController")
    out("-" * 72)
    wmi = collect_wmi_gpus()
    if not wmi:
        out("  (нет данных)")
    for i, g in enumerate(wmi):
        out(f"\n  GPU #{i}")
        for k, v in g.items():
            if v is None or v == "":
                continue
            if k == "AdapterRAM":
                try:
                    ram = int(v)
                    if ram < 0:
                        ram = ram & 0xFFFFFFFF
                    out(f"    {k:28s}: {human_size(ram)}  (raw={v})")
                except Exception:
                    out(f"    {k:28s}: {v}")
            else:
                out(f"    {k:28s}: {v}")

    # [2] Реестр
    out("\n[2] Реестр — класс видеоадаптеров")
    out("-" * 72)
    reg = collect_registry_gpu()
    if not reg:
        out("  (нет данных)")
    for g in reg:
        out(f"\n  [{g.get('Index','')}] {g.get('DriverDesc','')}")
        for k in ("ProviderName", "DriverVersion", "DriverDate", "ChipType", "DacType", "BiosString", "MemoryBytes"):
            v = g.get(k)
            if v is None or v == "":
                continue
            if k == "MemoryBytes":
                try:
                    out(f"    {k:28s}: {human_size(int(v))}")
                except Exception:
                    out(f"    {k:28s}: {v}")
            else:
                out(f"    {k:28s}: {v}")

    # [3] PnP
    out("\n[3] Подписанные драйверы PnP класса DISPLAY")
    out("-" * 72)
    pnp = collect_wmi_pnpc_display()
    if not pnp:
        out("  (нет данных)")
    for g in pnp:
        out(f"  {g.get('DeviceName','?')}")
        out(f"    Производитель : {g.get('Manufacturer','')}")
        out(f"    Версия        : {g.get('DriverVersion','')}  Дата: {g.get('DriverDate','')}")
        out(f"    INF           : {g.get('InfName','')}  Подписан: {g.get('IsSigned','')}")

    # [4] ADL
    out("\n[4] AMD ADL (atiadlxx)")
    out("-" * 72)
    adl = get_adl_memory_info()
    if not adl:
        out("  ADL недоступен или адаптеры AMD не найдены")
    for a in adl:
        out(f"  {a.get('name','')}")
        out(f"    memory_type : {a.get('memory_type','')}")
        out(f"    memory_size : {human_size(a.get('memory_size', 0))}")
        out(f"    bandwidth   : {a.get('bandwidth', 0)} МБ/с")

    # [5] OpenCL
    out("\n[5] Платформы и устройства OpenCL (подробно)")
    out("-" * 72)
    ocl = collect_opencl_full()
    for p in ocl:
        if "error" in p:
            out(f"  Ошибка: {p['error']}")
            continue
        out(f"\n  Платформа: {p.get('platform_name')}")
        out(f"    Производитель: {p.get('platform_vendor')}")
        out(f"    Версия       : {p.get('platform_version')}")
        for d in p.get("devices", []):
            out(f"\n    Устройство: {d.get('name')}")
            out(f"      Производитель              : {d.get('vendor')}")
            for key in (
                "type", "driver_version", "version", "opencl_c_version",
                "max_compute_units", "max_clock_frequency_mhz", "max_work_group_size",
                "max_work_item_sizes", "address_bits",
                "global_mem_size_human", "max_mem_alloc_size_human",
                "local_mem_size_human", "global_mem_cache_size_human",
                "host_unified_memory", "error_correction_support",
                "image_support", "available",
            ):
                if key in d and d[key] not in (None, ""):
                    out(f"      {key:28s}: {d[key]}")
            ext = d.get("extensions", "")
            if ext:
                interesting = [e for e in str(ext).split() if any(
                    x in e.lower() for x in ("fp64", "atom", "spir", "amd", "nv", "intel", "gl_sharing", "unique")
                )]
                if interesting:
                    out(f"      key_extensions             : {' '.join(interesting[:12])}")

    # [6] nvidia-smi
    out("\n[6] nvidia-smi")
    out("-" * 72)
    nvs = collect_nvidia_smi()
    if nvs.strip():
        for line in nvs.strip().splitlines():
            out(f"  {line}")
    else:
        out("  (nvidia-smi не найдена или нет видеокарт NVIDIA)")

    # [7] vulkaninfo
    out("\n[7] vulkaninfo --summary")
    out("-" * 72)
    vk = collect_vulkaninfo()
    if vk.strip():
        for line in vk.strip().splitlines()[:80]:
            out(f"  {line}")
        if vk.count("\n") > 80:
            out("  ... (вывод сокращён)")
    else:
        out("  (vulkaninfo не найдена в PATH)")

    out("\n" + "=" * 72)
    out("  Конец отчёта")
    out("=" * 72)

    text_out = "\n".join(lines) + "\n"
    if save:
        path = log_path("gpu_inventory")
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text_out)
            print(f"\nОтчёт сохранён: {path}")
        except Exception as e:
            print(f"\nНе удалось сохранить отчёт: {e}")
    return text_out


# ============================================================
#  Список устройств
# ============================================================

def list_devices(adl_info: list[dict]) -> list[dict]:
    platforms = cl.get_platforms()
    devices: list[dict] = []

    print("=" * 70)
    print("  Устройства GPU (OpenCL)")
    print("=" * 70)
    if adl_info:
        print(f"  ADL: найдено адаптеров AMD: {len(adl_info)}")
        for a in adl_info:
            print(f"        {a['name']} -> {a['memory_type']}")
        print()

    idx = 0
    for platform in platforms:
        try:
            devs = platform.get_devices(device_type=cl.device_type.GPU)
        except Exception:
            continue
        for device in devs:
            name = device.name.strip()
            vendor = device.vendor.strip()
            mem = int(device.global_mem_size)
            max_alloc = int(device.max_mem_alloc_size)
            cu = int(device.max_compute_units)
            is_amd, is_nvidia, is_intel, vlabel = detect_vendor(name, vendor)
            adl_type = match_adl_type(name, adl_info) if is_amd and adl_info else None
            if adl_type:
                mem_type = f"{adl_type}  [ADL]"
            else:
                mem_type = heuristic_mem_type(name, is_amd, is_nvidia, is_intel)
                if is_amd or is_nvidia or is_intel:
                    mem_type += "  [эвристика]"

            print(f"\n[{idx}] {name}  [{vlabel}]")
            print(f"     Производитель   : {vendor}")
            print(f"     Платформа       : {platform.name}")
            print(f"     Память          : {human_size(mem)}")
            print(f"     Макс. буфер     : {human_size(max_alloc)}")
            print(f"     Вычисл. блоки   : {cu}")
            print(f"     Тип памяти      : {mem_type}")

            devices.append({
                "index": idx, "platform": platform, "device": device,
                "name": name, "vendor": vendor, "mem": mem, "max_alloc": max_alloc,
                "mem_type": mem_type, "is_amd": is_amd, "is_intel": is_intel,
                "is_nvidia": is_nvidia, "vlabel": vlabel,
            })
            idx += 1

    if not devices:
        print("\nУстройства GPU через OpenCL не найдены.")
        input("\nНажмите Enter для выхода...")
        sys.exit(1)
    print("\n" + "=" * 70)
    return devices


def choose_device(devices: list[dict]) -> dict:
    amd = [d for d in devices if d["is_amd"]]
    print("\nВыберите видеокарту:")
    print("  Номер устройства или Enter = лучший AMD / с наибольшим объёмом памяти")
    choice = safe_input("Номер устройства: ")
    if choice == "":
        sel = max(amd, key=lambda x: x["mem"]) if amd else max(devices, key=lambda x: x["mem"])
        print(f"\n-> {sel['name']}")
        return sel
    try:
        num = int(choice)
        for d in devices:
            if d["index"] == num:
                print(f"\n-> {d['name']}")
                return d
    except ValueError:
        pass
    print("Некорректный ввод, выбрано первое устройство.")
    return devices[0]


def ask_iterations(default: int = 4) -> int:
    print("\nКоличество проходов (1-100)")
    print(f"  По умолчанию: {default}  |  Для надёжной проверки: 15-30")
    val = safe_input(f"Проходы (Enter={default}): ")
    if val == "":
        return default
    try:
        return max(1, min(int(val), 100))
    except ValueError:
        return default


def ask_mem_percent(default: int = 90) -> int:
    print("\nРазмер буфера в % от макс. выделяемого блока (10-95)")
    print(f"  Рекомендуется 80-90  |  По умолчанию: {default}")
    val = safe_input(f"Процент (Enter={default}): ")
    if val == "":
        return default
    try:
        return max(10, min(int(val), 95))
    except ValueError:
        return default


def ask_save_log() -> bool:
    ans = safe_input("\nСохранить отчёт в logs/? (y/n, Enter=y): ", "y").lower()
    return ans in ("", "y", "yes", "д", "да")


# ============================================================
#  Наборы тестов — меню выбора
# ============================================================

BASIC_PATTERNS = [
    ("zeros",   "Нули             0x00000000", "solid", 0x00000000),
    ("ones",    "Единицы          0xFFFFFFFF", "solid", 0xFFFFFFFF),
    ("aa",      "AA               0xAAAAAAAA", "solid", 0xAAAAAAAA),
    ("55",      "55               0x55555555", "solid", 0x55555555),
    ("addr",    "Адресный шаблон",             "addr",  None),
    ("random",  "Случайные данные",            "random", None),
    ("chk1",    "Шахматы 0x0F0F0F0F",          "solid", 0x0F0F0F0F),
    ("chk2",    "Шахматы 0xF0F0F0F0",          "solid", 0xF0F0F0F0),
]

ADVANCED_PATTERNS = [
    ("walk1",   "Бегущая единица (1)",         "walking", 1),
    ("walk0",   "Бегущий ноль (0)",            "walking", 0),
    ("movinv",  "Инверсии со сдвигом 0/1",     "movinv",  None),
    ("movrnd",  "Инверсии со сдвигом (случ.)", "movinv_r", None),
    ("block",   "Перемещение блоков",          "block",  None),
]

STRESS_PATTERNS = [
    ("fade",    "Удержание битов (fade)",       "fade",  90),
]

SUITES = {
    "1": ("Быстрый",       "Только базовые шаблоны",                         BASIC_PATTERNS),
    "2": ("Стандартный",   "Базовые + расширенные (рекомендуется)",           BASIC_PATTERNS + ADVANCED_PATTERNS),
    "3": ("Полный",        "Все шаблоны + удержание битов (~1.5+ мин)",     BASIC_PATTERNS + ADVANCED_PATTERNS + STRESS_PATTERNS),
    "4": ("Расширенный",   "Только walking / movinv / block",                 ADVANCED_PATTERNS),
    "5": ("Удержание",     "Только тест удержания битов (долгое ожидание)",   STRESS_PATTERNS),
}


def choose_suite() -> tuple[str, list]:
    print("\n" + "=" * 70)
    print("  НАБОР ТЕСТОВ")
    print("=" * 70)
    print("  1  Быстрый      - базовые шаблоны (нули/единицы/AA/55/адрес/случ./шахматы)")
    print("  2  Стандартный  - базовые + бегущие биты + инверсии + перемещение блоков")
    print("  3  Полный       - всё сразу + удержание битов (долго, ~1.5+ мин)")
    print("  4  Расширенный  - только walking / movinv / block")
    print("  5  Удержание    - только тест удержания битов (долгое ожидание)")
    print()
    print("  Примечание: для глубокой аппаратной диагностики чипов используйте также")
    print("  memtest_vulkan (Vulkan, больше шаблонов, GitHub GpuZelenograd).")
    print()
    choice = safe_input("Набор (1-5, Enter=2 Стандартный): ", "2")
    if choice not in SUITES:
        choice = "2"
    name, desc, patterns = SUITES[choice]
    print(f"\n-> Набор: {name} — {desc}")
    print(f"   Шаблонов: {len(patterns)}")
    return name, patterns


# ============================================================
#  Запуск шаблонов
# ============================================================

def gpu_write_read(queue, gpu_buf, host: np.ndarray, result: np.ndarray) -> int:
    """Записать host -> GPU, прочитать GPU -> result, вернуть число ошибок."""
    cl.enqueue_copy(queue, gpu_buf, host)
    queue.finish()
    cl.enqueue_copy(queue, result, gpu_buf)
    queue.finish()
    return int(np.count_nonzero(result != host))


def run_solid(queue, gpu_buf, host, result, value: int) -> int:
    host.fill(value)
    return gpu_write_read(queue, gpu_buf, host, result)


def run_addr(queue, gpu_buf, host, result) -> int:
    host[:] = np.arange(host.size, dtype=np.uint32)
    return gpu_write_read(queue, gpu_buf, host, result)


def run_random(queue, gpu_buf, host, result) -> int:
    host[:] = np.random.randint(0, 2**32, size=host.size, dtype=np.uint32)
    return gpu_write_read(queue, gpu_buf, host, result)


def run_walking(queue, gpu_buf, host, result, walk_one: int) -> int:
    """
    Бегущий бит по каждой позиции 32-битного слова.
    walk_one=1: единица бежит по 0..31
    walk_one=0: ноль бежит по полю из единиц
    """
    errors = 0
    bit_positions = list(range(32))
    for bit in bit_positions:
        if walk_one:
            host.fill(np.uint32(1 << bit))
        else:
            host.fill(np.uint32(0xFFFFFFFF ^ (1 << bit)))
        errors += gpu_write_read(queue, gpu_buf, host, result)
    return errors


def run_movinv(queue, gpu_buf, host, result, use_random: bool = False) -> int:
    """
    Инверсии со сдвигом:
    1) заполнить шаблон, проверить
    2) заполнить инверсию, проверить
    """
    errors = 0
    rounds = 3 if use_random else 2
    for r in range(rounds):
        if use_random:
            pattern = np.random.randint(0, 2**32, size=host.size, dtype=np.uint32)
        else:
            pattern = np.full(host.size, 0xFFFFFFFF if r % 2 == 0 else 0x00000000, dtype=np.uint32)

        host[:] = pattern
        errors += gpu_write_read(queue, gpu_buf, host, result)

        host[:] = np.bitwise_xor(pattern, np.uint32(0xFFFFFFFF))
        errors += gpu_write_read(queue, gpu_buf, host, result)
    return errors


def run_block_move(queue, gpu_buf, host, result) -> int:
    """
    Нагрузка перемещением блоков:
    1) записать адресный шаблон
    2) прочитать половины и скопировать блоки со сдвигом
    3) проверить согласованность данных
    """
    errors = 0
    n = host.size
    half = n // 2
    if half < 1024:
        return run_addr(queue, gpu_buf, host, result)

    host[:] = np.arange(n, dtype=np.uint32)
    errors += gpu_write_read(queue, gpu_buf, host, result)

    cl.enqueue_copy(queue, result, gpu_buf)
    queue.finish()

    moved = result.copy()
    moved[half:] = result[:half]
    host[:] = moved
    errors += gpu_write_read(queue, gpu_buf, host, result)

    cl.enqueue_copy(queue, result, gpu_buf)
    queue.finish()
    moved = result.copy()
    moved[:half] = result[half:]
    host[:] = moved
    errors += gpu_write_read(queue, gpu_buf, host, result)

    return errors


def run_bit_fade(queue, gpu_buf, host, result, wait_sec: int = 90) -> int:
    """
    Удержание битов (bit fade):
    Запись шаблона, пауза, обратное чтение — выявляет слабые ячейки памяти.
    """
    print(f"\n    Bit fade: запись шаблона, ожидание {wait_sec} с (не закрывайте окно)...")
    host[:] = np.random.randint(0, 2**32, size=host.size, dtype=np.uint32)
    expected = host.copy()
    cl.enqueue_copy(queue, gpu_buf, host)
    queue.finish()

    t_end = time.time() + wait_sec
    while True:
        left = int(t_end - time.time())
        if left <= 0:
            break
        print(f"\r    Ожидание: осталось {left:4d} с...  ", end="", flush=True)
        time.sleep(min(1.0, left))
    print("\r    Ожидание завершено.          ")

    cl.enqueue_copy(queue, result, gpu_buf)
    queue.finish()
    return int(np.count_nonzero(result != expected))


# ============================================================
#  Выделение буфера и основной цикл теста
# ============================================================

def allocate_buffer(ctx, max_alloc: int, percent: int):
    mf = cl.mem_flags
    fracs = [percent / 100.0]
    for f in (0.75, 0.50, 0.35, 0.25):
        if f < fracs[0] - 0.01:
            fracs.append(f)
    last_err = None
    for frac in fracs:
        size = (int(max_alloc * frac) // 4) * 4
        if size < 8 * 1024 * 1024:
            continue
        try:
            buf = cl.Buffer(ctx, mf.READ_WRITE, size=size)
            return buf, size, size // 4
        except cl.Error as e:
            last_err = e
            print(f"  Не удалось выделить {human_size(size)}, пробуем меньше...")
    raise RuntimeError(f"Не удалось выделить буфер на GPU ({last_err})")


def run_test(dev_info: dict, iterations: int, mem_percent: int,
             suite_name: str, patterns: list, save_log: bool) -> None:
    device = dev_info["device"]
    name = dev_info["name"]
    mem_type = dev_info["mem_type"]

    print("\n" + "=" * 70)
    print("  ПАРАМЕТРЫ ТЕСТА")
    print("=" * 70)
    print(f"  GPU            : {name}")
    print(f"  Производитель : {dev_info['vendor']}  [{dev_info['vlabel']}]")
    print(f"  Тип памяти     : {mem_type}")
    print(f"  Всего VRAM     : {human_size(device.global_mem_size)}")
    print(f"  Макс. выделение: {human_size(device.max_mem_alloc_size)}")
    print(f"  Цель буфера    : {mem_percent}%")
    print(f"  Набор          : {suite_name} (групп шаблонов: {len(patterns)})")
    print(f"  Проходов       : {iterations}")
    print("=" * 70)

    if dev_info["is_intel"] and not dev_info["is_amd"] and not dev_info["is_nvidia"]:
        print("\nВНИМАНИЕ: выбрана встроенная графика Intel (iGPU).")
        ans = safe_input("Продолжить? (y/n): ").lower()
        if ans not in ("y", "yes", "д", "да"):
            print("Отменено.")
            return

    ctx = cl.Context([device])
    queue = cl.CommandQueue(ctx)

    try:
        gpu_buf, target_bytes, num_elements = allocate_buffer(
            ctx, int(device.max_mem_alloc_size), mem_percent
        )
    except RuntimeError as e:
        print(f"\nОШИБКА: {e}")
        return

    print(f"\nТестовый буфер : {human_size(target_bytes)}  ({num_elements:,} uint32)")
    print()

    host = np.empty(num_elements, dtype=np.uint32)
    result = np.empty(num_elements, dtype=np.uint32)

    total_steps = iterations * len(patterns)
    step = 0
    total_errors = 0
    per_pattern: dict[str, int] = {}
    t0_all = time.time()

    print(f"Всего шагов: {total_steps}")
    print("-" * 70)

    for it in range(1, iterations + 1):
        print(f"\n--- Проход {it}/{iterations} ---")
        for pid, pname, kind, extra in patterns:
            step += 1
            bar = progress_bar(step, total_steps)
            print(f"  {bar}  {pname:<28} ", end="", flush=True)
            t0 = time.time()
            try:
                if kind == "solid":
                    err = run_solid(queue, gpu_buf, host, result, int(extra))
                elif kind == "addr":
                    err = run_addr(queue, gpu_buf, host, result)
                elif kind == "random":
                    err = run_random(queue, gpu_buf, host, result)
                elif kind == "walking":
                    err = run_walking(queue, gpu_buf, host, result, int(extra))
                elif kind == "movinv":
                    err = run_movinv(queue, gpu_buf, host, result, use_random=False)
                elif kind == "movinv_r":
                    err = run_movinv(queue, gpu_buf, host, result, use_random=True)
                elif kind == "block":
                    err = run_block_move(queue, gpu_buf, host, result)
                elif kind == "fade":
                    err = run_bit_fade(queue, gpu_buf, host, result, wait_sec=int(extra) if extra else 90)
                else:
                    err = 0
            except cl.Error as e:
                print(f"Ошибка OpenCL: {e}")
                err = 1

            total_errors += err
            per_pattern[pname] = per_pattern.get(pname, 0) + err
            dt = time.time() - t0
            if err == 0:
                print(f"ОК   ({dt:5.1f} с)")
            else:
                print(f"ОШБ {err} ({dt:5.1f} с)")

    total_time = time.time() - t0_all
    print(f"\n  {progress_bar(total_steps, total_steps)}  Готово")

    print("\n" + "=" * 70)
    print("  РЕЗУЛЬТАТ")
    print("=" * 70)
    print(f"  GPU         : {name}")
    print(f"  Вендор      : {dev_info['vlabel']}")
    print(f"  Тип памяти  : {mem_type}")
    print(f"  Набор       : {suite_name}")
    print(f"  Буфер       : {human_size(target_bytes)}")
    print(f"  Проходов    : {iterations}")
    print(f"  Время       : {total_time:.1f} с")

    if total_errors == 0:
        print("\n  ИТОГ: Ошибок не обнаружено. Память выглядит исправной.")
        verdict = "PASS"
    else:
        print(f"\n  ИТОГ: Обнаружено ошибок: {total_errors}")
        print("  Разбивка по шаблонам:")
        for pn, pe in per_pattern.items():
            if pe:
                print(f"    {pn}: {pe}")
        print("  Для более глубокой диагностики чипов используйте также memtest_vulkan.")
        verdict = "FAIL"
    print("=" * 70)

    if save_log:
        path = log_path()
        ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lines = [
            f"===== VRAM Tester {VERSION}  {ts} =====",
            f"GPU         : {name}",
            f"Vendor      : {dev_info['vendor']} [{dev_info['vlabel']}]",
            f"Memory type : {mem_type}",
            f"Suite       : {suite_name}",
            f"Total VRAM  : {human_size(device.global_mem_size)}",
            f"Buffer      : {human_size(target_bytes)} ({mem_percent}%)",
            f"Passes      : {iterations}",
            f"Duration    : {total_time:.1f} s",
            f"Errors      : {total_errors}",
            f"Verdict     : {verdict}",
        ]
        if total_errors:
            lines.append("Pattern errors:")
            for pn, pe in per_pattern.items():
                if pe:
                    lines.append(f"  {pn}: {pe}")
        lines.append("")
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
            print(f"\nОтчёт сохранён: {path}")
        except Exception as e:
            print(f"\nНе удалось сохранить лог: {e}")


def main() -> None:
    print("=" * 70)
    print(f"  VRAM Tester v{VERSION}  (OpenCL + ADL + полный сбор сведений)")
    print("  Наборы: Быстрый | Стандартный | Полный | Расширенный | Удержание")
    print("=" * 70)
    print()
    print("  1  Полная информация о GPU (все источники) + тест памяти")
    print("  2  Только тест видеопамяти (без полного сбора сведений)")
    print("  3  Только полная информация о GPU (без теста)")
    print()
    mode = safe_input("Режим (1-3, Enter=1): ", "1")
    if mode not in ("1", "2", "3"):
        mode = "1"

    if mode in ("1", "3"):
        print()
        print_and_collect_inventory(save=True)
        if mode == "3":
            print()
            input("Нажмите Enter для выхода...")
            return

    print()
    print("Опрос драйвера AMD (ADL)...")
    adl_info = get_adl_memory_info()
    if adl_info:
        print(f"  ADL: ОК, адаптеров: {len(adl_info)}")
    else:
        print("  ADL: недоступен (используется эвристика)")
    print()

    devices = list_devices(adl_info)
    selected = choose_device(devices)
    suite_name, patterns = choose_suite()
    iterations = ask_iterations(4)
    mem_percent = ask_mem_percent(90)
    save_log = ask_save_log()

    run_test(selected, iterations, mem_percent, suite_name, patterns, save_log)

    print()
    input("Нажмите Enter для выхода...")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nПрервано пользователем.")
        input("Нажмите Enter для выхода...")
    except Exception as e:
        print(f"\nКритическая ошибка: {e}")
        traceback.print_exc()
        input("\nНажмите Enter для выхода...")
