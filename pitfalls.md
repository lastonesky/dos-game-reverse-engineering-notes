# 纠错记录

这次分析里我连续犯了 5 次错误推断，全部记录在此。**规则：看到字节模式先查权威中断列表/格式定义，再下结论；不要用启动脚本顺序倒推驱动用途。**

## 1. JS3.EXE 被误判为音频驱动

- **错误**：`PLAY.BAT` 是 `JS3 PAL.JS3` 然后 `PAL`，我推断 JS3 是音频 TSR，PAL 通过远调用走它。
- **证据推翻**：`strings JS3.EXE` 全是 `JOYMOU`、`Gravis`、`_Analog J`、`2 Buttons`、`four way`、`mouse.js3`、`Emulation`、`Ming Hua`。
- **正确结论**：LZEXE 0.91 压缩的**手柄/鼠标映射 TSR**。`PAL.JS3`（78 B）是扫描码配置。不加载也能玩。

## 2. YJ1_ 魔数被误判为音频格式

- **错误**：`FUN_3cf0_041c` 检查 `0x315f4a59`，解压出 12-bit 有符号 PCM 样本 → 我判定它是音频解压器。
- **证据推翻**：直接读 MKF 文件头，`FBP.MKF`/`MGO.MKF`/`FIRE.MKF`/`MAP.MKF`/`F.MKF` 的首项数据都是 `59 4a 5f 31`（`YJ1_`）。这些是背景图、地图、战斗特效包。
- **正确结论**：`YJ1_` 是**图像资源格式**，`3cf0` 段是图像解压器（Huffman + LZ77）。音频资源在 `VOC.MKF`/`MUS.MKF`/`MIDI.MKF`。

## 3. `3b82` 段被误判为图形驱动服务层

- **错误**：看到 `CALLF [0x8c] + AH=功能号 + 参数块 CS:0090`，我认定是图形 TSR 接口，`AH=0xb` 是绘图命令。
- **证据推翻**：
  1. `FUN_3b82:00a0` 的汇编是 `INT 2Fh AX=4300` / `AX=4310`——Ralf Brown 中断列表 `2F4300` = **XMS Installation Check**，`AL=80h` 是 XMS 的返回码。
  2. `AH=0xb` 的参数块（16 字节 length + source handle/offset + dest handle/offset）正是 **XMS Move Extended Memory Block** 的结构。
  3. `FUN_1000_0552` 里 `0xdfe = 0xa000` 才是显存指针，和 `CS:008c` 无关。
- **正确结论**：`3b82` 是 **XMS 内存管理层**：`00a0` 连接驱动，`00d4` 查询空闲，`00f0` 分配块，`017f/0130/0236/02cd` 做 Move（把解压后的图像从 XMS 搬到可寻址段）。

## 4. INSTALL.EXE 被误判为运行时图形 TSR 安装者

- **错误**：`INSTALL.EXE` 含 `BGI Device Driver (EGAVGA) 3.00`，且有相同的 `AX=4300/4310` 代码 → 我判定它安装 BGI 图形 TSR。
- **证据推翻**：
  1. `game.conf` 的 `[autoexec]` 只有 `mount c .` / `cd PAL` / `call pal`，不跑 INSTALL。
  2. 扫描 `MOV AX,252Fh; INT 21h`（设置 INT 2F 向量）和 `MOV AX,3100h; INT 21h`（TSR 退出）在 PAL.EXE / INSTALL.EXE 中**均为 0 命中**——没人安装 TSR。
  3. `INSTALL.EXE` 的字符串是 `SOFTSTAR HARD DISK INSTALLATION UTILITY VER 1.30 BY JOE LIN`，功能是拷贝文件 + 写 `SETUP.DAT`。BGI 只是安装程序自己的图形界面。
- **正确结论**：INSTALL 是安装工具，与运行时无关。BGI 字符串是诱饵。

## 5. DOSBox 被误判为图形驱动提供者

- **错误**：用户指出"启动时不跑 INSTALL"，我推断 DOSBox 的 `machine=svga_s3` 提供 INT 2Fh 图形服务。
- **证据推翻**：用户直接指出时间线错误——游戏 1994–1995 年发行，DOSBox 是 2000 年后的产物，当时原生 DOS 环境根本没有 DOSBox。且 web 搜索确认 `AX=4300` 是 XMS（HIMEM.SYS），由 `CONFIG.SYS` 加载。
- **正确结论**：XMS 驱动由 DOS 的 `CONFIG.SYS` 在系统启动时加载，不在游戏目录里。DOSBox 只是模拟了 HIMEM.SYS 的行为。

## 6. `.PAT` 被误判为音色数据（patch）

- **错误**：`rich3-analysis.md` 把 48 B 的 `16.PAT` 写成“音色/模式数据（PAT = patch）”，理由是 RICH2 有 `256.PAT`。
- **证据推翻**：tricks1 博客 part 2（https://tricks.one/post/rich3-resource-analysis-part-2/）指出 `16.PAT` 是 16 色 × 3 B 的 RGB 调色板，每通道 6 bit（0..0x3F）；本地 hexdump 确认文件恰 48 B、首色 `00 00 00`、字节值不超过 `0x3F`。RICH2 的 `256.PAT` 为 775 B = 7 B 头 + 256×3 B，同属调色板族。
- **正确结论**：`16.PAT` 是 16 色 6-bit VGA 调色板，不是 AdLib patch；具体作用在哪张图上仍待查。
- **教训**：文件大小能直接验算结构时（48 = 16×3、775 = 7+256×3），优先用算术而非文件名缩写猜用途。

## 通用教训

1. **中断号必须查表**：`INT 2Fh AX=4300` 是 XMS 不是 BGI。Ralf Brown 中断列表是权威，猜不得。
2. **区分"查询代码"和"安装代码"**：多个文件都有 `AX=4300`，只说明它们都是**使用方**。安装方要有 `MOV AX,252Fh; INT 21h` 或 `MOV AX,3100h; INT 21h`。没有这些就没有安装者。
3. **魔数要对照数据文件**：`YJ1_` 在图像 MKF 里出现 → 图像格式。光看解压代码里"12-bit 样本"会误判成音频。
4. **显存指针是硬证据**：`0xdfe = 0xa000` + 行距 `0x140` 直接锁死了 320×200 Mode 13h 图形路径，比任何间接推断都可靠。
5. **启动脚本只能证明顺序，不能证明用途**：`JS3` 在 `PAL` 之前执行 ≠ 音频驱动；不读它的字符串就不知道它是手柄映射。
6. **警惕时代错置**：分析 1990 年代软件时，不要用 2000 年后的模拟器特性解释原始运行环境。

## 已验证事实 vs 推断的边界

写文档时必须标注：

- **已验证**：有反编译/汇编/文件 hex/字符串直接证据（如 `0xdfe=0xa000`、`YJ1_` 魔数、XMS 功能号）
- **推断**：基于模式归纳但缺直接证据（如 DUNE2 `FUN_1d48_0086` 是"RGB→DAC 换算"——位运算吻合但未追到 DAC 写入指令）
- **待办**：明确未解的问题（如 PAL 帧同步机制、DUNE2 overlay 段的 `int 10h`）
