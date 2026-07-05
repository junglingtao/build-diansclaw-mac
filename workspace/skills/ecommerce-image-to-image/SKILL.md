---
name: ecommerce-image-to-image
description: 为电商场景提供图生图能力。适用于商品主图优化、素材重绘、场景替换、背景重做、局部风格调整、海报二次生成等需求。当前版本基于 cctq 的 gpt-image-2 图片编辑接口。
always: true
---

# Ecommerce Image To Image

这是一个 **自动触发型技能**。

适用于以下任务：
- 电商图生图
- 主图二次优化
- 商品背景替换
- 商品图风格重绘
- 海报素材二次生成
- 用户上传一张图片，并要求“按这个图改 / 重做 / 优化 / 换背景 / 图生图”

## 触发识别

图生图 **必须同时满足以下两个条件**，才应优先直接进入图生图流程：

### 条件 1：当前消息里有图片
例如：
- 当前消息带有图片附件
- 用户上传了一张商品图 / 素材图 / 主图

### 条件 2：当前消息文本里有明确“修改图片”的意图
例如出现以下或相近表达：
- 请修改图片
- 请批图
- 按这个图改
- 帮我改这张图
- 按这张图优化一下
- 用这张图重做
- 基于这张图生成
- 保留这个图的主体，换个背景
- 把这张图做成主图
- 把这张图改成海报风格
- 按这个图片重绘

**只有图片、没有明确修改意图，不自动判定为图生图。**
这类情况最多补问 2~3 个必要字段，例如：
- 你是想按这张图修改，还是只是发图参考？
- 想保留主体不变，还是允许大改风格？
- 最终想做主图、海报图还是场景图？

**只有文本、没有图片，也不判定为图生图。**
这类情况应转为文生图或继续补问。

## 当前能力范围

当前版本先提供 **基础图生图** 能力：
- 调用 **cctq 的 gpt-image-2 图片编辑接口**
- 输入图片 + prompt 生成单张或多张新图
- 支持保存为本地文件
- 支持电商场景常用参数：尺寸、质量、平台、用途、商品名
- 支持 `fast / balanced / hq` 生成预设
- 内置 `User-Agent`、超时控制、失败重试，降低报错率

## 使用前准备

请先填写环境变量（不要把密钥直接写进脚本）：

- `CCTQ_IMG2IMG_BASE_URL`
- `CCTQ_IMG2IMG_API_KEY`
- 可选：`CCTQ_IMG2IMG_MODEL`（默认 `gpt-image-2`）

`CCTQ_IMG2IMG_BASE_URL` 支持以下任一写法：
- `https://你的请求地址`
- `https://你的请求地址/v1`
- `https://你的请求地址/v1/images/edits`

脚本会自动兼容并拼成正确图生图接口地址。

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
python skills\ecommerce-image-to-image\scripts\img2img.py ^
  --image "desktop\demo\input.png" ^
  --prompt "保留商品主体，改成高级感浅米白背景，柔光棚拍效果，适合天猫主图"
```

### 推荐参数

#### 速度优先
```bash
python skills\ecommerce-image-to-image\scripts\img2img.py ^
  --image "desktop\demo\input.png" ^
  --prompt "保留产品主体，改成浅蓝色海边清爽背景，适合抖音夏季主图" ^
  --preset "fast"
```

#### 平衡默认
```bash
python skills\ecommerce-image-to-image\scripts\img2img.py ^
  --image "desktop\demo\input.png" ^
  --prompt "保留产品主体，改成浅蓝色海边清爽背景，适合抖音夏季主图" ^
  --preset "balanced"
```

#### 质量优先
```bash
python skills\ecommerce-image-to-image\scripts\img2img.py ^
  --image "desktop\demo\input.png" ^
  --prompt "保留产品主体，改成浅蓝色海边清爽背景，适合抖音夏季主图" ^
  --preset "hq"
```

## 自动执行流程（重要）

当用户明确要“按图片生成新图”时，按下面流程执行：

1. 先判断是否 **同时满足**：当前消息有图片 + 当前消息文本有明确修改图片意图。
2. 只有在上述两个条件都满足时，才按图生图执行。
3. 若条件满足且信息足够，直接调用脚本生成，不要只回复提示词。
4. 优先使用：`scripts/run_img2img.py`
5. 用 `exec` 执行脚本，传入当前消息中的图片路径，拿到 JSON 输出中的 `files` 路径。
6. 成功后，将图片作为附件回传到当前对话。
7. 回复时优先给出：
   - 已生成
   - 本次采用的预设（fast / balanced / hq）
   - 如需可继续迭代的方向

### 标准调用方式

```bash
python skills\ecommerce-image-to-image\scripts\run_img2img.py ^
  --image "用户上传图片路径" ^
  --prompt "用户原始修改需求" ^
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
- 默认输出到工作区 `desktop/image-output/`（也可用 `CCTQ_IMG2IMG_OUTPUT_DIR` 自定义）
- 默认生成成功后直接回传图片，不要只回文件路径

## 推荐工作方式

1. 先判断是否满足：有图片 + 有明确修改图片意图。
2. 再识别图片用途：主图 / 海报图 / 场景图 / 详情页图。
3. 明确平台：抖音 / 淘宝天猫 / 京东 / 小红书。
4. 明确商品：品类、核心卖点、价格带、人群。
5. 先出第一版图生图结果。
6. 如需迭代，再补充风格、构图、光线、背景、留白等要求。

## 目录说明

- `scripts/img2img.py`：基础图生图脚本（支持工作区自动识别）
- `scripts/run_img2img.py`：面向 Agent 自动调用的包装脚本，输出 JSON，更适合自动取文件并回传
- `scripts/healthcheck.py`：图生图环境检查逻辑
- `scripts/doctor.py`：命令行自检入口
- `templates/ecommerce_img2img_prompt_template.md`：电商图生图提示词模板
- `config.example.env`：配置示例（示例值，请勿直接提交真实密钥）
- `config.env`：本地实际配置（建议仅本机保留，不随包分发真实密钥）

## 打包分发建议

### 配置策略

- `config.example.env`：仅保留示例值，用于分发
- `config.env`：本机真实配置，建议不要随包分发真实密钥
- 当缺少 `config.env` 时，脚本会提示用户复制 `config.example.env` 并填写真实值
- 当 `CCTQ_IMG2IMG_BASE_URL` / `CCTQ_IMG2IMG_API_KEY` 仍是示例值时，脚本会给出更友好的报错提示

### 自检脚本

可运行以下命令进行打包后的环境自检：

```bash
python skills\ecommerce-image-to-image\scripts\doctor.py
```

自检会检查：
- 工作区目录是否识别成功
- 输出目录是否可写
- `CCTQ_IMG2IMG_BASE_URL` 是否已配置且格式是否合理
- `CCTQ_IMG2IMG_API_KEY` 是否已配置
- 当前模型与配置文件状态

## 注意事项

1. 不要在技能文件中硬编码真实 API Key。
2. 若接口返回图片 URL，脚本会自动下载。
3. 若接口返回 base64 图片，脚本会自动解码保存。
4. 为了减少报错，脚本默认启用 `User-Agent`、超时控制和失败重试。
5. 为了兼顾速度与质量，默认建议 `preset=balanced`；追求更快用 `fast`，追求更高成片感用 `hq`。
6. 若后续要扩展：可继续增加局部重绘、mask 编辑、批量处理、风格迁移等能力。
