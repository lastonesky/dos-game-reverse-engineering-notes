# 仙剑奇侠传（PAL）逆向笔记

文件：`/home/ted/Games/pal/pal/PAL.EXE`（214,033 B）
Ghidra 程序名：`PAL.EXE`，语言 `x86:LE:16:Real Mode`，533 函数，38 内存块，入口 `40ef:0000`（MZ 头 `CS=0x30ef`，Ghidra 重定位后 `0x40ef`）。

## 启动链（已确认）

`PLAY.BAT`：
```
JS3 PAL.JS3
PAL
```

- **`JS3.EXE` 不是游戏本体、不是音频驱动、也不是图形驱动**。它是 LZEXE v0.91 压缩的手柄/鼠标映射 TSR：解压后字符串有 `JOYMOU`、`Gravis`、`_Analog J`、`2 Buttons`、`four way`、`mouse.js3`、`Emulation`、`Ming Hua`（厂商名）。`PAL.JS3`（78 B）是它的键位配置（hex 里的 `3d 6e 14 21 13 22 12` 等是扫描码映射）。不加载也能玩。
- `dosbox.conf` / `game.conf` 的 `[autoexec]` 只有 `mount c .` → `cd PAL` → `call pal`，不执行 `INSTALL.EXE`。
- **`INSTALL.EXE` 不是运行时 TSR 的来源**。它是 `SOFTSTAR HARD DISK INSTALLATION UTILITY VER 1.30 BY JOE LIN`，把游戏拷到 `C:\PAL` 并写 `SETUP.DAT`。里面的 `BGI Device Driver (EGAVGA) 3.00` 是安装程序自己的图形界面用的 Borland 图形库。
- `PAL.EXE` 的 `FUN_1000_0552` 是启动初始化，其中调用 `FUN_3b82_00a0` 连接 XMS 驱动（见 `xms-and-multiplex.md`）；`0xb6` 为 0 则失败退出。

## 编译器与代码结构

- 16 位 Borland/Turbo C 系，带 overlay 管理器。
- 段划分（从函数地址前缀统计）：
  - `1000`：主程序 / 启动初始化 / 场景合成（约 90 个函数）
  - `1fa6`：覆盖模块（剧情、战斗、UI，约 100 个函数）
  - `2f33`：运行时库（far heap、XMS 封装、覆盖管理器）
  - `3000`：overlay 空间
  - `33b5`/`376d`/`381e`/`385f`/`386e`/`3995`/`3b3a`/`3b82`/`3bb8`/`3c64`/`3caa`/`3cf0`/`3da9`/`3f2d`：各功能段
- **覆盖管理器**：`FUN_2f33_1c9f(段号)` 进入、`FUN_2f33_1ce9(段号)` 退出，成对出现（如 `FUN_1000_f483` 开头 `1c9f(0x1000)`、结尾 `1ce9(0x3c64)`）。Ghidra 里 overlay 地址 `3000:xxxx` 是独立空间，直接 `read_memory` 读到的是当前覆盖内容，**不可靠**。
- **堆管理**：`FUN_2f33_0ca1`（52 调用者）实现带 `LOCK()`/`UNLOCK()` 的 far heap 块链表。

## 资源格式

### MKF 归档

`*.MKF` 文件头是 32 位偏移索引表（小端）。实测：

| 文件 | 大小 | 内容线索 |
|---|---|---|
| `GOP.MKF` | 11.5 MB | 首个偏移 908，首项数据 `2e 01 c6 01 5e 02…`（调色板/尺寸表） |
| `MAP.MKF` | 1.5 MB | 首项 `59 4a 5f 31`（`YJ1_`）= 图像 |
| `FBP.MKF` | 1.1 MB | `YJ1_` |
| `MGO.MKF` | 1.6 MB | `YJ1_` |
| `FIRE.MKF` | 835 KB | `YJ1_` |
| `F.MKF` | 187 KB | `YJ1_` |
| `VOC.MKF` | 2.0 MB | 音效 |
| `MUS.MKF` | 331 KB | 音乐 |
| `MIDI.MKF` | 762 KB | MIDI |
| `SSS.MKF` | 570 KB | 音效/音乐辅助 |
| `WOR16.FON`/`WOR16.ASC` | 78 KB / 5 KB | 16 点阵字库 |

