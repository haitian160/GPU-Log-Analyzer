# GPU日志分析软件 - 设计规范

## 1. 项目概述

**项目名称**: GPU Log Analyzer
**项目类型**: Web应用 (Flask + HTML/JS)
**核心功能**: 解析NVIDIA GPU日志文件，提取硬件信息，分析XID错误，提供故障诊断建议
**目标用户**: 系统管理员、运维工程师、GPU开发人员

## 2. 功能需求

### 2.1 日志处理
- 支持ZIP格式日志文件上传
- 自动解压ZIP文件
- 读取nvidia-bug-report.log日志内容
- 支持直接上传.log/.log.gz文件

### 2.2 GPU硬件信息提取
- GPU型号 (Product Name)
- 序列号 (Serial Number)
- GPU UUID
- 显存大小 (FB Memory Total)
- VBIOS版本
- 驱动版本 (Driver Version)
- Bus ID / PCI信息
- 显存使用情况 (Used/Free)

### 2.3 健康状态信息
- 当前温度 (Temperature)
- 性能状态 (Performance State)
- 电源管理状态
- ECC错误状态 (单bit/双bit)
- 风扇速度
- PCIe连接状态
- 时钟节流原因

### 2.4 XID错误分析
- 解析日志中的XID错误
- 对照XID错误文档进行分类
- 根据GPU型号给出专业建议
- 提供解决方案和下一步行动

## 3. 技术架构

### 3.1 后端 (Python/Flask)
```
gpu-analyzer/
├── app.py                 # Flask主应用
├── requirements.txt       # 依赖
├── modules/
│   ├── __init__.py
│   ├── log_parser.py      # 日志解析模块
│   ├── gpu_extractor.py   # GPU信息提取
│   ├── xid_analyzer.py    # XID错误分析
│   └── health_checker.py  # 健康状态检查
├── static/
│   └── css/
│   └── js/
└── templates/
    └── index.html
```

### 3.2 前端
- 单页应用 (SPA)
- 现代化UI设计
- 实时分析结果显示
- XID错误分类展示

## 4. XID错误分类

参考XID_Errors.pdf，错误分为以下类别：

| 分类 | 说明 | 严重程度 |
|------|------|----------|
| GPU_TIMEOUT | GPU超时 | 高 |
| ECC_ERROR | 显存ECC错误 | 严重 |
| NVLINK_ERROR | NVLink连接错误 | 高 |
| FIFO_ERROR | FIFO队列错误 | 中 |
| THERMAL | 热节流/过热 | 中 |
| POWER | 电源问题 | 高 |
| PCIE | PCIe链接问题 | 高 |

## 5. 开发计划

### Phase 1: 基础框架 (已完成分析)
- [x] 分析参考日志结构
- [x] 分析XID错误文档
- [x] 确定数据提取模式

### Phase 2: 核心模块开发
- [ ] log_parser.py - 日志解析
- [ ] gpu_extractor.py - GPU信息提取
- [ ] xid_analyzer.py - XID分析引擎
- [ ] health_checker.py - 健康检查

### Phase 3: Web界面开发
- [ ] Flask后端API
- [ ] HTML/CSS/JS前端

### Phase 4: 测试验证
- [ ] 使用参考日志测试
- [ ] 验证输出准确性