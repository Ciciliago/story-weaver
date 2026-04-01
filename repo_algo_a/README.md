# StoryWeaver

StoryWeaver 是一个基于大语言模型的中文互动文字冒险项目。玩家可以通过自由输入，或直接选择系统给出的三类行动编号，推动剧情在探索、交谈、攻击三个方向上发展。项目同时维护结构化剧情状态，并在生成后做一致性检查，尽量减少角色、地点、物品和事件之间的冲突。

## 功能特点

- 中文命令行文字冒险体验
- 三类核心意图识别：EXPLORE、NEGOTIATE、ATTACK
- 支持自由输入与编号选项混合交互
- 基于云端 LLM 的剧情续写与下一步选项生成
- 结构化剧情状态维护与轻量/完整一致性校验
- 提供意图分类训练脚本，可重新训练本地分类模型

## 项目结构

```text
StoryWeaver/
├─ main.py                      # 游戏入口
├─ cloud_llm.py                 # 云端 LLM API 客户端与 .env 加载
├─ intent_recognition.py        # 玩家输入意图识别
├─ text_generation.py           # 剧情生成与动作选项生成
├─ plot_consistency.py          # 剧情一致性检查与状态提取
├─ game_state.py                # 世界状态、历史记录与场景状态机
├─ prompts.py                   # 剧情生成提示词模板
├─ intent_config.py             # 意图标签、默认模型与关键词配置
├─ train_intent_classifier.py   # 意图分类器训练脚本
├─ data/
│  └─ intent_training.jsonl     # 训练数据
└─ models/
   ├─ intent_classifier/
   └─ intent_classifier_3way/
```

## 运行环境

- Windows PowerShell 或任意支持 UTF-8 的终端
- Python 3.13
- 可访问 OpenAI 兼容接口的云端大模型服务

已验证依赖版本见 [requirements.txt](requirements.txt)：

```text
torch==2.6.0
transformers==4.57.6
numpy==2.2.0
```

## 安装

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 环境变量配置

项目会自动读取仓库根目录下的 `.env` 文件，也可以直接使用系统环境变量。

建议先基于仓库中的 `.env.example` 创建本地配置：

```powershell
Copy-Item .env.example .env
```

然后再把你自己的 API Key 填入 `.env`。提交到 GitHub 时，只提交 `.env.example`，不要提交真实的 `.env`。

至少需要配置：

```env
STORYWEAVER_API_KEY=your_api_key
```

可选配置：

```env
STORYWEAVER_API_KEY=your_api_key
STORYWEAVER_BASE_URL=https://api.openai.com/v1
STORYWEAVER_STORY_MODEL=qwen/qwen-2.5-72b-instruct
STORYWEAVER_INTENT_MODEL=deepseek/deepseek-chat
STORYWEAVER_FAST_MODE=true
STORYWEAVER_CONSISTENCY_CHECK_INTERVAL=3
```

说明：

- `STORYWEAVER_API_KEY`：StoryWeaver 使用的主 API Key
- `STORYWEAVER_BASE_URL`：OpenAI 兼容接口地址
- `STORYWEAVER_STORY_MODEL`：剧情生成与一致性处理使用的模型名
- `STORYWEAVER_INTENT_MODEL`：意图识别与候选动作匹配使用的模型名
- `STORYWEAVER_FAST_MODE`：是否启用快速模式，默认开启
- `STORYWEAVER_CONSISTENCY_CHECK_INTERVAL`：快速模式下每隔多少回合执行一次完整一致性检查

兼容变量：如果未设置 `STORYWEAVER_API_KEY`，程序也会尝试读取 `OPENAI_API_KEY`；未设置 `STORYWEAVER_BASE_URL` 时，会尝试读取 `OPENAI_BASE_URL`。

## 启动游戏

```powershell
python main.py
```

启动后，你可以：

- 输入自由文本，例如“去检查前面的石门”
- 输入 `1`、`2`、`3` 直接选择系统给出的推荐动作
- 输入 `quit` 退出游戏

## 玩法说明

游戏默认从森林边缘开始，并围绕“寻找失落的魔法宝石”这条主线推进。每回合系统会：

1. 识别玩家输入属于探索、交谈或攻击中的哪一类
2. 基于最近剧情、结构化状态和当前分支信息生成新的叙述
3. 对新剧情执行一致性检查，并抽取状态更新
4. 生成下一轮可选动作

当前内置的场景状态包括：

- 森林边缘
- 森林小路
- 村庄入口
- 村庄中心
- 村长家
- 遗迹入口
- 遗迹内部
- 战斗场景

## 训练意图分类器

项目包含训练脚本，可使用 [data/intent_training.jsonl](data/intent_training.jsonl) 重新训练三分类意图识别模型。

```powershell
python train_intent_classifier.py --data-path data/intent_training.jsonl --output-dir models/intent_classifier_3way
```

可选参数示例：

```powershell
python train_intent_classifier.py --epochs 4 --batch-size 8 --learning-rate 2e-5 --max-length 96
```

训练完成后会在输出目录生成模型文件和 `training_metadata.json`。

## 技术说明

- 意图识别优先使用云端模型，其次使用启发式匹配和关键词回退
- 剧情生成与选项生成统一通过 OpenAI 兼容接口调用
- 一致性校验分为轻量规则检查和完整 LLM 自检两层
- 游戏状态以 JSON 风格结构维护，便于后续扩展更多规则或 UI

## 已知限制

- 当前主要面向命令行体验，尚未提供图形界面
- 剧情质量和稳定性依赖所接入的云端模型能力
- 本地训练脚本依赖 `torch` 和 `transformers`，首次安装体积较大
- `context_manager.py` 目前未接入主流程，属于预留能力模块

## 适合 GitHub 展示的后续改进

- 增加演示截图或终端录屏 GIF
- 补充自动化测试与示例对话数据
- 提供 Web UI 或桌面端界面

## License

当前仓库未包含 License 文件。如需开源发布，建议补充合适的许可证后再公开。