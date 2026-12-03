# 方脸桌宠 · 动画素材包 v2.4

基于你提供的 32×32 像素形象和九张 GIF 制作，保留原来的黑白灰配色与黄色点缀，并加入害羞红、疑问蓝、灯泡橙和困倦蓝。

这一版包含 **20 组动画 / 181 帧**：

- 待机直接使用你复制到文件夹里的《待机.gif》，6 帧内容和 100ms 帧时长都保持不变。
- 新增《待机害羞》《微笑》《困》《疑问》《无语》《恍然大悟》，帧内容和时长按你的 GIF 原样保留。
- 拖动拆成 **左 / 右 / 上 / 下** 四组循环动画，身体朝移动反方向拖尾，视线看向拖动方向。
- 贴边缩放做成 **上 / 下 / 左 / 右** 四组单次动画，整体缩到对应桌面边缘，倒放即可展开。

所有画面都是 **32×32、透明背景、无抗锯齿**，按整数倍（推荐 4× 或 6×）用最近邻放大即可。

![总览](preview.png)

---

## 1. 文件结构

```text
桌宠动画素材包/
├─ manifest.json          # 帧表、时长、循环、方向、锚点、贴边 pivot
├─ README.md
├─ preview.html           # 浏览器里直接预览全部 20 组动画
├─ preview.png            # 静态总览图
├─ gifs/                  # 32×32 透明 GIF，快速预览
├─ gifs@4x/               # 128×128 透明 GIF，直接拖进网页/工具
├─ spritesheets/          # 32×32 横向精灵表，每帧一格
├─ spritesheets@4x/       # 128×128 横向精灵表
├─ frames/                # 单帧 PNG，按动画分文件夹
└─ source/                # 你给的九张原始 GIF，原样保留
```

正式接入推荐：**spritesheets + manifest.json**。GIF 只用于预览。

---

## 2. 动画一览

### 基础状态

| key | 中文 | 帧数 | 总时长 | 循环 | 说明 |
|---|---|---:|---:|---|---|
| `idle` | 待机 | 6 | 600 ms | 是 | 直接使用你提供的《待机.gif》，帧内容和时长保持不变 |
| `idleShy` | 待机害羞 | 11 | 1100 ms | 是 | 直接使用《待机害羞.gif》，腮红出现、停留、退去的循环 |
| `smile` | 微笑 | 9 | 900 ms | 是 | 直接使用《微笑.gif》，轻微点头并保持微笑 |
| `sleepy` | 困 | 10 | 1000 ms | 是 | 直接使用《困.gif》，眼睛半闭、蓝色 Zzz 出现 |
| `enter` | 膨胀出现 | 9 | 1000 ms | 否 | 原始素材，播放一次后接 `idle` |
| `cool` | 墨镜耍酷 | 7 | 700 ms | 是 | 原始素材；也可以作为墨镜版待机 |

> 如果你希望默认待机换成其他版本，把 `manifest.usage.defaultLoop` 改成 `"cool"` / `"idleShy"` / `"smile"` / `"sleepy"` 即可。

### 四向拖动

| key | 方向 | 帧数 | 总时长 | 循环 | 身体/视线 |
|---|---|---|---:|---|---|
| `dragLeft` | 向左拖 | 8 | 800 ms | 是 | 身体向右后方拖尾，视线朝左，汗珠在右侧 |
| `dragRight` | 向右拖 | 8 | 800 ms | 是 | 身体向左后方拖尾，视线朝右，汗珠在左侧 |
| `dragUp` | 向上拖 | 8 | 800 ms | 是 | 身体纵向拉长，视线朝上，嘴变成小 O |
| `dragDown` | 向下拖 | 8 | 800 ms | 是 | 身体压扁，视线朝下 |

四组都使用头顶 `(16, 3)` 作为抓取/悬挂点，循环播放时不会跳帧。

### 四向贴边缩放

