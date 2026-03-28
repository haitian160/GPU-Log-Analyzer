# GPU Log Analyzer

[English](./README.en.md) | [中文](./README.md)

NVIDIA GPU Log Analysis Tool - Parse nvidia-bug-report.log files, extract GPU hardware information, analyze XID errors and provide troubleshooting recommendations.

## Features

- 📂 **Log Parsing** - Supports ZIP, LOG, GZ format log files
- 🖥️ **GPU Info Extraction** - Automatically extract GPU model, serial number, memory, driver version, etc.
- 🔍 **Health Status Check** - Temperature, performance state, ECC errors, fan speed, etc.
- ⚠️ **XID Error Analysis** - Parse XID errors and provide professional diagnostic recommendations
- 🌐 **Web Interface** - Modern web UI, easy to use

## Requirements

- Python 3.8+
- Flask
- NVIDIA GPU (for log analysis)

## Installation

```bash
# Clone the repository
git clone https://github.com/haitian160/GPU-Log-Analyzer.git
cd GPU-Log-Analyzer

# Install dependencies
pip install -r requirements.txt
```

## Usage

### Start the Application

```bash
python app.py
```

The service will automatically open a browser to http://127.0.0.1:5000

### Upload Log for Analysis

1. Visit the web interface
2. Upload `nvidia-bug-report.log.gz` or ZIP format log file
3. Click "Analyze" button
4. View GPU info, XID errors, and health status

### Build Executable

```bash
# Windows
pyinstaller build_windows.bat

# Or run directly
pyinstaller build.spec
```

After building, the executable is in the `dist` directory.

## Project Structure

```
gpu-analyzer/
├── app.py                 # Flask main application
├── requirements.txt       # Python dependencies
├── build.spec            # PyInstaller config
├── modules/
│   ├── log_parser.py     # Log parsing module
│   ├── gpu_extractor.py  # GPU info extraction
│   ├── xid_analyzer.py   # XID error analysis
│   └── health_checker.py # Health status check
├── static/               # Static resources
├── templates/            # HTML templates
└── uploads/              # Upload directory
```

## XID Error Categories

| Category | Description | Severity |
|----------|-------------|----------|
| GPU_TIMEOUT | GPU timeout | High |
| ECC_ERROR | Memory ECC error | Critical |
| NVLINK_ERROR | NVLink connection error | High |
| FIFO_ERROR | FIFO queue error | Medium |
| THERMAL | Thermal throttling/overheating | Medium |
| POWER | Power issue | High |
| PCIE | PCIe connection issue | High |

## License

MIT License

## Contributing

Issues and Pull Requests are welcome!
