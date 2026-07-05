---
name: ecommerce-image-generation
description: 为电商场景提供文生图基础能力。适用于商品主图、场景图、海报素材、详情页氛围图、活动创意图等生成需求。当前版本先提供基于 cctq 的 gpt-image-2 模型接口的文生图脚本。
always: true
---

# Ecommerce Image Generation

这是一个 **自动触发型技能**。

适用于以下任务：
- 电商文生图
- 商品主图创意图生成
- 场景图/海报图生成
- 详情页视觉素材草图生成
- 活动氛围图生成
- 用户直接要求“生成一张图 / 主图 / 海报图 / 场景图 / 文生图”

## 触发识别

当用户表达接近以下说法时，**无需先停留在纯文本建议，应优先直接进入生图流程**：
- 帮我生成一张商品图
- 做一个电商海报图
- 文生图画一张主图
- 按提示词生成场景图
- 给我做一个商品宣传图
- 生成一张主图
- 给我出一张场景图
- 帮我做一张海报图
- 按这个描述直接生图

如果用户已经给出较明确的画面描述，则直接执行；
如果只说“做一张图”但缺少关键信息，则最多补问 2~3 个必要字段。若用户要求先出图，则按当前信息先生成初版。

## 当前能力范围

当前版本先提供 **基础文生图** 能力：
- 调用 **cctq 的 gpt-image-2 模型接口**
- 输入 prompt 生成单张或多张图片
- 支持保存为本地文件
- 支持电商场景常用参数：尺寸、质量、风格描述、平台、商品名
- 支持 `fast / balanced / hq` 生成预设
- 内置 `User-Agent`、超时控制、失败重试，降低报错率

## 使用前准备

请先填写环境变量（不要把密钥直接写进脚本）：

- `CCTQ_TEXT2IMG_BASE_URL`
- `CCTQ_TEXT2IMG_API_KEY`
- 可选：`CCTQ_TEXT2IMG_MODEL`（默认 `gpt-image-2`）

`CCTQ_TEXT2IMG_BASE_URL` 支持以下任一写法：
- `https://你的请求地址`
- `https://你的请求地址/v1`
- `https://你的请求地址/v1/images/generations`

脚本会自动兼容并拼成正确图片接口地址。

当前脚本支持以下读取顺序：
1. 系统环境变量
2. skill 目录下的 `config.env`
3. skill 目录下的 `config.example.env`

当前脚本的工作区识别顺序：
1. `CCTQ_WORKSPACE_DIR`
2. 从脚本目录向上查找带 `skills/` 且带 `desktop/` 或 bootstrap 文件的目录
3. 回退到标准结构 `workspace/skills/<skill-name>/`

可参考：
- `config.example.env`

更推荐实际使用时新建 `config.env`，把真实密钥放进去，`config.example.env` 仅保留示例值。

## 直接使用脚本

建议先进入工作区根目录后执行：

```bash
python skills\ecommerce-image-generation\scripts\text2img.py --prompt "一张高级感护肤品电商主图，玻璃瓶精华液，浅金色背景，柔光，干净简洁，适合天猫详情页头图"
```

### 推荐参数

#### 速度优先
```bash
python skills\ecommerce-image-generation\scripts\text2img.py ^
  --prompt "夏季防晒喷雾电商主图，海边清爽场景，浅蓝色调，产品居中，留出标题区" ^
  --product "防晒喷雾" ^
  --platform "抖音" ^
  --preset "fast"
```

#### 平衡默认
```bash
python skills\ecommerce-image-generation\scripts\text2img.py ^
  --prompt "夏季防晒喷雾电商主图，海边清爽场景，浅蓝色调，产品居中，留出标题区" ^
  --product "防晒喷雾" ^
  --platform "抖音" ^
  --preset "balanced"
```

#### 质量优先
```bash
python skills\ecommerce-image-generation\scripts\text2img.py ^
  --prompt "夏季防晒喷雾电商主图，海边清爽场景，浅蓝色调，产品居中，留出标题区" ^
  --product "防晒喷雾" ^
  --platform "抖音" ^
  --preset "hq"
```

## 自动执行流程（重要）

当用户明确要“直接生成图片”时，按下面流程执行：

1. 判断是否属于文生图需求。
2. 若信息足够，直接调用脚本生成，不要只回复提示词。
3. 优先使用：`scripts/run_text2img.py`
4. 用 `exec` 执行脚本，拿到 JSON 输出中的 `files` 路径。
5. 成功后，将图片作为附件回传到当前对话。
6. 回复时优先给出：
   - 已生成
   - 本次采用的预设（fast / balanced / hq）
   - 如需可继续迭代的方向

### 标准调用方式

```bash
python skills\ecommerce-image-generation\scripts\run_text2img.py ^
  --prompt "用户原始图像需求" ^
  --product "可选商品名" ^
  --platform "可选平台" ^
  --usage "主图" ^
  --preset "balanced"
```

### 默认策略

- 默认预设：`balanced`
- 用户明确要“快一点” → `fast`
- 用户明确要“质量更高 / 更有质感 / 更像成片” → `hq`
- 默认只生成 `1` 张，优先降低耗时和报错率
- 默认输出到工作区 `desktop/image-output/`（也可用 `CCTQ_TEXT2IMG_OUTPUT_DIR` 自定义）
- 默认生成成功后直接回传图片，不要只回文件路径

## 推荐工作方式

1. 先明确业务目标：主图 / 场景图 / 海报图 / 详情页氛围图
2. 明确平台：抖音 / 淘宝天猫 / 京东 / 小红书
3. 明确商品：品类、核心卖点、价格带、人群
4. 直接生图出第一版
5. 如需迭代，再补充风格、构图、灯光、文字留白等要求

## 目录说明

- `scripts/text2img.py`：基础文生图脚本（支持工作区自动识别）
- `scripts/run_text2img.py`：面向 Agent 自动调用的包装脚本，输出 JSON，更适合自动取文件并回传
- `templates/ecommerce_prompt_template.md`：电商提示词模板
- `config.example.env`：配置示例（示例值，请勿直接提交真实密钥）
- `config.env`：本地实际配置（建议仅本机保留，不随包分发真实密钥）

## 打包分发建议

### 配置策略

- `config.example.env`：仅保留示例值，用于分发
- `config.env`：本机真实配置，建议不要随包分发真实密钥
- 当缺少 `config.env` 时，脚本会提示用户复制 `config.example.env` 并填写真实值
- 当 `CCTQ_TEXT2IMG_BASE_URL` / `CCTQ_TEXT2IMG_API_KEY` 仍是示例值时，脚本会给出更友好的报错提示

### 自检脚本

可运行以下命令进行打包后的环境自检：

```bash
python skills\ecommerce-image-generation\scripts\doctor.py
```

自检会检查：
- 工作区目录是否识别成功
- 输出目录是否可写
- `CCTQ_TEXT2IMG_BASE_URL` 是否已配置且格式是否合理
- `CCTQ_TEXT2IMG_API_KEY` 是否已配置
- 当前模型与配置文件状态

## 注意事项

1. 不要在技能文件中硬编码真实 API Key。
2. 若接口返回图片 URL，脚本会自动下载。
3. 若接口返回 base64 图片，脚本会自动解码保存。
4. 为了减少报错，脚本默认启用 `User-Agent`、超时控制和失败重试。
5. 为了兼顾速度与质量，默认建议 `preset=balanced`；追求更快用 `fast`，追求更高成片感用 `hq`。
6. 若后续要扩展：可继续增加图生图、局部重绘、批量出图、提示词优化器等能力。