| key | 方向 | 帧数 | 总时长 | 循环 | pivot |
|---|---|---|---:|---|---|
| `shrinkTop` | 缩向上边缘 | 10 | 800 ms | 否 | `(16, 0)` |
| `shrinkBottom` | 缩向下边缘 | 10 | 800 ms | 否 | `(16, 32)` |
| `shrinkLeft` | 缩向左边缘 | 10 | 800 ms | 否 | `(0, 16)` |
| `shrinkRight` | 缩向右边缘 | 10 | 800 ms | 否 | `(32, 16)` |

- 四组都是从 100% 缩到 **50%**，围绕对应边的中点缩放。
- 最后一帧是“贴边小宠物”状态，建议保持最后一帧。
- 需要展开时，**把帧表倒放**即可；manifest 里标记了 `"restore": "reverse"`。

### 反应

| key | 中文 | 帧数 | 总时长 | 循环 | 说明 |
|---|---|---:|---:|---|---|
| `question` | 疑问 | 5 | 3500 ms | 是 | 直接使用《疑问.gif》，蓝色问号循环飘动 |
| `speechless` | 无语 | 10 | 1000 ms | 否 | 直接使用《无语.gif》，半眯眼保持到结尾，结束回 `idle` |
| `surprised` | 惊叹 | 9 | 960 ms | 否 | 压扁弹起、圆眼、O 嘴；结束回 `idle` |
| `happy` | 开心 | 12 | 1200 ms | 是 | `^^` 眼、微笑、三段弹跳、黄色闪光 |
| `frustrated` | 懊恼 | 10 | 700 ms | 是 | 压眉、窄眼、咬牙、抖动、蒸汽 |
| `realization` | 恍然大悟 | 11 | 1100 ms | 否 | 直接使用《恍然大悟.gif》，灯泡亮起；结束回 `idle` |

---

## 3. 接入要点

### 画布、锚点、抓取点

```json
{
  "canvas": { "width": 32, "height": 32 },
  "anchor": { "x": 16, "y": 32 }
}
```

- 每帧 32×32，精灵表单行横向排列，第 `i` 帧裁剪区域为 `(i*32, 0, 32, 32)`。
- `anchor` 是画布底部中心，用来把宠物落在桌面上的“脚底”。
- 拖动抓取点：`manifest.animations.dragLeft.grabPoint` 等，均为 `(16, 3)`。
- 贴边缩放的旋转/缩放中心：`manifest.animations.shrinkTop.pivot` 等。

### 选拖动方向

```js
function dragAnim(dx, dy) {
  if (Math.abs(dx) >= Math.abs(dy)) return dx < 0 ? 'dragLeft' : 'dragRight';
  return dy < 0 ? 'dragUp' : 'dragDown';
}
```

建议：

1. `pointerdown`：记录指针与窗口偏移，根据当前移动趋势选一个拖动动画。
2. `pointermove`：移动窗口；方向变化时切换对应的四组拖动动画。
3. `pointerup`：切回 `idle`。

### 贴边缩放 / 展开

```js
// 缩进边缘：播到最后一帧后保持
pet.play('shrinkLeft');              // 单次
pet.holdLastFrame('shrinkLeft');

// 展开：倒放同一组帧
pet.playReverse('shrinkLeft', { next: 'idle' });
```

建议在宠物离屏幕边缘小于一定距离、且松手时触发对应 `shrink*`；点击贴边小宠物时倒放展开。

### 按 manifest 播放

```js
function frameAt(anim, elapsedMs) {
  const total = anim.durationsMs.reduce((a, b) => a + b, 0);
  let t = anim.loop ? elapsedMs % total : Math.min(elapsedMs, total - 1);
  for (let i = 0; i < anim.durationsMs.length; i++) {
    if (t < anim.durationsMs[i]) return i;
    t -= anim.durationsMs[i];
  }
  return anim.durationsMs.length - 1;
}
```

渲染时关闭平滑：

```js
ctx.imageSmoothingEnabled = false;
ctx.drawImage(sheet, frame * 32, 0, 32, 32, x, y, 32 * scale, 32 * scale);
```

