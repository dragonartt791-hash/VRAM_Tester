#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сбор сведений о графических процессорах для тестера видеопамяти."""
from __future__ import annotations
import sys, os, json, datetime, subprocess, shutil
from typing import Any, Optional

def human_size(nbytes):
    n = float(nbytes)
    for unit in ("байт", "КБ", "МБ", "ГБ", "ТБ"):
        if abs(n) < 1024.0:
            return f"{n:.2f} {unit}"
        n /= 1024.0
    return f"{n:.2f} ПБ"

def run_cmd(args, timeout=25):
    try:
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
            encoding="utf-8", errors="replace", creationflags=flags)
        return p.returncode, p.stdout or "", p.stderr or ""
    except FileNotFoundError:
        return -1, "", "not found"
    except subprocess.TimeoutExpired:
        return -2, "", "timeout"
    except Exception as e:
        return -3, "", str(e)

def run_ps(script, timeout=30):
    code, out, err = run_cmd(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
        timeout=timeout)
    return out if code == 0 else (out + "\n" + err).strip()

def collect_wmi_gpus():
    script = r"""
$ErrorActionPreference = 'SilentlyContinue'
Get-CimInstance Win32_VideoController | ForEach-Object {
    [PSCustomObject]@{
        Name = $_.Name
        AdapterRAM = $_.AdapterRAM
        AdapterDACType = $_.AdapterDACType
        DriverVersion = $_.DriverVersion
        DriverDate = if ($_.DriverDate) { $_.DriverDate.ToString('yyyy-MM-dd') } else { '' }
        VideoProcessor = $_.VideoProcessor
        VideoModeDescription = $_.VideoModeDescription
        CurrentRefreshRate = $_.CurrentRefreshRate
        MaxRefreshRate = $_.MaxRefreshRate
        MinRefreshRate = $_.MinRefreshRate
        CurrentHorizontalResolution = $_.CurrentHorizontalResolution
        CurrentVerticalResolution = $_.CurrentVerticalResolution
        CurrentBitsPerPixel = $_.CurrentBitsPerPixel
        PNPDeviceID = $_.PNPDeviceID
        Status = $_.Status
        Availability = $_.Availability
        DeviceID = $_.DeviceID
        InstalledDisplayDrivers = $_.InstalledDisplayDrivers
    }
} | ConvertTo-Json -Depth 4
"""
    out = run_ps(script)
    if not out.strip():
        return []
    try:
        data = json.loads(out)
        return [data] if isinstance(data, dict) else data
    except json.JSONDecodeError:
        return []

def collect_wmi_pnpc_display():
    script = r"""
$ErrorActionPreference = 'SilentlyContinue'
Get-CimInstance Win32_PnPSignedDriver | Where-Object { $_.DeviceClass -eq 'DISPLAY' } |
ForEach-Object {
    [PSCustomObject]@{
        DeviceName = $_.DeviceName
        DriverVersion = $_.DriverVersion
        DriverDate = if ($_.DriverDate) { $_.DriverDate.ToString('yyyy-MM-dd') } else { '' }
        Manufacturer = $_.Manufacturer
        InfName = $_.InfName
        IsSigned = $_.IsSigned
        DeviceID = $_.DeviceID
    }
} | ConvertTo-Json -Depth 3
"""
    out = run_ps(script)
    if not out.strip():
        return []
    try:
        data = json.loads(out)
        return [data] if isinstance(data, dict) else data
    except json.JSONDecodeError:
        return []

def collect_registry_gpu():
    script = r"""
$ErrorActionPreference = 'SilentlyContinue'
$path = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}'
Get-ChildItem $path -ErrorAction SilentlyContinue | ForEach-Object {
    $p = $_.PSPath
    $num = $_.PSChildName
    if ($num -match '^\d{4}$') {
        $desc = (Get-ItemProperty $p -Name DriverDesc -ErrorAction SilentlyContinue).DriverDesc
        $ver  = (Get-ItemProperty $p -Name DriverVersion -ErrorAction SilentlyContinue).DriverVersion
        $date = (Get-ItemProperty $p -Name DriverDate -ErrorAction SilentlyContinue).DriverDate
        $prov = (Get-ItemProperty $p -Name ProviderName -ErrorAction SilentlyContinue).ProviderName
        $mem  = (Get-ItemProperty $p -Name 'HardwareInformation.qwMemorySize' -ErrorAction SilentlyContinue).'HardwareInformation.qwMemorySize'
        $chip = (Get-ItemProperty $p -Name 'HardwareInformation.ChipType' -ErrorAction SilentlyContinue).'HardwareInformation.ChipType'
        $dac  = (Get-ItemProperty $p -Name 'HardwareInformation.DacType' -ErrorAction SilentlyContinue).'HardwareInformation.DacType'
        $bios = (Get-ItemProperty $p -Name 'HardwareInformation.BiosString' -ErrorAction SilentlyContinue).'HardwareInformation.BiosString'
        if ($desc) {
            [PSCustomObject]@{
                Index = $num
                DriverDesc = $desc
                DriverVersion = $ver
                DriverDate = $date
                ProviderName = $prov
                MemoryBytes = $mem
                ChipType = if ($chip -is [byte[]]) { [System.Text.Encoding]::Unicode.GetString($chip).Trim([char]0) } else { $chip }
                DacType = if ($dac -is [byte[]]) { [System.Text.Encoding]::Unicode.GetString($dac).Trim([char]0) } else { $dac }
                BiosString = if ($bios -is [byte[]]) { [System.Text.Encoding]::Unicode.GetString($bios).Trim([char]0) } else { $bios }
            }
        }
    }
} | ConvertTo-Json -Depth 3
"""
    out = run_ps(script)
    if not out.strip():
        return []
    try:
        data = json.loads(out)
        return [data] if isinstance(data, dict) else data
    except json.JSONDecodeError:
        return []

