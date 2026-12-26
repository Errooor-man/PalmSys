# 更新日志

格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [未发布]

### 计划中
- 英文界面（分支 `feature/i18n-en`）
- macOS 版本（分支 `feature/macos`）

## [0.6.1] - 2026-12-26

### 修复
- **AI 生成的任务不再重复设置失败惩罚**：自动奖励各等级里已经有「失败时扣除的属性 / 货币」，
  未完成时自动按它扣，不需要在任务上再写一份 `penalty`。
  - AI 提示词明确要求默认不填 penalty；任务校验默认丢弃模型返回的 penalty；
  - 只有【大目标】或【个人情况】里**明确写了**额外惩罚（如“未完成扣 5 点体质”）时，
    才保留任务级 `penalty`（只接受属性负数，且必须是已有属性）；
  - 接受任务时不再把等级的失败区间复制到任务 `penalty`；
  - 待确认列表中，有额外惩罚的任务会显示「额外惩罚：属性 -数字」；
  - 中文 / 英文 README 同步说明。

## [0.6.0] - 2026-12-26

### 新增
- **AI 助手（系统自动规划分配任务）**：
  - 系统页新增「**目标**」标签：填写大目标 + 个人情况 + 截止日期，AI 在后台拆成
    **每日 / 限时 / 特殊 / 无尽**任务，难度从你自设的自动奖励等级（简单 / 进阶 / 困难 / 极难）里选，
    并给出截止时间、周期、目标次数、计时分钟、名字与介绍；
  - 生成的任务进入「**待确认的任务调整**」列表，每条有「接受 / 拒绝」，可「全部接受 / 全部拒绝」；
    只有接受才写入任务（记 `goal_id` / `source: ai`）；接受自动难度任务时会自动开启「自动分配奖励 → 任务」；
  - 大目标可编辑、删除（不删关联任务），卡片显示里程碑、规划摘要、关联任务进度、上次 AI 调整日期；
  - 「**今日调整（AI）**」：根据大目标与现有任务，AI 每天给出最多 3 条新增、2 条删除（只删未完成），同样逐条确认；
  - 启动自动调整：设置里启用 AI 助手 + 勾「开机自启动时自动调整任务」，且小白右键开了「开机自动启动」时，
    每次启动会读大目标；当天没调整过就后台生成，有内容时打开「目标」页展示（同一天只自动一次）；
  - 设置页新增「AI 助手（系统自动规划分配任务）」：启用开关、开机自启动自动调整开关、
    接口地址（默认 `https://api.deepseek.com`，兼容任意 OpenAI 格式接口）、模型、API Key（圆点遮盖）、测试连接；
  - API Key 只存本机 `data/config.json` 的 `settings.ai`，不随档案导出；目标存在 `users/<uid>.json` 的 `goals`，
    提案在 `ai.pending`；老档案自动补默认值；
  - 模型输出按 JSON 严格校验（任务类型 / 难度 key / 属性 / 日期 / 上限），不合法自动重试一次，失败不写入；
  - 新增 `app/ai.py`（OpenAI 兼容客户端、prompt、校验、重试，纯标准库）；
  - 中英文界面同步翻译；切换语言时系统页会重建，导航文字会跟着语言变。

## [0.5.3] - 2026-12-14

### 修复
- **＋ → 从此电脑中添加… 看不到 docx / 图片等文件**：文件对话框**默认过滤器**原来是
  「程序与快捷方式」（只显示 exe / lnk / bat / cmd），打开时文档被藏起来了。
  现在默认过滤器改成「**全部支持的类型**」（程序 + 文档 + 图片 + 压缩包），
  下拉里仍保留单独的「程序与快捷方式」「文档 / 图片 / 压缩包」「所有文件」。

## [0.5.2] - 2026-12-14

### 修复
- **拖到小白也能放文件**：之前只有小球和面板接拖放；现在直接拖到小白上，文件/快捷方式会进「文档」分区
  （没有就自动建）。
- **桌面路径走 Shell API**：扫描改用 SHGetFolderPathW 取用户桌面和公共桌面，OneDrive 重定向过的桌面也能扫到。
- 提示与文档同步：扫描只扫桌面（不再扫开始菜单）。

## [0.5.1] - 2026-12-14

### 修复
- **扫描只扫桌面**：`scanner.py` 不再扫开始菜单，只收集**当前用户桌面 + 公共桌面**上的
  快捷方式 / exe / 文档 / 图片 / 压缩包；菜单文字改为「扫描桌面…」。
