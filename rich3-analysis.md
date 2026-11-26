# 大富翁 3（RICH3）逆向笔记 — 图形架构

目录：`/home/ted/Games/rich3`
同 SoftStar（大宇）出品，与 `PAL`（仙剑奇侠传）对照分析。
外部资料摘要与校验：`rich3-resource-analysis-tricks1.md`（tricks1 博客四篇，含出处）。

## 结论先行

**大富翁 3 用的不是 PAL 那套 320×200 Mode 13h，而是 EGA/VGA 的 4-plane 位平面架构（640×480 16 色）。** 这是同一个公司在不同类型游戏上选择的两条完全不同的渲染路线：

| | PAL（仙剑，1995） | RICH3（大富翁3，1996） |
|---|---|---|
| 显示模式 | 320×200×8bpp Mode 13h | 640×480×4-plane 16 色（EGA/VGA） |
| 显存 | 线性 `A000:0000`，行距 320 | 4 个 plane，端口 `3CEh/3CFh` 切换 |
| blitter | RLE 解码 + `REP MOVSW` 到线性显存 | 逐 plane 拷贝（Write Mode 4） |
| 资源 | `.MKF` + `YJ1_` 魔数（Huffman+LZ） | `.MKF` 索引表，但**无 `YJ1_`** |
| 主程序 | `PAL.EXE`（214 KB） | `RICH3.EXE`（3.3 KB TinyProg 壳）+ `SS.EXE`（52 KB 图形运行时） |
| XMS | `3b82` 段，INT 2Fh 4300/4310 | `SS.EXE` 里同样有（文件偏移 `0x2117`） |

## 启动链

`PLAY.BAT`：
```
JS3 RICH3
SS
RICH3
```

`RUN.BAT` 多了 `subst a: .`（把当前目录映射为 A:）。

- `JS3.EXE` + `RICH3.JS3`（78 B）：与 PAL 完全相同的手柄/鼠标映射 TSR（同一份 26,097 B 的 LZEXE 压缩文件，时间戳 1993-02-04）。
- `SS.EXE`：51,950 B，Microsoft **BASIC 编译的运行时**（字符串含 `RETURN without GOSUB`、`No RESUME`、`R6000 stack overflow`、`run-time error R6005` 等），但它**不是纯启动器**——里面包含完整的图形层（见下）。
- `RICH3.EXE`：3,376 B，**TinyProg 压缩壳**。Ghidra 只识别 4 个函数；`FUN_1000:0054` 是内存解密循环，`FUN_1000:00ec` 用 `XOR AX,DX` + 查表更新 key 解密每 word；完成后 `JMPF [SI+0x1a]` 跳到解压后的真正游戏程序。不写临时文件。真程序尚未脱壳分析。

## 图形运行时（SS.EXE）

Ghidra：程序名 `SS.EXE`，`x86:LE:16:Real Mode`，222 函数，入口 `1c53:0010`。文件偏移与 Ghidra 段内地址换算：`fileoff = 0x200 + (seg-0x1000)*0x10 + off`。

### 4-plane 位平面 blitter（核心）

`FUN_1000_18ef`（59 B）反编译：

```c
out(0x3ce, 5);   // Graphics Controller: Index = Write Mode
out(0x3ce, 4);   // Index = Read Map Select
out(0x3cf, 0);   // Set plane 0 → 拷贝 AX 字节
out(0x3cf, 1);   // Set plane 1 → 拷贝 AX 字节
out(0x3cf, 2);   // Set plane 2 → 拷贝 AX 字节
out(0x3cf, 3);   // Set plane 3 → 拷贝 AX 字节
```