def collect_nvidia_smi():
    if not shutil.which("nvidia-smi"):
        return ""
    code, out, err = run_cmd([
        "nvidia-smi",
        "--query-gpu=index,name,uuid,driver_version,vbios_version,memory.total,memory.used,memory.free,"
        "temperature.gpu,temperature.memory,utilization.gpu,utilization.memory,power.draw,power.limit,"
        "clocks.current.graphics,clocks.current.memory,pcie.link.gen.current,pcie.link.width.current",
        "--format=csv"
    ], timeout=15)
    if code != 0:
        code2, out2, _ = run_cmd(["nvidia-smi"], timeout=15)
        return out2 if code2 == 0 else ""
    return out

def collect_vulkaninfo():
    for name in ("vulkaninfo", "vulkaninfoSDK"):
        if shutil.which(name):
            code, out, err = run_cmd([name, "--summary"], timeout=20)
            if code == 0 and out.strip():
                return out
            code, out, err = run_cmd([name], timeout=20)
            if out.strip():
                lines = out.splitlines()
                if len(lines) > 120:
                    return "\n".join(lines[:120]) + "\n... (truncated)"
                return out
    return ""

def collect_opencl_full():
    try:
        import pyopencl as cl
    except ImportError:
        return [{"error": "Модуль PyOpenCL не установлен. Установите зависимости из requirements.txt."}]
    result = []
    try:
        platforms = cl.get_platforms()
    except Exception as e:
        return [{"error": f"Не удалось получить список платформ OpenCL: {e}"}]
    prop_map = [
        ("TYPE", "type"), ("VENDOR_ID", "vendor_id"),
        ("MAX_COMPUTE_UNITS", "max_compute_units"),
        ("MAX_WORK_GROUP_SIZE", "max_work_group_size"),
        ("MAX_CLOCK_FREQUENCY", "max_clock_frequency_mhz"),
        ("ADDRESS_BITS", "address_bits"),
        ("MAX_MEM_ALLOC_SIZE", "max_mem_alloc_size"),
        ("GLOBAL_MEM_SIZE", "global_mem_size"),
        ("LOCAL_MEM_SIZE", "local_mem_size"),
        ("GLOBAL_MEM_CACHE_SIZE", "global_mem_cache_size"),
        ("OPENCL_C_VERSION", "opencl_c_version"),
        ("DRIVER_VERSION", "driver_version"),
        ("VERSION", "version"), ("PROFILE", "profile"),
        ("EXTENSIONS", "extensions"),
        ("AVAILABLE", "available"),
        ("HOST_UNIFIED_MEMORY", "host_unified_memory"),
        ("ERROR_CORRECTION_SUPPORT", "error_correction_support"),
        ("IMAGE_SUPPORT", "image_support"),
    ]
    for plat in platforms:
        pinfo = {
            "platform_name": plat.name.strip(),
            "platform_vendor": plat.vendor.strip(),
            "platform_version": plat.version.strip(),
            "devices": [],
        }
        try:
            devs = plat.get_devices()
        except Exception:
            devs = []
        for dev in devs:
            d = {"name": dev.name.strip(), "vendor": dev.vendor.strip()}
            for attr, key in prop_map:
                try:
                    raw = dev.get_info(getattr(cl.device_info, attr))
                    if isinstance(raw, int) and key.endswith("_size"):
                        d[key] = raw
                        d[key + "_human"] = human_size(raw)
                    else:
                        d[key] = str(raw) if not isinstance(raw, (int, float, bool, str)) else raw
                except Exception:
                    pass
            try:
                d["max_work_item_sizes"] = list(dev.max_work_item_sizes)
            except Exception:
                pass
            pinfo["devices"].append(d)
        result.append(pinfo)
    return result
