# Dune II 逆向笔记

文件：`/home/ted/Games/dune2/DUNE2.EXE`（371,616 B）
Ghidra 程序名：`DUNE2.EXE`，语言 `x86:LE:16:Real Mode`，919 函数，212 内存块，入口 `1000:0000`。

## 编译器与整体结构

- 入口反编译里有字符串 `Borland C++ - Copyright 1991 Borland Intl.`，确认为 Borland C++ 1991。
- 入口 `FUN_1000_0000` 做 Borland CRT 的堆初始化、DOS 版本检查（多次 `swi(0x21)`）、设置若干中断向量，然后跳 `FUN_1000_0231`。
- 代码分散在大量段：`1000`（主程序/CRT）、`144b`/`1500`/`15dd`/`177b`/`18f5`/`1a19`/`1a43`/`1ce4`/`1d48`/`1d81`/`1dd4`/`1ded`/`1e54`/`1e8b`/`1ec7`/`1eed`/`2122`/`218a`/`219a`/`222c`/`2323`/`23cb`/`2487`/`24ce`/`2575`/`283d`/`2be0`/`2dbe`/`2f87`/`30af`/`31ea`… 每个段是独立模块。
- 存在 1 个 overlay 空间，`54d2:0000` 的 `int 10h` 就在覆盖段里，Ghidra 未自动建函数。

## 资源格式（从 EXE 内字符串确认）

| 扩展名 | 用途 | 例子 |
|---|---|---|
| `.WSA` | Westwood 动画序列 | `WESTWOOD.WSA`、`STATIC.WSA`、`HARVEST.WSA`、`LOSTBILD.WSA` |
| `.CPS` | 全屏图像 | `BIGPLAN.CPS`、`MAPPLAN.CPS`、`CHOAM.CPS`、`MENTAT%c.CPS` |
| `.SHP` | 精灵/图标 | `UNITS.SHP`、`UNITS1.SHP`、`UNITS2.SHP`、`SHAPES.SHP`、`MOUSE.SHP` |
| `.PAL` | 调色板 | `WESTWOOD.PAL`、`BENE.PAL` |
| `.VOC` | 数字音效/语音 | 80+ 个，见下 |
| `.PAK` | 归档容器 | `DUNE.PAK`、`SOUND.PAK`、`VOC.PAK`、`INTRO.PAK`、`MENTAT.PAK`、`SCENARIO.PAK` |
| `.INI` | 关卡配置 | `SCEN%c%03d.INI`，键 `BASIC`/`WinFlags`/`Quota`/`MaxUnit`/`Bloom`/`Field`/`REINFORCEMENTS` |
| `.DAT` | 存档 | `_save000.dat`、`SAVEFAME.DAT`、`ONETIME.DAT` |

`DUNE.CFG` 是声音设备配置（与 `SETSOUND.TXT` 的多设备补丁配套）。

## 图形渲染

### 调色板是核心资源

- `FUN_1d48_0086`（**84 个调用者**）：23 字节，做 `(param_2 >> 8) << 6 | (param_1 >> 8)` 的位拼装——把分离的 RGB 分量压成 VGA DAC 索引。这是全引擎最热的函数。
- `FUN_1000_2923` / `FUN_1000_2947`（后者 20 调用者）：`memset` 风格的 word/byte 批量填充，用于调色板和显存区域初始化。
- 结论：Dune 2 的"动画"大量靠**改 DAC 调色板**而非改像素，这是 1992 年省带宽的典型做法。

### 视频模式

- `FUN_1000_0675`（20 调用者）检查 `param_1` 在 `0x00–0x57`（88 种模式），查表 `DAT_4348_798a` 取对应值写入 `DAT_4348_7988`；越界时输出 `"Unrecognized graphic mode!\r\n"`。
- `int 10h` 调用点（本地扫 MZ 字节，按 `fileoff = header + (seg-0x1000)*0x10 + off` 映射）：
  - `3bb1:000e`、`3bb4:0000`
  - `54d2:0000`（overlay 段，需手工 `create_function`）