- `0x3CE` = VGA Graphics Controller 索引端口，`0x3CF` = 数据端口。
- 向 `0x3CF` 依次写 0/1/2/3 是选 plane（实际是 Map Mask 或 Read Map Select，取决于 index 5/4）。
- 每次 `out` 后紧接一段 `REP MOVSB` 风格的字节循环——**把源数据的四个平面分别写进显存的四个位平面**。
- `FUN_1000_17e2`（4 调用者）在其前后处理"显存地址越界折行"：`if (DI > 0x7fff) { DI -= 0x8000; ES += 0x800; ... }`——每 32 KB 一个段，典型的 EGA 平面显存寻址（64 KB 窗口按 16 KB 分平面）。
- 旁证：文件 `SS.PCX` 是 `PCX ver 3.0, 640×480, 4 planes each of 1-bit`——4 个 1-bit 平面 = 16 色，正是 EGA/VGA 位平面模式。

### 显存与调色板

- 文件偏移 `0x17fb`：`B8 00 A0; 8E D8`（`MOV AX,A000; MOV ES,AX`）后 `BA CE 03; B0 04; EF`（`MOV DX,03CE; MOV AL,04; OUT DX,AL`），再 `B9 00 7D`（CX=0x7d00=32000）清显存——按平面清空 64 KB 显存。
- 文件偏移 `0xa774`：`MOV AX,A000; MOV ES,AX` + `BA 50 00`（DX=0x50=80 字节/行）——640 像素 / 8 像素每字节 = 80 字节/行，确认 640 宽。
- 文件偏移 `0x2f5f`：`AH=00; INT 10h`（读当前视频模式）后 `AH=11h; INT 10h`（VGA 调色板寄存器加载）；`0x2f75`：`AH=05; INT 10h`（写视频页）。
- `FUN_1000_b6f1`（21 调用者）：`OUT DX,AL` + 多次 `IN AL,DX` 延时 → **AdLib/OPL2 端口写**（索引 `DAT_1000_1235`，数据 `+1`），音频不是图形。

### XMS

文件偏移 `0x2117` 处机器码与 PAL 的 `3b82:00a0` **完全相同**：
```
B8 00 43 CD 2F 3C 80 75 16   ; INT 2Fh AX=4300 检测 XMS
B8 FF FF ...                  ; 标记
B8 10 43 CD 2F                ; INT 2Fh AX=4310 取入口
2E 89 1E 34 13                ; MOV CS:[0x1334],BX
2E 8C 06 36 13                ; MOV CS:[0x1336],ES
```
即 `HIMEM.SYS` 的 XMS 驱动入口。和 PAL 一样由 `CONFIG.SYS` 加载，不是游戏目录里的文件（细节见 `xms-and-multiplex.md`）。

## 资源格式

### MKF 归档（与 PAL 相同容器，不同内容格式）

所有 `*.MKF` 文件头都是 32-bit 小端偏移索引表：**第一个 dword = 第一个小文件起始偏移（= 索引表字节数）**；索引 dword 数 = 首 dword / 4，**最后一项是文件总长度哨兵**，不对应真实文件，故实际文件数 = 首 dword / 4 − 1。允许 0 长度文件和重复偏移（资源复用/废弃占位）。来源：tricks1 part 3，本地已核对 PPCC/MUSIC/VOC/EVENTVOC/NEWSVOC。

| 文件 | 大小 | 首个偏移 | 内容线索 |
|---|---|---|---|
| `SCREEN.MKF` | 3.49 MB | 392 | 条目以 `05 02` 开头，重复出现（RLE 片段） |
| `MAP.MKF` | 1.94 MB | 244 | 条目 1 起始 `00 00 00 00 00 00 7f ff ff ff ff fc 55 55…` |
| `PPG.MKF` | 1.19 MB | 676 | 条目 `05 00 00 00 07 00 00 00 4b 01 00 00…`（尺寸表） |
| `PPM/PPS/PPW/PPCC.MKF` | 123/907/797/458 KB | — | 人物/单位图形（PP = 玩家/人物？） |
| `BB.MKF` | 771 KB | 244 | 条目 `14 00 00 00 16 00 00 00…` |
| `VOC.MKF` | 876 KB | 136 | 条目含 `Creative Voice File`（标准 VOC） |
| `MUSIC.MKF` | 139 KB | 96 | 音乐 |
| `MOUSE.MKF` | 35 KB | 60 | 鼠标指针 |
| `WINDOW.MKF` | 4.5 KB | 104 | 窗口边框 |
| `EVENTVOC/NEWSVOC.MKF` | 2.7/1.0 MB | — | 事件/新闻语音 |

