# DOS 内存与 MULTIPLEX 契约

这篇解释 PAL 的 `3b82` 段到底是什么——它**不是图形驱动**，而是 XMS 内存管理层。理解这一层是搞清 PAL 架构的关键。

## INT 2Fh MULTIPLEX 是什么

DOS 单任务环境下，TSR（Terminate-and-Stay-Resident）程序常驻内存后需要一个统一的"服务发现"机制。INT 2Fh 就是这个机制：调用方把功能号放 `AX`，发 `INT 2Fh`，TSR 响应。

`AX=4300h–4310h` 这一组是 **XMS（Extended Memory Specification）v2.0+** 专用的（Ralf Brown 中断列表 `2F4300`）：

| AX | 功能 | 返回 |
|---|---|---|
| `4300h` | XMS 安装检测 | `AL = 80h` 表示已安装，否则未安装 |
| `4310h` | 取 XMS 驱动入口 | `ES:BX` = 驱动 far 入口 |

注意这个安装检测**不遵循**其他 MULTIPLEX 服务的 `AL=00/FF` 约定，它用 `AL=80h`——这在 PAL 的反汇编里是判断分支的关键。

拿到入口后，后续所有 XMS 调用都是**直接 far call**，不再走 INT 2Fh。调用的 `AH` 是 XMS 功能号：

| AH | 功能 | 参数/返回 |
|---|---|---|
| `04h` / `08h` | Query Free Extended Memory | 返回空闲大小（DX）与最大块（BX） |
| `05h` / `09h` | Allocate Extended Memory Block | `DX` = 大小（KB），返回 `DX` = handle |
| `06h` | Free Extended Memory Block | `DX` = handle |
| `07h` / `0Bh` | Lock / Move Extended Memory Block | `DS:SI` 指向 XMS 移动结构 |
| `0Ch` | Unlock | `DX` = handle |

**`AH=0Bh` = Move Extended Memory Block**（XMS 2.0+）：`DS:SI` 指向 16 字节结构：

```
DWORD Length
WORD  SourceHandle     (0 = 常规内存，此时 SourceOffset 是绝对 segment:offset)
DWORD SourceOffset
WORD  DestHandle       (0 = 常规内存)
DWORD DestOffset
```

这正是 PAL 参数块的布局。

## PAL 的 `3b82` 段

### 驱动连接：`FUN_3b82:00a0`

汇编（文件偏移 `0x2de0d`，Ghidra `3b82:00a0`）：

```asm
XOR AX,AX; LES DI,[BP+6]; STOSW       ; 输出参数清零
MOV AX,0x4300; INT 2Fh                ; XMS 安装检测
CMP AL,0x80; JZ ...                   ; AL=80h → 已安装
MOV AX,0xffff; STOSW                  ; 标记成功
MOV AX,0x4310; INT 2Fh                ; 取 XMS 入口
MOV CS:[0x8c],BX; MOV CS:[0x8e],ES    ; 保存 far 入口
```

`CS:008c`/`CS:008e` 保存的是 **XMS 驱动入口**，不是绘图入口。`FUN_1000_0552` 调用它后检查 `0xb6` 是否为 0，为 0 则初始化失败退出。

### 封装函数

所有图形"服务调用"实际是 XMS 调用：

| 函数 | AH | 用途 |
|---|---|---|
| `FUN_3b82:00d4` | `08h` | 查询空闲 XMS |
| `FUN_3b82:00f0` | `09h` | 分配 XMS 块，返回 handle |
| `FUN_3b82:017f` | `0Bh` | Move：XMS ↔ 常规内存（源/目的由参数块指定） |
| `FUN_3b82:0130` | `0Bh` | 同上，参数顺序不同 |
| `FUN_3b82:0236` | `0Bh` | 同上，24 调用者（最常用） |
| `FUN_3b82:02cd` | `0Bh` | Move + 结果文本解析（`CS:000c` 的 128 字节缓冲） |

`FUN_3b82:01d9` 清零 `CS:0090` 起的 8 个 word（16 字节）——正好是 XMS Move 结构的长度。

参数块 `CS:0090`：

| 偏移 | 含义 |
|---|---|
| `0090/0092` | 32-bit 字节数（写入时 +1 对齐） |
| `0094` | 源 handle（`0` = 常规内存） |
| `0096/0098` | 源 far 地址 |
| `009a` | 目的 handle |
| `009c/009e` | 目的 far 地址 |

## 为什么不需要图形 TSR

1995 年的 DOS 游戏环境：

```
CONFIG.SYS:  DEVICE=HIMEM.SYS          ← 提供 XMS（INT 2Fh 4300/4310）
             DEVICE=EMM386.EXE         ← 可选，提供 UMB/EMS
AUTOEXEC.BAT: 可选加载鼠标驱动、声卡驱动
游戏目录:    PAL.EXE 直接写 A000:0000 显存
```

- XMS 驱动在**系统启动时**由 `CONFIG.SYS` 加载，不在游戏目录里，所以 `PLAY.BAT` 不执行它。
- 游戏运行时只有 `PAL.EXE`（和可选的 `JS3.EXE` 手柄映射）。
- 图形渲染完全由 `PAL.EXE` 自己完成：解压 MKF 图像到 XMS，用 XMS Move 搬到常规内存，再用 `FUN_3c64_000e` RLE blit 到 `A000:0000`。

`INSTALL.EXE` 和 `MPU401.DRV` 里也有 `INT 2Fh AX=4300/4310` 探测代码，是因为它们同样需要 XMS——INSTALL 提示 "need 500K bytes"，PAL 启动提示 "Error: XMS is not enough 830k"，都指 XMS 而非显存。

## 教训

`AX=4300/4310` 曾被我误判为 Borland BGI 驱动、进而误判为 DOSBox 提供的服务。区分方法：

1. 查 Ralf Brown 中断列表（`2F4300` 明确写 XMS Installation Check，`AL=80h`）
2. 看参数块：`AH=0B` + 16 字节 length/handle/offset 结构是 XMS Move 的指纹
3. 看赋值：`0xdfe = 0xa000` 才是显存指针，和 `CS:008c` 完全无关
