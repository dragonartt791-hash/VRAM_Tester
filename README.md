<div align="center">

# Тестер видеопамяти AMD Radeon и NVIDIA (OpenCL)
### AMD Radeon & NVIDIA GPU VRAM Memory Tester (OpenCL)

![Platform](https://shields.io)
![Python](https://shields.io)
![OpenCL](https://shields.io)
![AMD](https://shields.io)
![NVIDIA](https://shields.io)

[![GitHub release](https://shields.io)](https://github.com)
[![Downloads](https://shields.io)](https://github.com)
[![License](https://shields.io)](LICENSE)

**Язык / Language:** [🇷🇺 Русский](#-русский) | [🇬🇧 English](#-english)

</div>

---

## 🇷🇺 Русский

Простая и быстрая утилита для Windows 10 / 11, которая проверяет видеопамять (VRAM) видеокарт **AMD Radeon** и **NVIDIA** на ошибки записи и чтения с использованием OpenCL.

### Что делает программа
* Находит установленную видеокарту AMD Radeon или NVIDIA.
* Выделяет большой буфер в видеопамяти.
* Записывает различные тестовые паттерны (нули, единицы, `0xAA`, `0x55`, адресный, случайный).
* Считывает данные обратно и сравнивает с эталоном.
* Показывает количество найденных ошибок и скорость работы памяти.

### Как запустить

#### Вариант 1: Готовый `.exe` (рекомендуется, Python не нужен)
1. Скачайте актуальную версию на странице **[Релизы (Releases)](https://github.com)**.
2. Распакуйте архив и запустите `VRAM_Tester.exe`.

#### Вариант 2: Запуск из исходников через Python
1. Установите последние официальные драйверы для вашей видеокарты:
   * **AMD Radeon:** AMD Software: Adrenalin Edition с сайта [amd.com](https://amd.com).
   * **NVIDIA:** GeForce Game Ready / Studio Driver с сайта [nvidia.com](https://nvidia.com).
2. Установите **Python 3.10, 3.11 или 3.12** с [python.org](https://python.org) (обязательно отметьте галочку **Add Python to PATH**).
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

**Если программа не находит видеокарту:**
1. Переустановите драйверы видеокарты (AMD или NVIDIA) с чистой установкой.
2. **Для владельцев AMD:** попробуйте скрипт регистрации OpenCL ICD — [OpenCL-AMD-GPU](https://github.com) (запускать от имени администратора).

**Дополнительно:**
Для более жёсткой и длительной стресс-проверки рекомендуется также использовать [memtest_vulkan](https://github.com).

---

## 🇬🇧 English

A simple and fast utility for Windows 10 / 11 that tests **AMD Radeon** and **NVIDIA** graphics card video memory (VRAM) for read/write errors using OpenCL.

### Features
* Automatically detects your AMD Radeon or NVIDIA GPU.
* Allocates a large buffer in video memory (VRAM).
* Writes various test patterns (zeros, ones, `0xAA`, `0x55`, address-based, and random).
* Reads data back and verifies integrity against expected values.
* Displays error count and memory bandwidth speed.

### How to Run

#### Option 1: Standalone `.exe` (Recommended, no Python required)
1. Download the latest archive from the **[Releases](https://github.com)** page.
2. Extract the archive and run `VRAM_Tester.exe`.

#### Option 2: Run from source via Python
1. Make sure the latest official GPU drivers are installed:
   * **AMD Radeon:** AMD Software: Adrenalin Edition from [amd.com](https://amd.com).
   * **NVIDIA:** GeForce Game Ready / Studio Driver from [nvidia.com](https://nvidia.com).
2. Install **Python 3.10, 3.11, or 3.12** from [python.org](https://python.org) (be sure to check **"Add Python to PATH"**).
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

**If the program does not detect your GPU:**
1. Perform a clean reinstall of your GPU drivers (AMD or NVIDIA).
2. **For AMD users:** try running the OpenCL ICD registration script — [OpenCL-AMD-GPU](https://github.com) (run as Administrator).

**Additional Tools:**
For heavier and longer stress-testing, it is also recommended to use [memtest_vulkan](https://github.com).