- **docx 等文件拖不进去**：
  - 拖放**取消了扩展名白名单**，任何文件都能拖进小球 / 面板（之前 `zip/rar/7z/webp` 会被拒）；
  - 顶层窗口和 **canvas 子窗口都挂 `DropCatcher`**——有些系统 `WM_DROPFILES` 发给子窗口，
    以前只挂了顶层，导致"拖上去没反应"；
  - 拖放失败时给出提示（没有落在小球上 / 已在该分区 / 没有可加入的内容），不再静默。
- 「扫描桌面」会把桌面上的 `docx / pptx / pdf / xlsx / jpg …` 收进**「文档」**分区（0.5.0 已有）。

## [0.5.0] - 2026-12-14

### 新增
- **小球 / 面板里可以放文档、图片、压缩包了**：`docx / doc / pptx / ppt / pdf / xlsx / xls / txt / md / csv / rtf`
  以及 `jpg / jpeg / png / gif / bmp / webp`、`zip / rar / 7z`。
  - 从桌面 / 资源管理器**拖进小球或面板**即可（之前只认程序、快捷方式和 txt）；
  - 右键小球 / 面板「**添加软件或文件…**」（原「添加软件…」）文件选择器加入了这些类型；
  - 文件**保留扩展名**显示（`报告.docx`、`照片.jpg`），点了用系统默认程序打开；
  - 文件项的右键菜单不再出现「以管理员身份运行」（只对 exe/bat/cmd 显示）；
  - **「扫描桌面与软件…」**（原「扫描本机软件…」）会把桌面上的这些文件一起收进默认的**「文档」**分区；
    新档案的默认分区里也多了「文档」。
  - 小球提示改成 `办公 · 5 个项目`（英文 `Office · 5 items`）。

## [0.4.9] - 2026-12-14

### 新增
- **小白右键菜单新增「显示时段（梁文峰/梁文谷时间）」** 勾选项，**默认不勾**。
  勾上后，鼠标停在小白上才会在气泡第二行显示 `当前为梁文谷时间 · 半价`（英文版 `Current: idle time · half price`）；
  不勾就一直不显示。开关保存在 `config.json` 的 `settings.show_slot`，重启后保持。

## [未发布] - 2026-12-14

### 新增
- **移动端业务逻辑层导出**：`scripts/export_mobile_logic.py` 把 `system.py` / `store.py` / `peak.py` /
  `i18n.py` 拷成独立包 `mobile_logic/zs_core/`，并生成 `defaults.json`（中英两套初始数据）、
  `i18n_table.json`、`version.txt`、`selfcheck.py` 与移植指南 `README.md`。
  `mobile_logic/` 已加入 `.gitignore`，不进仓库；Android / iOS 工作台直接拷这个文件夹即可。
- `i18n.install_hooks()` 在没有 tkinter 的环境下会直接跳过（方便导出到移动端逻辑层）。
- README「开发辅助」补了移动端一节。

## [0.4.8] - 2026-12-12

### 新增
- 「系统小知识」初始便条新增两条（新用户建号时自动带上）：
  - `双击小白同样可以召唤系统页面哦`
  - `可在设置开启系统自动分配奖励功能，省时又能体验随机的乐趣`
  英文版对应：
  `Double-click the pet to open the system page too.` /
  `Turn on auto rewards in Settings — saves time and adds some randomness.`

## [0.4.7] - 2026-12-09

### 修复（英文版：气泡 / 表单 / 自动奖励）
- **小白气泡全英文**：`Redeemed «Small Coins bag» — added to your items.`、
  `Used «Small Coins bag»: +3 Coins (random 0~9), Joy+1 exp (random 0~2)`，
  包括随机货币、随机属性经验、随机掉落 `Got «…»×N` 的明细。
- **新建任务 / 物品 / 成就 / 属性表单**：`Type / Target count / Fixed Coins /
  Random Coins min·max / Reward / penalty / Deadline` 等字段名与全部提示语
  （`Not set — click to expand`、`No conditions yet — add one below`、`+ Add condition`…）。
- **自动奖励等级弹窗**：`Reward level · Easy`、`Level name`、
  `Stats · on success / on failure`、`Currency · on success / on failure`、`From / To`、
  `+ Add item / + Add stat / + Add failure stat`。
- **便条编辑器**：标题 `Write a note · Ideas`、`Section`、`+ Add image… / Paste image /
  + Add attachment…`、空状态与附件提示。