**关键差异**：全目录搜索 `YJ1_` 魔数 **0 命中**。PAL 用的 `YJ1_` 图像格式在大富翁 3 里没有——大富翁 3 的 MKF 条目直接是另一种图像编码（条目头 `05 02` 等），可能是 EGA 平面数据 + RLE。

### 其他图形资源

- `BASE.GOP`（264,960 B）、`SHOUSE.GOP`（1,568 B）：`.GOP` 格式。`SHOUSE.GOP` 开头 `fe fe fe fe fe fe fe 00` 重复——每个字节 8 位对应 EGA 的一个 plane 位掩码，`FE` = 7 个前景像素 + 1 个背景，典型的平面位图。
- `MENU.PIC`（69,488 B）：菜单图像，`00 00 00 73` 开头。
- `FACE.PCV`（7,560 B）：32-bit 偏移索引表（与 MKF 同构），存人物头像。
- `SS.PCX`：640×480 4-plane PCX 图像（可能是启动画面）。
- `WOR16.FON`（15 KB）、`WOR24.FON`（38 KB）、`NUM*.FON`（320–1920 B）：16/24 点阵中文字库 + 数字字体（与 PAL 的 `WOR16.FON` 同源）。

## 音频架构

### 资源（全部 MKF 统一容器）

| 文件 | 大小 | 内容 |
|---|---|---|
| `VOC.MKF` | 876 KB | 数字音效；条目内是标准 `Creative Voice File`（文件偏移 `0x8088` 处确认） |
| `MUSIC.MKF` | 139 KB | 音乐序列 |
| `EVENTVOC.MKF` | 2.7 MB | 事件语音 |
| `NEWSVOC.MKF` | 1.0 MB | 新闻播报语音 |
| `16.PAT` | 48 B | **16 色调色板**（16×3 B RGB，每通道 6 bit 0..3F；来源 tricks1 part 2，本地 hexdump 已验证）。RICH2 的 `256.PAT` 775 B = 7 B 头 + 256×3 B，同族 |
| `SETUP.DAT` | 8 B | `00 00 01 00 07 00 20 02` → `0x220` = Sound Blaster 端口，`0x07` = IRQ |

音频资源与图形资源同用 MKF 容器（32-bit 偏移索引表）——这是比 RICH2 散装 `.VOC`/`.YJA` 的明显进步。

### 硬件与驱动

- `INSTALL.EXE` 字符串含 `VOC.EXE`——安装程序会安装数字音效播放驱动。
- `SS.EXE` 的 `FUN_1000_b6f1`（21 个调用者）是 **AdLib/OPL2 写寄存器**例程：
  ```c
  out(DAT_1000_1235, AL);         // 索引端口（运行时初始化为 0x388）
  in(DAT_1000_1235) × 6;           // IN 延时（OPL2 写入恢复时间）
  out(DAT_1000_1235 + 1, AH);     // 数据端口（0x389）
  ```
  与 PAL 的 `FUN_3da9:0c20` 完全同款写法。Ghidra 静态读到 `DAT_1000_1235 = 0xA1DB` 是未初始化的数据段值，实际运行时被设为声卡端口。
- 本地字节扫描 `MOV DX,imm16; OUT DX,AL` 只发现 `0x3CF/0x3C5/0x3C8`（VGA 图形端口）——说明声卡端口是通过 `DAT_1000_1235` 动态变量访问的，不是硬编码立即数。
- `MPU401.DRV`（2,989 B，data）：字符串 `SoftStar MMS-Midi Driver Writen By Pei-Cheng Tong`，是外部 MIDI 驱动，也用 `INT 2Fh AX=4300/4310` 取入口。

### 音频栈

