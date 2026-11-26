# 大富翁 2（RICH）逆向笔记 — 图形与音频架构

目录：`/home/ted/Games/RICH`（1992–1993 年文件时间戳）
同 SoftStar（大宇）出品，是 `RICH3`（1996）和 `PAL`（1995）的**早期形态**。

## 结论先行

大富翁 2 展现了 SoftStar 图形/音频架构的**原型阶段**：

- **图形**：320×200 Mode 13h（`AX=0013`）+ 显存 `A000`，但资源压缩极朴素（2:1 固定展开），没有 PAL 的 Huffman+LZ。
- **音频**：标准 Creative VOC 文件 + `.YJA` 音乐格式 + AdLib/Sound Blaster，外部 `JS3.EXE` 输入驱动。
- **资源**：`.PIX/.PXX/.PAK/.MUS/.YJA/.RIX/.VOC` 多种格式并存——**还没有统一的 MKF 容器**（MKF 是 RICH3/PAL 后期才有的）。
- 这是 SoftStar 从"多格式散装" → "MKF 统一容器"演进的中间态。

## 启动链

`RICH.BAT`：
```
@ echo off
jgame rich
js3 rich
SS.EXE
```

- `JGAME.EXE`（15,868 B）：DOS 游戏加载器/环境准备
- `JS3.EXE`（26,833 B，LZEXE **v0.90**）：手柄/鼠标映射（比 RICH3/PAL 的 v0.91 略早）
- `SS.EXE`（43,867 B）：系统层/图形音频运行时
- `RUN.EXE`（116,599 B）：真正游戏，被 **MINI v1.01 by Albert Sen 1992** 压缩
- `RUN.ORI`（117,867 B）：未压缩的原始程序（header 32 B，入口 `1caf:000e`）

`RICH.JS3`（78 B）/ `JOYMOUSE.CFG`（8 B）/ `RICH.JOY`（20 B）是输入配置。

## 主程序分析状态

`RUN.EXE` 是 MINI 压缩壳：头部字符串 `MINI (C) v1.01 by Albert Sen 1992`，开头代码是解压器（`B8 B5 38; BA 71 1C; ...` 计算目标地址并 `REP MOVSW` 自解压）。

`RUN.ORI`（脱壳原始版）导入 Ghidra 后只识别 1 个函数——代码有自修改/加密段，静态分析困难。所以下面的结论来自：
- 本地 MZ 字节扫描（中断、端口、模式设置）
- 资源文件头的精确数值分析
- 与后期 RICH3/PAL 的对照

## 图形架构

### 显示模式

`RUN.EXE` 字节扫描（header=112 B）：

| 特征 | 文件偏移 | 含义 |
|---|---|---|
| `B8 13 00` | `0x1053d` | `MOV AX,0013h` → **VGA Mode 13h**（320×200×256 色） |
| `B8 12 00` | `0x15019`、`0x4f7f` | `MOV AX,0012h` → VGA Mode 12h（640×480×16 色，兼容模式） |
| `B8 00 A0` | `0x15762`、`0x18d37` | `MOV AX,A000` → 显存段 |
| `B8 00 43 CD 2F` | `0x189e2` | XMS 安装检测（同 PAL/RICH3） |
| `int 10h` ×4 | — | 视频模式设置 |
| `int 33h` ×3 | — | 鼠标 |
| `int 15h` ×3 | — | 定时器/扩展内存 |
| `int 2fh` ×2 | — | XMS multiplex |

`0x1053d` 的 `B8 13 00` 附近有 `0f 77`（EMMS）和密集位运算（`b0 a6 0c 8a c6 f6 d0 0a c2 11 81`），是显存地址计算代码，不是简单模式设置。

**结论**：大富翁 2 主要用 Mode 13h（256 色），同时保留 Mode 12h 路径——可能是不同关卡/过场用不同模式，或是兼容回退。这与 RICH3 的纯 4-plane EGA/VGA 路线不同。

### 资源格式（原型阶段的多格式散装）

| 格式 | 文件示例 | 特点 |
|---|---|---|
| `.PIX` | `777.PIX`、`DTT.PIX`、`E0.PIX` | 静态图片 |
| `.PXX` | `BP1.PXX`、`DTT.PXX`、`SAY0.PXX` | 动画帧/角色图 |
| `.PAK` | `CARDPIC.PAK`、`DATA.PAK`、`WOR.PAK`、`READMSG.PAK` | 归档（有的带偏移表，有的不统一） |
| `.RIX` | `RICHA.RIX`–`RICHZ.RIX` | 游戏数据/场景（26 个文件） |
| `.YJA` | `SS.YJA`（367 KB）、`R1.YJA`、`R4.YJA` | **音乐** |
| `.VOC` | `V1.VOC`、`V2.VOC`、`V3.VOC` | 数字音效 |
| `.PAT` | `256.PAT` | 音色/模式数据 |
| `.FON` | 隐含在 WOR.PAK 中 | 字库 |

### PIX/PXX 压缩格式（精确解出）

头部 13 字节：
```
fd 00 7f 00 00   ; PIX 魔数（PXX 为 fd ff 7e 00 00）
A: u32 at +5     ; 压缩数据长度，注意 A = (size - 7) | 0x100000
B: u32 at +9     ; 解压后长度 = A & 0xfffff 的一半
```