### YJ1_ 图像格式（**不是音频**）

魔数 `0x315f4a59`（小端 `59 4a 5f 31` = `YJ1_`），出现在 `FBP.MKF`/`MGO.MKF`/`FIRE.MKF`/`MAP.MKF`/`F.MKF` 首项。

- `FUN_3cf0_041c`（412 B，10 调用者）：检查魔数，解析出音轨式的数据块头 `DAT_2f33_11a4`（长度）、`DAT_2f33_11c3`（类型）；若长度为 0 走直接拷贝，否则调解压器。
- `FUN_3cf0_05b8`（570 B，自递归）：**Huffman + LZ77 后向引用**解压器。32 位字加载位流，4 层二叉树遍历解码符号（`*(int *)((lVar13 << 1 | bit) * 2)`），长度码经 `0x404` 表修正，从 `DI - offset` 回溯拷贝。输出字节流即解压后的图像/调色板数据。

## 图形架构

### 显示硬件层

- `FUN_1000_0552` 初始化末尾写死：
  ```c
  *(undefined2 *)0xdfe = 0xa000;   // 显存段
  *(undefined2 *)0xe7e = 200;      // 高
  *(undefined2 *)0xe80 = 0x140;    // 宽 320
  *(undefined2 *)0xe82 = 200;
  ```
  → **320×200 256 色 Mode 13h，线性显存 `A000:0000`，无分页翻转**。
- `int 10h` 只有 12 处，集中在 `3176`/`325b`/`3346`/`3347`/`3349`/`334c`/`3357`/`338d`/`3390`/`3461`/`386b`，其中 `325b` 处是 `AH=9`（写字符）+ `AH=2`（置光标）组合，属于文本提示（如 "Error: XMS is not enough 830k"），不是图形主路径。
- `3da9` 段的端口操作（`FUN_3da9_0c20`：`MOV DX,CS:[0x1240]; OUT DX,AL; IN AL,DX ×6; INC DX; MOV AL,AH; OUT DX,AL; IN AL,DX ×14`）是 **AdLib/OPL2 写寄存器 + IN 延时**，属音频，与图形无关。

### 核心 blitter：`FUN_3c64_000e`（1000 B，17 调用者）

从汇编精确还原：

- **裁剪**：`CS:0424/0426` = 左/上，`CS:0428/042a` = 右/下（`+1` 存闭区间），由 `FUN_3c64_03f6`（3 调用者：`1000:ec5a`、`1000:f483`、`1000:f65d`）设置。
- **行距**：`MOV BX,0x140` = 320 字节/行，确认 Mode 13h。
- **目标段**：来自第一个 far 指针参数的 `MOV ES,word ptr [SI]`，调用者传 `0xdfe` = `A000`，即**直接写显存**。
- **RLE 编码**：
  - `AL & 0x80 != 0` → skip `AL & 0x7f` 像素（`ADD DI,AX` 或 `ADD SI,AX`）
  - `AL & 0x80 == 0` → `REP MOVSB` + `REP MOVSW` + 奇尾 `REP MOVSB` 拷贝 `AL` 个像素
  - 另有 `BL=0x80`/`BH=0x7f` 的透明路径：高位置位跳过，否则拷贝
  - 每行末 `ADD DI,[BP-0xc]`（= `0x140 - 行宽`）换行
  - 裁剪分 9 种组合，每种都单独展开 RLE 消费与目标推进分支
- `FUN_381e_0002`：`MUL BX; SHR AX,0x6` 逐字节亮度缩放，用于淡入淡出/阴影。

### 场景合成