- 零碎补充：`pcs / W / Fix`、`Time's up — settle it`、`Filter records`、
  `No daily tasks yet`、`Folder: …`、日期占位 `Click to pick a date & time…` 等。

## [0.4.6] - 2026-12-09

### 修复
- **装完桌面快捷方式创建失败**：安装程序原来只用 `WScript.Shell`（Windows Script Host）建快捷方式，
  一旦 WSH 被禁用 / 被安全软件拦截就整个失败。现在：
  - 优先用**原生 `IShellLinkW` + `IPersistFile`**（不依赖 WSH），失败才退回 WSH；
  - 桌面路径改用 `SHGetFolderPathW`（能正确处理 OneDrive / 组策略重定向的桌面）；
  - 建之前先删掉同名旧 `.lnk`，避免被旧文件挡住；
  - 桌面写不进去时（例如开了「受控文件夹访问」）**自动改写到公共桌面**，再不行就在**安装目录生成
    `启动 掌上系统.lnk`**，并在提示里让用户拖到桌面；
  - 开始菜单快捷方式单独尝试，失败不影响桌面结果。
- **安装失败可排查**：有任何失败项都会在安装目录写 `install-warnings.txt`
  （静默安装看不到弹窗时靠它查原因）。

## [0.4.4] - 2026-12-09

### 修复
- **英文版不再改默认中文小球**：默认分区名**始终**是中文（办公 / 设计 / 开发 / 工具 / 影音 / 游戏 / 学习），
  小球上还是「办 / 设 / 开…」这些字；英文界面只翻译**打开后**的说明文字和右键菜单，
  小球提示也保留中文名（`办公 · 5 apps`）。上一版把默认分区翻成英文（`Office…`）已回退。
- **右键菜单补翻**（小白 + 悬浮球 + 分区面板）：`Restore desktop / Tidy desktop`、
  `Hide the taskbar while tidying`、`Show desktop icons (rescue)`、`Restart Explorer (fix lag)`、
  `Start with Windows`、`Quit`、`Open «办公»`、`Add apps…`、`Rename…`、`Change colour…`、
  `Clear this section`、`Delete this section…`、`Snap to nearest screen edge`、`New section…`、
  `Scan installed apps…`、`Add from this PC…`、`Add from desktop (restores it first)`、
  `Move to`、`Open file location`、`View full size` 等。
- 分区菜单里的 `Open «…»` 按语言拼接（英文用书名号式引号 `«»`，中文仍是「」）。

## [0.4.3] - 2026-12-09

### 修复（英文版继续补翻 + 分类归位）
- **签到按钮右移**：徽标位置改用标题文字的实际 `bbox` 计算，`Palm System` 不再被压住。
- **商店初始物品没分类**：分类也走了「存档即翻译」的老问题（物品存成 `Food`，内置分类还是 `美食`，
  各分类计数全是 0）。现在物品按中文分类常量入库、显示时翻译，并加了 `Food→美食` 等别名映射；
  实测 `All 6 / Food 2 / Leisure 2 / Shopping 0 / Special 2`。
- **`购物` 未翻译**：补上分类词条与「名字 + 数量」的通用翻译（空格数量不敏感）。
- **最近完成面板的小字提示**：`The last 10 task results. You can undo one …`。
- **小白的悬浮气泡**：`Tidy desktop · click` / `Restore desktop · click`、
  `桌面已清空，再点一次圆钮还原`、`已归入 N 个软件`；
  时段名英文版改为 **peak time / idle time**（原「梁文峰时间 / 梁文谷时间」），
  价格 `full price / half price`，整句 `Current: idle time · half price`。
- **各个小球的气泡**：默认分区名按语言生成（`Office / Design / Development / Tools / Media / Games / Study`），
  已有中文分区名在英文界面也会翻译；提示变成 `Office · 5 apps` / `Games · empty`。

## [0.4.2] - 2026-12-09

### 修复（英文版漏翻 / 数据归属）
- **便条分区没归位**：英文版建档时把默认分区名存成了英文（`Quotes` / `System tips`），
  和内置分区对不上，便条全被算进「想法」。现在默认便条按中文分区常量入库、**显示时再翻译**，
  并加了别名映射，旧英文档案里的英文分区名也会自动归位。
