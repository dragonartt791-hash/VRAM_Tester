# VRAM Tester — Тестер видеопамяти RX Radeon и RTX (OpenCL)

### RX & RTX GPU VRAM Memory Tester for Windows (OpenCL)

[![Download on itch.io](https://img.shields.io/badge/Download-itch.io-fa5c5c?logo=itch.io&logoColor=white)](https://arturfilin.itch.io/vram-tester)
![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078D6?logo=windows&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12-3776AB?logo=python&logoColor=white)
![OpenCL](https://img.shields.io/badge/API-OpenCL-orange)
![AMD](https://img.shields.io/badge/GPU-AMD%20RX%20Radeon-ED1C24?logo=amd&logoColor=white)
![NVIDIA](https://img.shields.io/badge/GPU-NVIDIA%20RTX-76B900?logo=nvidia&logoColor=white)

[![GitHub release](https://img.shields.io/github/v/release/arturfilin/vram-tester)](https://github.com/arturfilin/vram-tester/releases)
[![Downloads](https://img.shields.io/github/downloads/arturfilin/vram-tester/total)](https://github.com/arturfilin/vram-tester/releases)
[![License](https://img.shields.io/github/license/arturfilin/vram-tester)](LICENSE)

**Язык / Language:** Русский / English

---

## 🇷🇺 Русский

Простая и быстрая утилита для Windows 10 / 11, которая проверяет видеопамять (VRAM) видеокарт **AMD RX Radeon** и **NVIDIA RTX** на ошибки записи и чтения с использованием OpenCL.

### Что делает программа

- Находит установленную видеокарту RX Radeon или RTX.
- Выделяет большой буфер в видеопамяти (VRAM).
- Записывает различные тестовые паттерны (нули, единицы, `0xAA`, `0x55`, адресный, случайный).
- Считывает данные обратно и сравнивает с эталоном.
- Показывает количество найденных ошибок и скорость работы памяти.

### Как запустить

#### Вариант 1: Готовый `.exe` (рекомендуется, Python не нужен)

1. Скачайте актуальную версию на **[itch.io](https://arturfilin.itch.io/vram-tester)** или со страницы **[Релизы (Releases)](https://github.com/arturfilin/vram-tester/releases)** на GitHub.
2. Распакуйте архив и запустите `VRAM_Tester.exe`.

#### Вариант 2: Запуск из исходников через Python

1. Установите последние официальные драйверы для вашей видеокарты:
   - **AMD Radeon:** AMD Software: Adrenalin Edition с сайта [amd.com](https://www.amd.com/en/support).
   - **NVIDIA:** GeForce Game Ready / Studio Driver с сайта [nvidia.com](https://www.nvidia.com/Download/index.aspx).
2. Установите **Python 3.10, 3.11 или 3.12** с [python.org](https://www.python.org/downloads/) (обязательно отметьте галочку **Add Python to PATH**).
3. Дважды кликните по файлу `run.bat` — он сам настроит окружение, установит зависимости и запустит тест.

**Ручной запуск (если `run.bat` не сработал):**  
Откройте терминал в папке с программой и выполните команды последовательно:

```powershell
python -m venv venv
venv\Scripts\python.exe -m pip install --upgrade pip
venv\Scripts\python.exe -m pip install numpy pyopencl
venv\Scripts\python.exe vram_test.py
```

### Решение проблем

**Если антивирус блокирует или удаляет `VRAM_Tester.exe`:**

- Это частое **ложное срабатывание (false positive)**: сборка PyInstaller без коммерческой цифровой подписи (Code Signing), со встроенным `memtest_vulkan.exe` и проверками WMI/реестра нередко попадает под эвристику или *Режим повышенной безопасности* (например, в Avast).
- Распакуйте архив в короткий путь без лишних вложенных папок (например, `C:\VRAM_Tester\` или `D:\VRAM_Tester\`), затем добавьте **только папку с программой** в исключения антивируса и при необходимости восстановите файл из карантина.
- Если не хотите добавлять `.exe` в исключения, используйте **Вариант 2** (запуск из исходников через `run.bat` / Python).
- Перед исключением убедитесь, что архив скачан из официального источника ([GitHub Releases](https://github.com/arturfilin/vram-tester/releases) или [itch.io](https://arturfilin.itch.io/vram-tester)), и при желании сверьте SHA-256 хеш релиза.

**Если программа не находит видеокарту:**

1. Переустановите драйверы видеокарты (RX или RTX) с чистой установкой.
2. **Для владельцев AMD:** попробуйте скрипт регистрации OpenCL ICD (запускать от имени администратора).

**Дополнительно:**  
Для более жёсткой и длительной стресс-проверки рекомендуется также использовать [memtest_vulkan](https://github.com/GpuZelenograd/memtest_vulkan).

---

## 🇬🇧 English

A simple and fast diagnostic utility for Windows 10 / 11 that tests **AMD RX Radeon** and **NVIDIA RTX** graphics card video memory (VRAM) for read/write errors using OpenCL.

### Features

- Automatically detects your RX Radeon or RTX GPU.
- Allocates a large buffer in video memory (VRAM).
- Writes various test patterns (zeros, ones, `0xAA`, `0x55`, address-based, and random).
- Reads data back and verifies integrity against expected values.
- Displays error count and memory bandwidth speed.

### How to Run

#### Option 1: Standalone `.exe` (Recommended, no Python required)

1. Download the latest build from **[itch.io](https://arturfilin.itch.io/vram-tester)** or the **[Releases](https://github.com/arturfilin/vram-tester/releases)** page on GitHub.
2. Extract the archive and run `VRAM_Tester.exe`.

#### Option 2: Run from source via Python

1. Make sure the latest official GPU drivers are installed:
   - **AMD Radeon:** AMD Software: Adrenalin Edition from [amd.com](https://www.amd.com/en/support).
   - **NVIDIA:** GeForce Game Ready / Studio Driver from [nvidia.com](https://www.nvidia.com/Download/index.aspx).
2. Install **Python 3.10, 3.11, or 3.12** from [python.org](https://www.python.org/downloads/) (be sure to check **"Add Python to PATH"**).
3. Double-click `run.bat` — it will automatically set up a virtual environment, install dependencies, and start the test.

**Manual launch (if `run.bat` fails):**  
Open a terminal inside the program folder and run the following commands one by one:

```powershell
python -m venv venv
venv\Scripts\python.exe -m pip install --upgrade pip
venv\Scripts\python.exe -m pip install numpy pyopencl
venv\Scripts\python.exe vram_test.py
```

### Troubleshooting

**If your antivirus blocks or quarantines `VRAM_Tester.exe`:**

- This is typically a **false positive**: a PyInstaller build without a commercial Code Signing certificate, bundling `memtest_vulkan.exe` and querying WMI/registry, can trigger heuristics or *Strict / Hardened Mode* (for example, in Avast).
- Extract the archive to a short path without deep nested folders (for example, `C:\VRAM_Tester\` or `D:\VRAM_Tester\`), add **only the program folder** to your antivirus exclusions, and restore the file from quarantine if needed.
- If you prefer not to whitelist the `.exe`, use **Option 2** (run from source via `run.bat` / Python).
- Before adding an exclusion, verify that the archive came from an official source ([GitHub Releases](https://github.com/arturfilin/vram-tester/releases) or [itch.io](https://arturfilin.itch.io/vram-tester)), and check the release SHA-256 hash if provided.

**If the program does not detect your GPU:**

1. Perform a clean reinstall of your GPU drivers (AMD or NVIDIA).
2. **For AMD users:** try running the OpenCL ICD registration script (run as Administrator).

**Additional Tools:**  
For heavier and longer stress-testing, it is also recommended to use [memtest_vulkan](https://github.com/GpuZelenograd/memtest_vulkan).