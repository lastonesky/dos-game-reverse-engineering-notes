# 老 DOS 游戏逆向笔记

目标：搞清楚 1992–1996 年 DOS 游戏的**图形与音频架构套路**，样本：DUNE2、仙剑奇侠传（PAL）、大富翁 2/3。

## 目录

- `dune2-analysis.md` — Westwood《Dune II》(1992) 架构 / 渲染 / 音频
- `rich2-analysis.md` — 大宇《大富翁 2》(1992–93) **早期形态**：Mode 13h + 2:1 朴素压缩 + 散装 VOC/YJA
- `pal-analysis.md` — 大宇《仙剑奇侠传》(1995) 架构 / 渲染 / 音频
- `rich3-analysis.md` — 大宇《大富翁 3》(1996) 图形 + 音频；与 PAL 同公司但**不同技术路线**
- `rich3-resource-analysis-tricks1.md` — tricks1 博客全 13 篇（资源/地图/前景背景/PVS/鼠标/RIX）摘要 + 本地字节校验，含出处
- `rich3-remaster-plan.md` — 对话结论汇总：16 色原因 / PAL 与 RICH3 是否同组 / 256 色改造可行性与阶段计划
- `xms-and-multiplex.md` — DOS 内存与 MULTIPLEX 契约（解释 PAL / RICH2 / RICH3 的 XMS 层）
- `pitfalls.md` — **纠错记录**：分析过程中被推翻的错误结论，避免重犯

## 分析环境

- Ghidra MCP 桥，GUI 实例项目 `rp`（`/home/ted/Projects/reaper/rp`）
- 两个 EXE 都以 `import_file` 临时副本导入，`auto_analyze=true`，**未保存**
- 脚本通道未启用（Ghidra JVM 缺 `GHIDRA_MCP_ALLOW_SCRIPTS=1`），所以没跑批量导出脚本
- 两个程序当前仍在 Ghidra 中打开，程序名 `DUNE2.EXE` / `PAL.EXE`
- 分析手段：`get_functions` 反编译 + `disassemble_function` 逐条汇编 + 本地 Python 扫 MZ 字节

## 一句话对比

| | DUNE2 (1992, Westwood) | RICH2 (1992–93, 大宇) | PAL (1995, 大宇) | RICH3 (1996, 大宇) |
|---|---|---|---|---|
| 图形路线 | 调色板动画 + WSA 动画 + SHP | Mode 13h (+Mode 12h) 线性显存 | 320×200 Mode 13h + RLE blitter | 640×480 4-plane 位平面 + 逐平面 blitter |
| 显存 | 引擎内操作 | `A000` 线性 | `A000` 线性 | `A000` + `3CE/3CF` 切 plane |
| 图像压缩 | PAK 归档 | **2:1 固定展开** | Huffman + LZ77 (`YJ1_`) | RLE 片段（`05 02`） |
| 资源容器 | `.PAK` | `.PAK` + 散装 `.PIX/.PXX/.RIX` | `.MKF` 统一 | `.MKF` 统一 |
| 音频 | VOC + 多设备（SB/GM/AdLib） | 散装 `.VOC` + `.YJA` + `.PAT` | `MPU401.DRV` + `VOC.MKF` | `VOC.MKF`/`MUSIC.MKF` + AdLib/OPL2 |
| 内存 | 常规内存 + overlay | XMS（INT 2Fh 4300） | XMS + overlay | XMS（同款） |

**关键洞察**：
1. **SoftStar 三代演进**：RICH2 的散装多格式 + 2:1 朴素压缩 → PAL/RICH3 的 MKF 统一容器 + Huffman/LZ/RLE。三年间压缩与容器技术明显进步。
2. **游戏类型决定图形架构**：PAL（RPG）用 256 色线性帧缓冲适合精细立绘；RICH3（棋盘）用 16 色高分辨率位平面适合规则网格与文字。
3. **音频始终解耦**：四款游戏的音频都走独立资源 + 设备驱动，只在逻辑层汇合。

## 那个年代的图形渲染套路（从两个样本归纳）

1. **320×200×8bpp 是事实标准**：DUNE2 用调色板表和模式表（`FUN_1000_0675` 检查 88 种模式），PAL 用固定的 `0x140`=320 行距、`0xc8`=200 高。显存段 `A000`，线性寻址，没有分页翻转。
2. **调色板是渲染资源，不是元数据**：DUNE2 的 `FUN_1d48_0086`（84 个调用者）把 RGB 分量压进 DAC 索引；动画、淡入淡出、队伍配色全靠改 DAC，不靠改像素。
3. **资源离线打包 + 运行时解压**：DUNE2 的 PAK、PAL 的 MKF。PAL 的 `YJ1_` 格式配 Huffman 位流 + LZ77 后向引用（`3cf0` 段）；解压后进 XMS，用 `AH=0xb` Move 搬到可寻址段。
4. **RLE 是精灵压缩的通用解**：PAL 的 `FUN_3c64_000e` 用字节最高位区分 skip/copy，配合 `REP MOVSW` 做 16 位批量拷贝，另开透明色键路径；裁剪在解码前算好 9 种组合分支。
5. **tile 地图用交错扫描**：PAL 的 `FUN_1000_f483` 以 32×16 菱形 tile、步长 `0x20`/`0x10` 双循环绘制，两层（地面 + 物体）。
6. **overlay 是代码组织手段，不是性能手段**：16 位实模式 64K 段限制导致代码分散在几十个段，用 `1c9f/1ce9` 成对切换段。Ghidra 会把 overlay 显示成独立地址空间（如 `3000:xxxx`），直接 `read_memory` 读到的是当前覆盖内容，不可靠。
7. **BIOS/DOS 中断只管外围**：`int 10h` 用于文本模式和模式设置，`int 33h` 用于鼠标，`int 21h` 用于文件/内存；真正的像素操作全在用户态代码直接写段寄存器。
8. **音频与图形完全解耦**：音效走设备驱动（VOC 或 MIDI），图形走显存；两者只在游戏逻辑层汇合。

## 后续建议

- DUNE2 的 `54d2:0000` 在 overlay 段，需手工 `create_function` 才能看到真正的视频模式设置
- PAL 的图形 TSR 其实不存在——`3b82` 是 XMS 层，见 `xms-and-multiplex.md`
- 要确认 PAL 的帧提交/同步机制，追 `FUN_1000_0552` 末尾的 `do { ... } while(0xe4e==0)` 主循环和 `int 15h AH=86h` / 端口 `3DAh` 轮询
- 脱壳优先级：RICH2 的 `RUN.EXE`（MINI v1.01）→ RICH3 的 `RICH3.EXE`（TinyProg）→ JS3.EXE（LZEXE）
- RICH2 待解析：`.YJA` 音乐格式（0x84 标记）、`.RIX` 场景数据、PIX 2:1 展开算法