- **补齐漏翻的界面文字**：便条分区面板的提示（`点一行切换分区…`）、`编辑签到奖励…`、
  `导入档案…`、记录页说明、字号 `(current: Medium)`、`Note sections` 里的分区名与数量
  （`想法  0` → `Ideas 0`，空格数量不再敏感）、计时单位 `时/h`、自动奖励说明、
  商店/奖励的**效果明细**（`Effect: Joy+3 exp, Stamina-2 exp`、`(random)`）。
- **签到徽标/标题排版**：英文标题 `Palm System` 不再被签到按钮压住，徽标宽度按文字量自适应。
- **开发者介绍**改为 `LivelyMelon, a typing melon`，并去掉逗号前多余间距。

## [0.4.1] - 2026-12-09

### 变更
- **中英文合并成一个安装程序**：窗口右上角 `中文 / English` 选初始语言（默认跟随系统语言），
  安装界面、安装目录名（`掌上系统` / `Palm System`）、快捷方式名、卸载登记，
  以及**装好后的程序默认语言**都跟着选择走；功能完全一样，装完仍可在 `设置 → 语言` 切换。
- 安装时选的语言写进 `app\_build_lang.py`（覆盖包内默认值），所以**首次启动的注册界面和初始任务/成就/物品**
  就是所选语言；已有档案里的语言设置不受升级影响。
- 静默安装新增 `/LANG=zh|en` 参数。
- `启动.exe` / `卸载.exe` 改为**读 `app\_build_lang.py` 判断语言**，不再需要分语言编译；
  `卸载.exe` 会把中英文两种卸载登记与快捷方式都清理掉。
- `安装程序(Installation program)/` 只保留一个 `掌上系统-0.4.1-安装程序-中英双语.exe`，
  原先的 `中文/`、`English/` 两个 0.4.0 包移除；`Windows/` 里的 0.3.5 保留。

## [0.4.0] - 2026-12-09

### 新增
- **多语言：中文 / English**。`设置` 页最上方（「页面外观」之上）新增**语言 / Language** 选项，
  选完立即生效并写进档案（`system.language`）；两个版本的安装包只差默认语言，功能完全一样。
- **英文版**：安装界面、首次注册取名、界面全部文字、初始任务 / 成就 / 商店物品 / 便条 / 属性 / 货币名
  都是英语（`Palm System` / `Coins` / `Knowledge`…），种子数据在建档时生成，切回中文也不会改回去。
- `安装程序(Installation program)/` 新增 **`English/`** 与 **`中文/`** 两个文件夹，
  各放一份 0.4.0 安装包；`Windows/` 里的 0.3.5 保留。

### 实现说明
- 新增 `app/i18n.py`：**以中文原文为 key** 的翻译表 + 正则规则 + Tk 控件钩子
  （Label / Button / Radiobutton / Checkbutton / Menu / Canvas.create_text / configure），
  页面里绝大多数文字自动走翻译，翻不到的条目原样显示中文（不会崩）。
- 新增 `app/_build_lang.py`（构建期默认语言，仓库里是 `zh`）；打包脚本 `-Language en`
  只改发布目录里的副本，所以**源码运行始终是中文**。
- 安装程序 / 卸载程序 / 启动器支持 `/define:EN_BUILD` 编译英文版
  （安装目录 `%LOCALAPPDATA%\Palm System`、快捷方式与卸载登记也用英文名）。

## [0.3.5] - 2026-12-06

### 变更
- **图标换成 v8**（`桌宠系统图标-v8.zip`）：相对 v6 只把 **32px** 那档的眼睛下移 2px，
  让 16 / 24 / 32 三个小尺寸的眼睛位置更一致；其余尺寸与设计不变。
  `assets/icon.ico`（7 尺寸）、`assets/icon.png`（256 主图）都已更新，
  三个启动器和安装程序用新图标重新编译（exe 里的图标资源确实变了，SHA 与上一版不同）。

## [0.3.4] - 2026-12-06

### 变更
- **换上新图标（桌宠系统图标 v6）**：`assets/icon.ico` 换成 16/24/32/48/64/128/256 七种尺寸的版本，
  `assets/icon.png` 用 256×256 的主图；三个启动器（`启动.exe`、`创建桌面快捷方式.exe`、`卸载.exe`）
  和安装程序都用新图标重新编译过。老用户的桌面快捷方式图标不会自动变，重跑一次
  `创建桌面快捷方式.exe`（或重装）就是新的。
- **`assets/` 不再开源**：`.gitignore` 加了 `/assets/`，并把目录从 git 索引里移除（仓库只留代码）。
  美术资源（图标 + 桌宠帧）属于本地素材，克隆后自己放一份；缺失时程序仍能跑
  （桌宠退回圆形按钮，只是图标不好看）。
