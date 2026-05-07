# BeatForge 用户使用手册

## 工业化音乐制作系统 v0.1.0

---

## 目录

1. [系统简介](#1-系统简介)
2. [安装指南](#2-安装指南)
3. [快速开始](#3-快速开始)
4. [功能详解](#4-功能详解)
5. [工作流程](#5-工作流程)
6. [GUI界面说明](#6-gui界面说明)
7. [CLI命令行使用](#7-cli命令行使用)
8. [AI生成指南](#8-ai生成指南)
9. [FL Studio集成](#9-fl-studio集成)
10. [配置说明](#10-配置说明)
11. [故障排除](#11-故障排除)
12. [技术架构](#12-技术架构)

---

## 1. 系统简介

### 1.1 BeatForge 是什么？

BeatForge 是一套**参考曲目驱动的工业化音乐制作系统**。它的核心理念是：导入一首你喜欢的参考歌曲，系统自动帮你完成从"分析"到"出曲"的全流程，最终输出可以直接在 FL Studio 中打开的工程文件。

### 1.2 它能做什么？

| 功能 | 说明 |
|------|------|
| **音轨分离** | 将一首歌拆分为 6 个独立音轨：鼓、贝斯、人声、吉他、钢琴、其他 |
| **音乐分析** | 自动检测 BPM（速度）、调性、和弦进行、频谱特征 |
| **MIDI 提取** | 从每个音轨中提取 MIDI 音符数据 |
| **AI 生成** | 用 AI 生成全新的鼓组、贝斯、旋律等原创元素 |
| **工程组装** | 将所有素材组装成 FL Studio 工程文件 |

### 1.3 适用场景

- **Brazilian Funk（巴西放克）**：Tamborzão 节奏、重低音 808
- **Phonk**：Memphis 风格、Cowbell 节奏、暗黑合成器
- **Hard Bass**：Hardstyle 低音、反向贝斯、失真 Kick
- 以及其他电子音乐风格的参考制作

### 1.4 合规性说明

BeatForge 的设计理念是**风格借鉴而非抄袭**：

- 分离后的音轨仅作为分析参考
- MIDI 数据会经过量化、变奏处理
- AI 生成全新的鼓组、贝斯、旋律
- 频谱画像用于指导风格匹配，而非直接复制
- 用户在每个环节都有创意控制权

---

## 2. 安装指南

### 2.1 系统要求

| 项目 | 最低要求 | 推荐配置 |
|------|---------|---------|
| 操作系统 | Windows 10 / macOS 12 | Windows 11 |
| Python | 3.10+ | 3.11 |
| 内存 | 8GB | 16GB+ |
| 显卡 | 无（CPU可用） | NVIDIA GPU 6GB+ |
| 硬盘 | 5GB | 20GB+（含模型缓存） |
| FL Studio | 20.0+ | 21+ |

### 2.2 安装步骤

#### 步骤 1：安装 Python

前往 [python.org](https://www.python.org/downloads/) 下载 Python 3.11，安装时勾选 "Add to PATH"。

#### 步骤 2：克隆或下载项目

```bash
cd d:\xigao
```

#### 步骤 3：创建虚拟环境（推荐）

```bash
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux
```

#### 步骤 4：安装依赖

```bash
pip install -r requirements.txt
```

#### 步骤 5：验证安装

```bash
python -c "import beatforge; print('BeatForge', beatforge.__version__)"
```

### 2.3 GPU 加速（可选但强烈推荐）

如果有 NVIDIA 显卡，安装 CUDA 版 PyTorch：

```bash
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu118
```

验证 GPU：

```bash
python -c "import torch; print('CUDA:', torch.cuda.is_available())"
```

### 2.4 依赖说明

| 依赖包 | 用途 | 是否必须 |
|--------|------|---------|
| demucs | 音轨分离（Meta） | 是 |
| librosa | 音频分析 | 是 |
| basic-pitch | MIDI 提取（Spotify） | 是 |
| audiocraft | AI 音乐生成（Meta MusicGen） | 是 |
| torch / torchaudio | 深度学习框架 | 是 |
| pyflp | FL Studio 工程文件 | 是 |
| PyQt6 | 桌面 GUI | 是（GUI模式） |
| fastapi / uvicorn | Web 服务 | 是（Web模式） |
| essentia | 高级音乐分析 | 否 |

---

## 3. 快速开始

### 3.1 30秒快速体验

```bash
# 1. 进入项目目录
cd d:\xigao

# 2. 启动 Web 界面
python run_web.py

# 3. 浏览器自动打开 http://localhost:8000
# 4. 拖拽一首 MP3 到页面上
# 5. 点击 "Start Full Pipeline"
# 6. 等待处理完成，下载 FL Studio 工程
```

### 3.2 基本流程图

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  导入音频文件  │────▶│  自动分析处理  │────▶│  预览 & 编辑  │
│  MP3/WAV/FLAC│     │  分离/分析/AI │     │  试听各轨    │
└─────────────┘     └─────────────┘     └──────┬──────┘
                                               │
                                               ▼
                                        ┌─────────────┐
                                        │  导出到 FL    │
                                        │  Studio 工程  │
                                        └─────────────┘
```

---

## 4. 功能详解

### 4.1 音轨分离（Stem Separation）

**技术**：Meta Demucs v4（Hybrid Transformer Demucs）

将一首完整的歌曲拆分为独立的乐器轨道：

| 输出轨 | 说明 | 典型用途 |
|--------|------|---------|
| `drums.wav` | 鼓组 | 提取鼓 pattern、分析节奏 |
| `bass.wav` | 贝斯 | 提取贝斯线、分析低频 |
| `vocals.wav` | 人声 | 分离人声、分析旋律 |
| `guitar.wav` | 吉他 | 分析和弦、旋律线 |
| `piano.wav` | 钢琴 | 分析和弦进行 |
| `other.wav` | 其他 | 合成器、音效等 |

**模型选择**：

| 模型 | 分轨数 | 质量 | 速度 |
|------|--------|------|------|
| `htdemucs` | 4轨 | 好 | 快 |
| `htdemucs_ft` | 4轨 | 最好 | 中 |
| `htdemucs_6s` | 6轨 | 好 | 中 |

默认使用 `htdemucs_6s`（6轨），如需更高音质可切换为 `htdemucs_ft`。

### 4.2 音乐分析（Audio Analysis）

#### BPM 检测
- 算法：librosa 节拍跟踪
- 精度：±0.5 BPM
- 范围：60-200 BPM

#### 调性检测
- 算法：Krumhansl-Schmuckler 算法
- 输出：调名（C, D, E...）+ 大/小调
- 置信度：0.0-1.0

#### 和弦识别
- 算法：色度特征模板匹配
- 支持：大三、小三、属七、大七、小七和弦
- 输出：逐拍和弦进行

#### 频谱分析
- 频率能量分布：Sub Bass (20-60Hz) / Bass (60-250Hz) / Mid (250-4kHz) / High (4k-20kHz)
- MFCC 特征：音色指纹
- 频谱重心：明亮度指标
- 梅尔频谱图：可视化

### 4.3 MIDI 提取（MIDI Extraction）

**技术**：Spotify basic-pitch

从分离后的各音轨分别提取 MIDI：

- **drums → 鼓 MIDI**：Kick/Snare/HiHat 音符位置
- **bass → 贝斯 MIDI**：贝斯旋律线
- **piano/other → 和弦 MIDI**：和弦进行
- **vocals/guitar → 旋律 MIDI**：主旋律线

**后处理**：
- 节拍量化（对齐到网格）
- 去除低置信度音符
- GM 鼓映射标准化
- 力度归一化

### 4.4 AI 元素生成（AI Generation）

#### MusicGen（Meta）
- 输入：文本描述（如 "Brazilian funk drum pattern, 130 BPM"）
- 输出：8-30秒音频片段
- 模型大小：Small (300M) / Medium (1.5B) / Large (3.3B)
- 本地运行，无需联网

#### DrumRNN（Magenta）
- 输入：风格 + BPM
- 输出：鼓 pattern MIDI
- 支持：程序化生成 + Magenta RNN

#### 旋律/和弦生成
- 输入：调性 + 风格
- 输出：MIDI 文件
- 基于音乐理论的程序化生成

### 4.5 工程组装（FL Studio Assembly）

- 通过 `pyflp` 生成 `.flp` 工程文件
- 自动设置 BPM、音轨路由
- 原始分轨标绿色，AI 生成标橙色
- 同时输出组织好的文件夹结构

---

## 5. 工作流程

### 5.1 完整工作流（Web 界面）

```
Step 1: 上传参考曲目
  └─ 拖拽或点击上传 MP3/WAV/FLAC 文件
  └─ 系统显示波形预览

Step 2: 音轨分离（自动，约2-5分钟）
  └─ Demucs 6轨分离
  └─ 显示6个分轨，可单独试听

Step 3: 音乐分析（自动，约30秒）
  └─ 检测 BPM、调性、和弦
  └─ 生成频谱画像

Step 4: MIDI 提取（自动，约1分钟）
  └─ 从各轨提取 MIDI
  └─ 显示提取的音符数量

Step 5: AI 生成（用户控制）
  └─ 选择生成类型（鼓/贝斯/旋律）
  └─ 选择风格（Funk/Phonk/Hard Bass）
  └─ 调整参数（BPM/时长）
  └─ 点击生成 → 试听 → 满意则保留

Step 6: 导出
  └─ 下载完整工程包（stems + midi + generated + FLP）
  └─ 在 FL Studio 中打开 FLP 文件
  └─ 进行最终混音和调整
```

### 5.2 单步操作

每个步骤也可以独立运行：

```bash
# 仅分离
python -c "
from beatforge.analyzers.stem_separator import StemSeparator
# ...
"

# 仅分析
# 仅提取 MIDI
# 仅生成 AI 元素
```

---

## 6. GUI 界面说明

### 6.1 启动 GUI

```bash
# PyQt6 桌面版
python -m beatforge.app

# Web 版（推荐，更美观）
python run_web.py
```

### 6.2 Web 界面布局

```
┌─────────────────────────────────────────────────────────────┐
│  BeatForge                              [Settings] [Help]   │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─ Upload ──────────────────────────────────────────────┐  │
│  │                                                       │  │
│  │            Drop your audio file here                  │  │
│  │            or click to browse                         │  │
│  │                                                       │  │
│  └───────────────────────────────────────────────────────┘  │
│                                                             │
│  ┌─ Pipeline ────────────────────────────────────────────┐  │
│  │                                                       │  │
│  │  [1. Separate] [2. Analyze] [3. Extract] [4. Generate]│  │
│  │                                                       │  │
│  │  Status: ████████████████░░░░ 75% - Analyzing...      │  │
│  │                                                       │  │
│  └───────────────────────────────────────────────────────┘  │
│                                                             │
│  ┌─ Results ─────────────────────────────────────────────┐  │
│  │  BPM: 130  │  Key: Am  │  Scale: minor  │  Chords: 4  │  │
│  └───────────────────────────────────────────────────────┘  │
│                                                             │
│  ┌─ Stems ───────────────────────────────────────────────┐  │
│  │  [Drums ▶] [Bass ▶] [Vocals ▶] [Guitar ▶] [Piano ▶]  │  │
│  └───────────────────────────────────────────────────────┘  │
│                                                             │
│  ┌─ AI Generator ────────────────────────────────────────┐  │
│  │  Style: [Brazilian Funk ▾]  Type: [Drums ▾]           │  │
│  │  BPM: [130]  Duration: [8s]                            │  │
│  │  [GENERATE]                                            │  │
│  └───────────────────────────────────────────────────────┘  │
│                                                             │
│  [Export to FL Studio]                                      │
└─────────────────────────────────────────────────────────────┘
```

### 6.3 界面操作说明

#### 上传音频
- 支持拖拽上传
- 支持点击浏览选择文件
- 支持格式：MP3、WAV、FLAC、OGG、M4A

#### 管道控制
- **Run Full Pipeline**：一键执行全流程
- **Separate**：仅执行音轨分离
- **Analyze**：仅执行音乐分析
- **Extract MIDI**：仅执行 MIDI 提取

#### 分轨试听
- 每个分轨有独立的播放按钮
- 可单独试听鼓、贝斯、人声等

#### AI 生成
- 选择风格：Brazilian Funk / Phonk / Hard Bass
- 选择类型：Drums / Bass / Melody / Chords
- 调整 BPM 和时长
- 可输入自定义提示词
- 生成后可试听，不满意可重新生成

#### 导出
- 点击 "Export to FL Studio" 下载完整工程包
- 包含：分轨 WAV、MIDI 文件、AI 生成素材、FLP 工程文件

---

## 7. CLI 命令行使用

### 7.1 基本用法

```bash
# 处理单个音频文件
python -m beatforge.app song.mp3

# 指定输出目录
python -m beatforge.app song.mp3 output/my_project
```

### 7.2 Python API 调用

```python
from beatforge.models.project_state import BeatForgeProject
from beatforge.models.audio_track import AudioTrack
from beatforge.analyzers.stem_separator import StemSeparator
from beatforge.analyzers.audio_analyzer import AudioAnalyzer
from beatforge.extractors.midi_extractor import MidiExtractor
from beatforge.generators.musicgen_generator import MusicGenGenerator

# 创建项目
project = BeatForgeProject.create("my_song")
project.reference_track = AudioTrack.from_file("song.mp3")

# 分离
separator = StemSeparator()
project.stems = separator.execute(project)

# 分析
analyzer = AudioAnalyzer()
project.analysis = analyzer.execute(project)

# 提取 MIDI
extractor = MidiExtractor()
project.midi_clips = extractor.execute(project)

# AI 生成
generator = MusicGenGenerator(model_size="medium")
project.generated_elements = generator.execute(project)

print(f"BPM: {project.bpm}, Key: {project.key}")
print(f"Stems: {len(project.stems)}")
print(f"MIDI clips: {len(project.midi_clips)}")
```

---

## 8. AI 生成指南

### 8.1 提示词技巧

好的提示词能显著提升生成质量：

| 风格 | 好的提示词 | 差的提示词 |
|------|-----------|-----------|
| 鼓组 | "Brazilian funk drum pattern, heavy kick, sharp snare, fast hi-hats, 130 BPM" | "drums" |
| 贝斯 | "Distorted 808 bass, heavy sub bass, A minor, punchy, Brazilian funk" | "bass line" |
| 旋律 | "Catchy synth melody, Brazilian funk, energetic, dance, A minor key" | "melody" |

### 8.2 风格关键词

#### Brazilian Funk
- `baile funk`, `Brazilian bass`, `tamborzão`, `heavy percussion`
- `distorted 808`, `fast hi-hats`, `sharp snare`

#### Phonk
- `Memphis phonk`, `cowbell`, `dark synth`, `distorted 808`
- `dark trap`, `eerie melody`

#### Hard Bass
- `hardstyle`, `reverse bass`, `hard bass`, `kick distortion`
- `four on the floor`, `euphoric melody`

### 8.3 生成参数

| 参数 | 范围 | 说明 |
|------|------|------|
| Temperature | 0.5-2.0 | 越高越随机，越低越保守。默认 1.0 |
| Top K | 50-500 | 采样范围。默认 250 |
| Duration | 1-30秒 | 生成时长。默认 8 秒 |
| Model Size | small/medium/large | 越大质量越好，但越慢 |

---

## 9. FL Studio 集成

### 9.1 导出内容

BeatForge 导出的工程包结构：

```
my_song_output/
├── stems/                  # 分离后的音轨
│   ├── drums.wav
│   ├── bass.wav
│   ├── vocals.wav
│   ├── guitar.wav
│   ├── piano.wav
│   └── other.wav
├── midi/                   # 提取的 MIDI
│   ├── drums.mid
│   ├── bass.mid
│   ├── melody.mid
│   └── chords.mid
├── generated/              # AI 生成的素材
│   ├── drums_xxxx.wav
│   ├── bass_xxxx.wav
│   └── melody_xxxx.wav
├── analysis/               # 分析数据
│   └── analysis.json
├── project.json            # 项目元数据
└── my_song.flp             # FL Studio 工程文件（如有模板）
```

### 9.2 在 FL Studio 中打开

#### 方法 1：直接打开 FLP（如果有模板）
1. 双击 `.flp` 文件
2. FL Studio 自动打开工程
3. 各音轨已配置好，直接开始混音

#### 方法 2：手动导入（推荐）
1. 打开 FL Studio，新建工程
2. 设置 BPM（参考 `project.json` 中的值）
3. 将 `stems/` 中的 WAV 文件拖入播放列表
4. 将 `midi/` 中的 MID 文件拖入钢琴卷帘
5. 将 `generated/` 中的 AI 素材作为补充
6. 调整各轨音量、添加效果器

### 9.3 混音建议

1. **先调鼓组**：Kick 对齐贝斯，Snare 设置压缩
2. **贝斯处理**：添加 EQ 切除高频，添加 Saturation
3. **人声处理**：EQ + 压缩 + 混响
4. **AI 元素**：作为补充层，音量低于原始分轨
5. **总线处理**：添加 Limiter 进行母带处理

---

## 10. 配置说明

### 10.1 配置文件

配置文件位于 `~/.beatforge/config.json`（可选），格式：

```json
{
  "demucs_model": "htdemucs_6s",
  "demucs_device": "auto",
  "musicgen_model_size": "large",
  "musicgen_default_duration": 8.0,
  "musicgen_temperature": 1.0,
  "sample_rate": 44100,
  "theme": "dark"
}
```

### 10.2 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `BEATFORGE_CONFIG` | 配置文件路径 | 无 |
| `CUDA_VISIBLE_DEVICES` | GPU 设备 | 0 |

### 10.3 模型缓存

首次运行时，模型会自动下载到 `~/.beatforge/models/`：

- Demucs 模型：~800MB
- MusicGen Large：~10GB
- MusicGen Medium：~5GB
- MusicGen Small：~1.5GB
- basic-pitch：~50MB

---

## 11. 故障排除

### 11.1 常见问题

#### Q: 安装依赖时报错
```bash
# 升级 pip
python -m pip install --upgrade pip

# 如果 torch 安装失败，使用国内镜像
pip install torch -i https://pypi.tuna.tsinghua.edu.cn/simple
```

#### Q: Demucs 分离很慢
- 检查是否使用了 GPU：`python -c "import torch; print(torch.cuda.is_available())"`
- 如果没有 GPU，可切换为 4 轨模型 `htdemucs`（更快）
- 减少 `shifts` 参数（默认 1）

#### Q: MusicGen 生成质量不好
- 尝试更大的模型（medium → large）
- 调整提示词，加入更多风格关键词
- 降低 temperature（如 0.8）获得更稳定结果
- 多次生成，选择最好的

#### Q: MIDI 提取不准
- 确保先进行音轨分离（不要从混合音频提取）
- 调整 `confidence_threshold`（默认 0.5，可降到 0.3）
- 对鼓 MIDI 进行后处理（量化 + 去噪）

#### Q: FLP 文件打不开
- 确保 FL Studio 版本 >= 20
- 使用手动导入方式（拖拽 WAV + MIDI）
- 检查文件路径是否包含中文字符

#### Q: GPU 显存不足
```python
# 使用更小的模型
generator = MusicGenGenerator(model_size="small")

# 或使用 CPU
import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
```

### 11.2 日志查看

```bash
# 启用详细日志
python -c "
import logging
logging.basicConfig(level=logging.DEBUG)
# 运行你的操作
"
```

---

## 12. 技术架构

### 12.1 系统架构图

```
┌─────────────────────────────────────────────────────────────┐
│                      User Interface                         │
│              (Web UI / PyQt6 GUI / CLI)                     │
├─────────────────────────────────────────────────────────────┤
│                    Pipeline Engine                          │
│         (Orchestrates: separate → analyze → extract →       │
│                         generate → assemble)                │
├──────────┬──────────┬──────────┬──────────┬─────────────────┤
│ Analyzers│Extractors│Generators│Assemblers│    Core         │
│          │          │          │          │                 │
│ Demucs   │basic-pitch│MusicGen │pyflp    │ GPU Manager     │
│ librosa  │pretty-midi│DrumRNN  │FileOrg  │ Task Manager    │
│ essentia │MIDI proc  │Melody   │Template │ Pipeline Step   │
├──────────┴──────────┴──────────┴──────────┴─────────────────┤
│                    Data Models                              │
│     AudioTrack / Stem / AnalysisResult / MIDIClip /         │
│     BeatForgeProject / GenerationRequest                    │
├─────────────────────────────────────────────────────────────┤
│                   Utility Layer                             │
│          AudioIO / MidiUtils / FileUtils / Config           │
└─────────────────────────────────────────────────────────────┘
```

### 12.2 技术栈

| 层级 | 技术 | 版本 |
|------|------|------|
| 音轨分离 | Demucs (Meta) | v4.0+ |
| MIDI 提取 | basic-pitch (Spotify) | v0.3+ |
| 音乐分析 | librosa | v0.10+ |
| AI 生成 | AudioCraft / MusicGen (Meta) | v1.3+ |
| 深度学习 | PyTorch | v2.0+ |
| 工程文件 | pyflp | v2.0+ |
| Web 后端 | FastAPI + Uvicorn | latest |
| Web 前端 | HTML5 + CSS3 + Vanilla JS | - |
| 桌面 GUI | PyQt6 | v6.5+ |

---

## 附录 A：快捷键

| 快捷键 | 功能 |
|--------|------|
| Ctrl+I | 导入音频 |
| Ctrl+E | 导出工程 |
| Ctrl+R | 运行全流程 |
| Ctrl+Q | 退出 |
| Space | 播放/暂停 |
| Ctrl+S | 保存项目 |

## 附录 B：支持的音频格式

| 格式 | 扩展名 | 说明 |
|------|--------|------|
| WAV | .wav | 无损，推荐 |
| MP3 | .mp3 | 有损压缩，最常用 |
| FLAC | .flac | 无损压缩 |
| OGG | .ogg | 开源有损格式 |
| M4A | .m4a | Apple 格式 |
| AAC | .aac | 高效有损压缩 |

## 附录 C：版权与合规

BeatForge 是一个创作辅助工具。用户在使用本工具创作音乐时，应遵守当地法律法规和音乐行业的版权规范。本工具提供的"参考制作"功能旨在帮助用户学习和借鉴音乐风格，而非直接复制他人作品。用户对使用本工具创作的作品承担全部法律责任。