- `FUN_1000_f483`（469 B）：**地图 tile 渲染器**。双重循环 + 每层 2 次（`step < 2`），坐标步进 `0x20`（32 px）与 `0x10`（16 px）交替 → 32×16 菱形 tile；`FUN_3995_160e` 算 tile ID；画两层（地面 + 物体/建筑）。
- `FUN_1000_a781`（987 B）：**战斗/角色界面渲染**。先 `FUN_3b82_0236` 清区域，再循环 16 个角色槽，`FUN_3c64_000e(0xdfe, ..., 0xa5, ...)` 画立绘，`FUN_1000_f1b5` 画名字框，`FUN_1000_df63` 画状态图标（传 `(0x1a,0x2c)`、`(0x1c,0xee)`、`(0x1b,0xf)`、`(0x1d,0x5e)` 等）。
- `FUN_1fa6_f6f1`：`0xd94 != 0` 时 blit 对话框背景（`0xdfe`），然后清状态。
- `FUN_1000_c921`（1652 B，最大函数）**不是渲染循环**，是**脚本/事件解释器**：`switch (*(BP-0x24))` 分 0–10 种指令（跳转、条件、调用子脚本、等待、菜单），`LAB_1000_c97b` 每次取指，`FUN_1fa6_2702` 推进状态。

### 主循环候选

`FUN_1000_0552` 末尾：
```c
do {
  FUN_1000_eafd();
  do {
    FUN_1fa6_1116();
    FUN_1fa6_b606();
    FUN_3b3a_000c();   // 
    FUN_3995_1455();
    FUN_1000_0e54();
    FUN_1000_f0e5();
    FUN_1fa6_dca5();
    FUN_1000_cf98();
    FUN_1000_f65d();
    FUN_1000_d3b1();
  } while (0xe4e == 0);
} while (true);
```
这是帧循环候选，帧提交/同步机制待追（`int 15h AH=86h` 或端口 `3DAh` 轮询）。

## 音频

- `MPU401.DRV`（2,989 B，data）：字符串 `SoftStar MMS-Midi Driver Writen By Pei-Cheng Tong`，是外部 MIDI 驱动，也用 `INT 2Fh AX=4300/4310` 取入口。
- `SETUP.DAT`（20 B）：`H.M.P.K` + `01 00 01 00 07 00 20 02 30 03 00 00` → `0x220` = SB 端口，`0x330` = MPU-401 端口，`0x07` = IRQ。
- `QINSTALL.BAT` 只提示 "Type INSTALL to set up audio card / Type PLAY to play game"。
- 音频解码在 `PAL.EXE` 内部（资源解压 + 命令提交），具体音频函数尚未系统分析；`3cf0` 段已确认是**图像**解压，不是音频。

## 关键函数速查

| 地址 | 用途 |
|---|---|
| `1000:0552` | 启动初始化（含 XMS 连接、显存参数、主循环） |
| `1000:f483` | 32×16 tile 地图渲染（双层） |
| `1000:a781` | 战斗/角色界面渲染 |
| `1000:c921` | 脚本/事件解释器（字节码 VM） |
| `1000:df63` | 状态图标绘制 |
| `2f33:1c9f` / `2f33:1ce9` | overlay 段切换 |
| `2f33:0ca1` | far heap 管理（52 调用者） |
| `3b82:00a0` | XMS 安装检测 + 取入口（**不是图形驱动**） |
| `3c64:000e` | RLE 精灵 blitter（1000 B，17 调用者） |
| `3c64:03f6` | 设置 blitter 裁剪边界 |
| `381e:0002` | 亮度缩放（MUL/SHR 6） |
| `3cf0:041c` / `3cf0:05b8` | YJ1_ 图像解压（Huffman + LZ77） |
| `3da9:0c20` | AdLib/OPL2 端口写（音频） |

## 待办

- 追 `FUN_1000_0552` 末尾帧循环的同步机制
- 脱壳 `JS3.EXE`（LZEXE 0.91）确认只做手柄映射
- 系统分析 PAL 的音频函数（VOC.MKF/MUS.MKF 解码与 MPU401.DRV 提交）
- 把 `FUN_1000_c921` 的脚本指令集整理成表（0–10 号指令语义）