不要用双线性/双三次缩放。4×、6×、8× 都可以。

---

## 4. `manifest.json` 字段

每个动画通用：

| 字段 | 含义 |
|---|---|
| `label` | 中文名 |
| `gif` / `gif4x` | 预览 GIF 路径 |
| `spritesheet` / `spritesheet4x` | 横向精灵表路径 |
| `framesDir` | 单帧 PNG 目录 |
| `frameCount` | 帧数 |
| `durationsMs` | 每帧毫秒数，从左到右一一对应 |
| `loop` | 是否循环 |
| `next` | 单次动画结束后的建议状态；`null` 表示保持当前状态 |
| `fps` | 平均帧率，仅供参考，以 `durationsMs` 为准 |
| `note` | 设计说明 |

方向/贴边相关：

| 字段 | 含义 |
|---|---|
| `direction` | `left` / `right` / `up` / `down` |
| `grabPoint` | 拖动抓取点 |
| `pivot` | 贴边缩放的锚点 |
| `startScale` / `endScale` | 贴边缩放起止比例，当前为 1.0 → 0.5 |
| `endState` | 贴边结束状态，值为 `docked` |
| `restore` | 展开方式，`reverse` 表示倒放帧表 |

顶层 `usage` 里已经给出建议状态图：

- `start`: `enter`
- `defaultLoop`: `idle`
- `idleAlternates`: `["cool", "idleShy", "smile", "sleepy"]`
- `whileDragging`: 四个方向到动画 key 的映射
- `docking`: 四个边到动画 key 的映射，以及 `restore: "reverse"`、`hold: "last-frame"`
- `reactions`: `question`、`speechless`、`surprised`、`happy`、`frustrated`、`realization` 的返回状态

---

## 5. 配色

| 用途 | 色值 |
|---|---|
| 透明 | alpha = 0 |
| 描边/五官 | `#000000` |
| 脸/高光 | `#FFFFFF` |
| 底部阴影/汗/蒸汽 | `#696A6A` |
| 闪光 | `#FBF236` |
| 害羞腮红 | `#FB4545` / `#FB7070` / `#FF0000` |
| 疑问蓝 | `#0095FF` |
| 题泡/灯泡灰蓝 | `#9BADB7` |
| 灯泡橙 | `#FF6700` |
| 困倦 Zzz 蓝 | `#639BFF` |

旧素材仍使用黑白灰 + 黄色；害羞、疑问、恍然大悟、微笑、困五组保留你 GIF 里的红色、蓝色和橙色，没有重新调色。

---

## 6. 重新生成

在本工作区运行：

```bash
python -m pip install Pillow
python tools/generate_pet_assets.py
python tools/validate_pack.py
```

脚本会读取工作区根目录的 `膨胀出现.gif`、`墨镜装酷.gif`、`待机.gif`、`待机害羞.gif`、`微笑.gif`、`困.gif`、`无语.gif`、`疑问.gif`、`恍然大悟.gif`，重建素材包；`source/` 里始终保留九个原始文件副本。`idle` 和六组新待机/反应都直接复用你提供的 GIF 帧，保证以你的素材为准。

---

## 7. 原始素材说明

- `enter`、`cool` 来自你提供的两张 GIF，帧内容和时长保持原样。
- `idle`、`idleShy`、`smile`、`sleepy`、`speechless`、`question`、`realization` 完全来自你提供的《待机.gif》《待机害羞.gif》《微笑.gif》《困.gif》《无语.gif》《疑问.gif》《恍然大悟.gif》，没有额外绘制或重绘。
- `dragLeft/dragRight/dragUp/dragDown`、`shrinkTop/shrinkBottom/shrinkLeft/shrinkRight`、`surprised`、`happy`、`frustrated` 是按同一套 32×32 造型、描边、阴影和黄色点缀规则新画的。
- 需要严格单次播放时请用精灵表 + `loop`/`next`，不要依赖 GIF 的 loop 元数据。