```
VOC.MKF / EVENTVOC.MKF → 解压 → Sound Blaster DMA（数字音效）
MUSIC.MKF → 序列 → AdLib/OPL2 FM 或 MPU401.DRV（MIDI 音乐）
.JS3 → 输入映射（与音频无关）
```

## 与 PAL 的 SoftStar 共性

1. **MKF 容器格式相同**：32-bit 偏移索引表，用于图像、音效、音乐、窗口、鼠标等所有资源。
2. **XMS 连接代码相同**：`INT 2Fh AX=4300/4310`，同款 HIMEM.SYS 契约。
3. **JS3 输入映射驱动相同**：完全同一份 `JS3.EXE`（26,097 B）+ 78 B 配置。
4. **字库命名相同**：`WOR16.FON` / `WOR16.ASC` / `NUM*.FON`。
5. **资源类同**：`MAP.MKF`、`VOC.MKF`、`MUSIC.MKF`、`MOUSE.MKF`、`WINDOW.MKF` 等命名约定一致。
6. **音频都用 AdLib/OPL2**：PAL 的 `3da9:0c20` 和大富翁 3 的 `FUN_1000_b6f1` 都是 `OUT DX,AL` + `IN AL,DX` 延时写 OPL2。

## 技术路线差异的原因

同一家公司、相隔一年，却选了完全不同的图形架构：

- **PAL（RPG）**：320×200 256 色 → 适合精细的人物立绘、场景氛围、调色板动画；单平面线性显存写起来简单，RLE + Huffman/LZ 压缩比高。
- **RICH3（棋盘策略）**：640×480 16 色 → 适合大量规则网格、窗口、文字；4-plane 位平面模式每个像素 4 bit，可在一次 `OUT` 后批量写 8 像素，配合 16 色固定调色板保证界面清晰。EGA 兼容也让它在低配机器上跑得动。

这是"游戏类型决定图形架构"的典型案例：像素艺术 RPG 走 256 色线性帧缓冲，桌面/棋盘游戏走高分辨率低色数位平面。

## 关键地址速查

| 地址 | 用途 |
|---|---|
| `1c53:0010` | SS.EXE 入口 |
| `1000:18ef` | **4-plane blitter**（`out 3ce/3cf` + 逐平面拷贝） |
| `1000:17e2` | 显存地址折行（DI>7fff → ES+=800） |
| `1000:b6f1` | AdLib/OPL2 端口写（21 调用者） |
| `1000:a7d0` | 大块内存写（`swi(0x21)`，分段 0x7fff） |
| 文件 `0x2117` | XMS 连接（INT 2Fh 4300/4310） |
| 文件 `0x17fb` | 显存清零（A000 + 3CEh） |
| 文件 `0xa774` | 640 宽 blitter（行距 0x50=80 B） |

## 待办

- 脱壳 `RICH3.EXE`（TinyProg）：`FUN_1000:0054` 解密后 `JMPF [SI+0x1a]` 跳到真程序。需要确定 `[SI+0x1a]` 中的段:偏移（Ghidra 里 SI 指向的 header 在 DS 段，入口时 DS=PSP，得先算重定位）。脱壳后才是真正的游戏逻辑。
- 解析 `SCREEN.MKF` 的 `05 02` 片段结构（可能是 RLE 命令 + plane 数据）
- 解析 `.GOP` 格式（`SHOUSE.GOP` 的 `FE` 位掩码模式）
- 确认 `FUN_1000:18ef` 里 `out(0x3ce,5); out(0x3ce,4)` 的准确 VGA 寄存器含义（Write Mode vs Read Map Select 的 index 顺序）
- 分析 SS.EXE 的 BASIC 运行时如何与真游戏程序交互（可能是 BASIC 写的 shell + 汇编图形库）

## 纠错记录

- 最初我把 `SS.EXE` 判为"纯 BASIC 启动器/运行时"，后经字节扫描发现它有 `MOV AX,A000`、`3CE/3CF` 端口操作和多处 `int 10h`——它实际包含完整图形层。已在本笔记中修正。