- `int 33h`（鼠标）9 处：`1182:0003`、`37d2:000c`、`37d3:000c`、`37d6:0006`、`37d7:0003`、`37d9:0003`、`3950:0005`、`3954:000b`、`39a6:0009`。

### 动画与精灵

- `FUN_23cb_0395`（14 调用者）：初始化播放结构，写 `+0x4f`/`+0x5`、`+0xb=0x0f`、`+0x1a=0`、`[3]=param_3`、`[2]=param_2`。
- `FUN_2575_000e`（30 调用者）：状态机驱动，引用 `s_INTROVOC_PAK_4348_433f + 9`，按 `param_2` 的 0/1/2 分支更新结构字段。
- `FUN_1a19_0182`（24 调用者）：精灵/对象的链表摘除与回收（检查 `+0x26` 字段并清零）。

### 随机源

`FUN_39bd_0004`（33 调用者）是 16 位 LCG：维护 `DAT_4348_76a2/76a3/76a4` 三个状态字，返回 `DAT_4348_76a2 ^ DAT_4348_76a3`。地图生成、沙虫、迷雾等都用它。

## 音频

### 音效资源

`4348:1152` 起连续 80+ 个 VOC 文件名，前缀有语义：

- `+`：普通音效（`+EXSAND.VOC`、`+ROCKET.VOC`、`+BUTTON.VOC`）
- `?`：条件音效（`?SANDBUG.VOC`、`?%cARRIVE.VOC`）
- `-`：语音/旁白（`-DUNE.VOC`、`-BATTLE.VOC`、`-EMPIRE.VOC`）
- `/`：菜单/UI（`/CLICK.VOC`、`/BLASTER.VOC`）
- `%c`：阵营/单位代号占位符（对应 `%cENEMY.VOC`、`%cHARK.VOC`、`%cATRE.VOC`、`%cORDOS.VOC`、`%cFREMEN.VOC`）

### 调度

- `FUN_2575_000e` 引用 `s_INTROVOC_PAK`，写播放结构的 `0x49/0x4b/0x4f/0x50` 字段——音效/语音调度器。
- `FUN_1dd4_005f`（41 调用者）→ `FUN_330b_0165`：音效表索引查找，`FUN_330b_0165` 是 `param_1 + *(int*)(param_1 + param_3*2)` 的基址+偏移。

### 设备后端

`SETSOUND.TXT`（Westwood Audio Department, 09/22/93）说明这个 patch 支持**同时**在多个设备上输出：

- Sound Blaster PRO / SB16
- Wave Blaster（General MIDI / Sound Canvas）
- 各设备音效/音乐/数字音可分别指派

二进制扫描：`out dx,al` 510 处、`out dx,ax` 142 处——声卡寄存器由引擎内的驱动直接写，不经过 BIOS。架构是**数据驱动 + 多后端**：游戏逻辑只发"播放某 VOC / 某曲目"请求，设备由 `DUNE.CFG` 决定。

## 关键函数速查

| 地址 | 用途 |
|---|---|
| `1000:0000` | 入口 / Borland CRT 初始化 |
| `1000:0675` | 图形模式设置（88 种模式表） |
| `1000:2923` / `1000:2947` | 批量填充（显存/调色板） |
| `1d48:0086` | RGB→DAC 索引换算（84 调用者） |
| `1d48:01a1` | 带随机扰动的坐标计算（调用 LCG） |
| `23cb:0395` / `23cb:03d9` | 动画播放结构初始化 |
| `2575:000e` | 动画/音效状态机（30 调用者） |
| `330b:0165` | 音效表查找 |
| `39bd:0004` | 16 位 LCG 随机源 |
| `54d2:0000` | overlay 段的 `int 10h`（待手工建函数） |

## 待办

- 对 `54d2:0000` 用 `create_function` 补建，看真正的视频模式切换
- 追 `FUN_1000_0231`（入口最终跳转）确认主循环
- 交叉验证 WSA 文件格式（帧头/调色板块/结束标记）
- 若要写文档，遵守 port3 的纪律：机制进 `docs/`，进度进 `PROGRESS.md`