- 新增 `scripts/build_launchers.ps1`：换图标后一条命令重编三个启动器（`csc /win32icon`）。

## [0.3.3] - 2026-12-05

### 新增
- 仓库根目录提供**两个启动入口**，代码与 `data\` 共用，只有启动方式不同：
  - `启动.bat` —— 给**单纯使用**的人：静默启动（优先 `runtime\pythonw.exe`，其次系统 `pythonw`），不弹控制台；
  - `启动开发版.bat` —— 给**想改代码**的人：用 `python.exe` 启动并**保留控制台**，
    报错 / `print` / 退出码都能看到，退出后停住等你看完。
- 两个脚本都是**纯 ASCII**（注释与提示用英文），彻底避免 cmd 按 ANSI 解析 UTF-8 导致的乱码；
  中文文件名不影响使用。

### 变更
- 上一版把 `启动开发版.bat` 放进了 `.gitignore`；这次两个启动脚本都**入库**（它们只是薄封装，
  不含任何个人数据），`/启动开发版.*` 的忽略规则已移除。

## [0.3.2] - 2026-12-05

### 修复
- **`启动开发版.bat` 乱码报错**：批处理被 cmd 按 GBK 解析，而文件是 UTF-8，中文全成了乱码、命令也拼不出来。
  现在脚本按 **GBK** 保存（`chcp 936`），双击就能正常启动。
- **惩罚记录在没扣动时看起来像没生效**：经验已经是 0 时，记录会写
  `任务「XX」失败了：经验已经到底，这次没扣动`，而不是只留一句"失败了"。

### 变更
- **删掉成就卡片的悬停奖励气泡**：奖励信息改成和任务一致——直接写在记录里
  （`达成成就「XXX」：+7 金币、学识+2 经验`），卡片上也保留「已获奖励：…」文字。
- **`启动开发版.bat` 加入 `.gitignore`**：这是开发者自用的入口，不跟着仓库上 GitHub
  （克隆仓库后想跑开发版就 `pythonw run.pyw`）。

## [0.3.1] - 2026-12-05

### 修复
- **关闭掌上系统后桌面没跟着还原**：`exit_focus()` / `quit()` 现在**无条件**把桌面图标打开。
  以前只在"记录里写着图标是我们藏的"时才还原，而 `_icons_prev` 只在启动那一刻图标可见时才为真——
  如果上一次异常退出把图标留成隐藏，这次启动就记成"用户自己关的"，之后进退整理都不会还原，
  桌面就一直空着。现在「还原桌面 / 退出」一定把桌面还回来（任务栏同样无条件恢复）。

### 文档
- README 新增「我在仓库里开发时，从哪打开」：开发版用仓库根目录的 **`启动开发版.bat`**
  （桌面那个「掌上系统」快捷方式指向的也是它），发布版用 `dist\掌上系统\启动.exe`，两份 `data\` 互相独立。
- 新增 `启动开发版.bat`：优先用 `runtime\` 里的内置 Python，没有就用系统 `pythonw`。

## [0.3.0] - 2026-12-05

### 变更
- **回退了「记录页所有条目都能悬停出气泡」**：记录页恢复成纯文字，信息直接写在那一行里
  （成就那一条仍然带 `达成成就「XXX」：+7 金币、学识+2 经验`）；成就卡片上的悬停气泡保留。

### 修复
- **惩罚也写明扣了什么**：每日任务漏做、限时任务过期、主动放弃，记录都是
  `「规律作息」12-04 这一轮没完成，扣：体质-2 经验`、`任务「XX」失败了：精神-3 经验` 这种格式，
  不再是笼统的"扣经验"。

### 新增
- **任务页「最近结算」面板**（在「＋ 新任务」左边）：列出最近 10 次结算，每条能看到
  获得/扣除了什么，并且可以：
  - **撤销** —— 奖励退回、惩罚还回，任务回到未完成；
  - **改为完成 / 改为未完成** —— 先撤掉原来那次，再按新结果重新结算（会重新摇一次奖励或重新扣一次惩罚）。
  数据记在 `data["settlements"]`（最多 60 条），记的是**实际变化**（经验有 0 下限，扣不动的部分不会凭空返还）。

## [0.2.1] - 2026-12-05

### 修复
- **成就奖励在记录里显示不全**：`claim_achievement()` 写入 `log` / `history` 时带上本次实际获得的奖励
  （`达成成就「XXX」：+7 金币、学识+2 经验`）；记录页的文字改成**自动换行**，
  长奖励不会再被右边的「删」按钮挤掉。
- **成就卡片补上奖励信息**：已达成的显示「已获奖励：…」（用 `achievement["granted"]`，是真正发到手的那份），
  没达成的显示「奖励：…」。
- **鼠标悬停在成就卡片上会弹出奖励气泡**：已达成显示「已获得：…」，未达成显示「达成可得：…」，
  移开自动收起（页面每 200ms 看一眼指针位置，滚动/子控件不会打断）。

## [0.2.0] - 2026-12-04

### 新增
- **达成成就时小白也会冒气泡播报奖励**（和任务一致）：无论奖励是手填的还是「自动分配奖励」摇出来的，
  都会显示「达成成就『XXX』」+ 这次实际拿到的货币 / 属性经验 / 物品；
  `SystemPage.claim_achv()` 读 `achievement["granted"]`，用 `SystemData._grant_summary()` 拼文本，
  气泡 4.8 秒后自动消失，同时弹 toast、小白演「开心」。

### 说明
- 本版只在 `dev` 上开发，冒烟测试通过后合入 `main`；改动前的 0.1.0 保留在 tag `v0.1.0`
  与分支 `release/0.1` 上，随时可以对比或回退。

## [0.1.0] - 2026-12-03

第一个可以发给别人的正式版。

### 桌面管理
- 悬浮球分区管理：点球弹出半透明面板，拖拽排序、右键增删改
- 小白（桌宠）代替圆钮：单击整理/还原桌面，连点两下打开系统页
- 拖文件进小球/面板即可入库；面板里的软件可以拖到别的小球换分区
- 整理模式：隐藏桌面图标 + 自动隐藏任务栏；退出/还原都会恢复（`SHGetSetSettings` 实现，
  解决了部分 Win11 上图标还原不回来的问题）

### 系统（RPG）
- 用户档案 + 可携带的 `data/`，支持导出/导入
- 属性（层次 + 经验）、任务（每日/限时/特殊/无尽）、商店/物品栏、成就、便条、记录
- 每日签到、新手任务（可「我是老手，直接跳过」）、计时器
- 三种页面配色：浅色（默认）/ 深色 / 科幻；字号 小/中/大
- **自动分配奖励**：任务端/成就端开关，等级（简单/进阶/困难/极难）内可配
  物品概率、属性区间（含「全部属性」）、货币区间，成功/失败两套
- 完成分级任务时小白冒气泡播报本次随机到的奖励

### 安装与发布
- 单文件安装程序（20.7 MB），支持**就地升级**：自动关闭旧版、保留 `data/`、刷新快捷方式与版本号
- 静默安装参数：`/S /DIR=… /NORUN /NOSHORTCUT`

[未发布]: https://example.com/compare
[0.6.1]: https://example.com/releases/tag/v0.6.1
[0.6.0]: https://example.com/releases/tag/v0.6.0
[0.5.3]: https://example.com/releases/tag/v0.5.3
[0.5.2]: https://example.com/releases/tag/v0.5.2
[0.5.1]: https://example.com/releases/tag/v0.5.1
[0.5.0]: https://example.com/releases/tag/v0.5.0
[0.4.8]: https://example.com/releases/tag/v0.4.8
[0.4.7]: https://example.com/releases/tag/v0.4.7
[0.4.6]: https://example.com/releases/tag/v0.4.6
[0.4.4]: https://example.com/releases/tag/v0.4.4
[0.4.3]: https://example.com/releases/tag/v0.4.3
[0.4.2]: https://example.com/releases/tag/v0.4.2
[0.4.1]: https://example.com/releases/tag/v0.4.1
[0.4.0]: https://example.com/releases/tag/v0.4.0
[0.3.5]: https://example.com/releases/tag/v0.3.5
[0.3.4]: https://example.com/releases/tag/v0.3.4
[0.3.3]: https://example.com/releases/tag/v0.3.3
[0.3.2]: https://example.com/releases/tag/v0.3.2
[0.3.1]: https://example.com/releases/tag/v0.3.1
[0.3.0]: https://example.com/releases/tag/v0.3.0
[0.2.1]: https://example.com/releases/tag/v0.2.1
[0.2.0]: https://example.com/releases/tag/v0.2.0
[0.1.0]: https://example.com/releases/tag/v0.1.0
