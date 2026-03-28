# GPU Log Analyzer

[English](./README.en.md) | 中文

NVIDIA GPU 日志分析工具 - 解析 nvidia-bug-report.log 文件，提取 GPU 硬件信息，分析 XID 错误并提供故障诊断建议。

## 功能特性

- 📂 **日志解析** - 支持 ZIP、LOG、GZ 格式的日志文件
- 🖥️ **GPU 信息提取** - 自动提取 GPU 型号、序列号、显存、驱动版本等
- 🔍 **健康状态检查** - 温度、性能状态、ECC 错误、风扇速度等
- ⚠️ **XID 错误分析** - 解析 XID 错误并提供专业诊断建议
- 🌐 **Web 界面** - 现代化网页界面，操作简便

## 环境要求

- Python 3.8+
- Flask
- NVIDIA GPU（用于分析日志）

## 安装

```bash
# 克隆仓库
git clone https://github.com/haitian160/GPU-Log-Analyzer.git
cd GPU-Log-Analyzer

# 安装依赖
pip install -r requirements.txt
```

## 使用方法

### 启动应用

```bash
python app.py
```

服务启动后会自动打开浏览器访问 http://127.0.0.1:5000

### 上传日志分析

1. 访问 Web 界面
2. 上传 `nvidia-bug-report.log.gz` 或 ZIP 格式的日志文件
3. 点击"分析"按钮
4. 查看 GPU 信息、XID 错误和健康状态

### 打包为可执行文件

```bash
# Windows
pyinstaller build_windows.bat

# 或直接运行
pyinstaller build.spec
```

打包完成后，可执行文件位于 `dist` 目录。

## 项目结构

```
gpu-analyzer/
├── app.py                 # Flask 主应用
├── requirements.txt       # Python 依赖
├── build.spec            # PyInstaller 配置文件
├── modules/
│   ├── log_parser.py     # 日志解析模块
│   ├── gpu_extractor.py  # GPU 信息提取
│   ├── xid_analyzer.py   # XID 错误分析
│   └── health_checker.py # 健康状态检查
├── static/               # 静态资源
├── templates/            # HTML 模板
└── uploads/              # 上传文件目录
```

## XID 错误类别

| 类别 | 说明 | 严重程度 |
|------|------|----------|
| GPU_TIMEOUT | GPU 超时 | 高 |
| ECC_ERROR | 显存 ECC 错误 | 严重 |
| NVLINK_ERROR | NVLink 连接错误 | 高 |
| FIFO_ERROR | FIFO 队列错误 | 中 |
| THERMAL | 热节流/过热 | 中 |
| POWER | 电源问题 | 高 |
| PCIE | PCIe 连接问题 | 高 |

## 许可证

MIT License

## 贡献

欢迎提交 Issue 和 Pull Request！