实测验证：

| 文件 | size | A&0xfffff | B | B/A |
|---|---|---|---|---|
| `777.PIX` | 31,045 | 31,038 | 15,519 | 0.50 |
| `DTT.PIX` | 21,279 | 21,272 | 10,636 | 0.50 |
| `E0.PIX` | 39,611 | 39,604 | 19,802 | 0.50 |
| `BP1.PXX` | 22,415 | 22,408 | 11,204 | 0.50 |

**全部精确 2:1**——这是最简单的每字节展开成 2 字节的编码，或者 4-bit 索引拆成 8-bit 的位平面展开。数据从偏移 13 起，前 26 字节是零填充，实际图像数据从 `0x2d` 开始，有重复的 `52 84 00 55 52 00 55 07 52 81 55 00 08` 模式。

**对比 PAL**：PAL 的 `YJ1_` 用 Huffman + LZ77 后向引用，压缩率和复杂度远超这个 2:1 展开。三年间（1992→1995）SoftStar 的压缩技术有明显进步。

### `.RIX` 格式

头部 `aa 55 01 00 00 00 00 00 14 00 00 00 14 03 00 00 …`，`aa 55` 是魔数。文件按字母 A–Z 分片（`RICHA`–`RICHZ`），大文件（RICHA 21 KB）可能是地图/场景，小文件（RICHR 1 KB）是对话/配置。

### `.PAK`

`CARDPIC.PAK` 头部 `a0 00 00 00` + 32-bit 偏移表（`0x1b18`、`0x2fe0`、`0x3d24`…）——与 RICH3/PAL 的 MKF 索引表结构一致。这是 MKF 的前身。

## 音频架构

### 资源

- **`V1.VOC`/`V2.VOC`/`V3.VOC`**：标准 Creative Voice File（头部 `Creative Voice File\x1a\x1a`），数字音效。
- **`SS.YJA`**（367 KB）、`R1.YJA`、`R4.YJA`：音乐格式，`.YJA` 是 SoftStar 早期音乐容器。头部 `79 00 ca 03 00 c0 00 03 0e 02 d8 05 00 04 0a 00 0a 00 e2 05 00 84 57 08 …`，大量 `0x84` 标记（SS.YJA 1731 个，R1.YJA 177 个）——可能是音符事件起始标记。
- **`SS.MUS`**（1,807 B）：极小的音乐配置/序列文件，头部 `fd ff 7e 00 00 08 07 20 00`（与 PIX/PXX 同款魔数！）。
- **`256.PAT`**（775 B）：音色/模式数据（PAT = patch）。
- **`INSTALL.EXE` 字符串含 `VOC.EXE`**——安装程序会安装 VOC 播放驱动。

### 硬件

`SS.EXE`（43,867 B）有 4 处 `int 10h`、9 处 `int 21h`、1 处 `int 33h`，是系统/图形层。`RUN.EXE` 里字符串 `ive Sound Blaste_`（片段）说明支持 Sound Blaster。

那个年代的典型 DOS 音频栈：
```
.YJA (音乐序列) → AdLib/OPL2 FM 合成 或 Sound Blaster MIDI
.VOC (数字音效) → Sound Blaster DMA 播放
```

`JS3.EXE` 只管输入（手柄→鼠标/键盘），与音频无关（这与 PAL/RICH3 相同）。

## SoftStar 三代演进对照

| | RICH2 (1992–93) | PAL (1995) | RICH3 (1996) |
|---|---|---|---|
| 图形模式 | Mode 13h (+ Mode 12h) | Mode 13h | 4-plane EGA/VGA |
| 显存 | `A000` 线性 | `A000` 线性 | `A000` + `3CE/3CF` 切 plane |
| 图像压缩 | 2:1 固定展开 | Huffman + LZ77 (`YJ1_`) | RLE 片段（`05 02`） |
| 容器 | `.PAK` + 散装 `.PIX/.PXX` | `.MKF` 统一 | `.MKF` 统一 |
| 音乐 | `.YJA` + `.MUS` + `.PAT` | `MUS.MKF`/`MIDI.MKF` | `MUSIC.MKF` |
| 音效 | `.VOC` 散装 | `VOC.MKF` | `VOC.MKF` |
| 字体 | `WOR.PAK` 内 | `WOR16.FON` | `WOR16/24.FON` |
| 输入 | `JS3.EXE` v0.90 | `JS3.EXE` v0.91 | `JS3.EXE` v0.91 |
| XMS | INT 2Fh 4300/4310 | 同 | 同 |

**演进主线**：容器从散装 → MKF 统一；压缩从朴素 2:1 → Huffman/LZ；图形从 256 色线性 → 分化为 256 色（RPG）和 16 色高分辨率（棋盘）；音频从散装 VOC/YJA → MKF 打包。

## 待办

- 脱 MINI 壳：写 MINI v1.01 解压器，从 `RUN.EXE` 得到未压缩程序（虽然 `RUN.ORI` 已经是，但 Ghidra 分析困难，可能需要动态调试）
- 解析 `.YJA` 格式（音符事件 / 0x84 标记的含义）
- 解析 `.RIX` 场景数据格式
- 解析 PIX 2:1 展开的具体算法（字节→2 像素的位拆分方式）
- 用 DOSBox 动态调试确认 Mode 13h/12h 的切换时机
