# 大富翁 3 色彩增强尝试记录（失败）

结论：本次尝试判定为失败。AI 没法在保留原作配色语义的前提下，有效提升 16 色素材的色彩丰富度。实验产物与模型权重已删除，只保留 CARD.BLK 解码工具 rich3_hd.py。

做了什么：
1. 解析 CARD.BLK，验证 26 张 168x224 卡片的 4-plane 位平面结构，导出 16 色 PNG。
2. 试验两条 AI 路线：超分后降回原尺寸，以及用上色模型从亮度重猜颜色。
3. 对比颜色数与视觉效果，最后撤销成果，只留解码器。

如何做：
- 本地模型 Real-ESRGAN x4plus-anime-6B，18 MB，用 PyTorch 2.8+cu128 在 RTX 5060 Ti 上推理。先把 168x224 图 4 倍超分，再 Lanczos 降回原尺寸。
- 对照模型 ECCV16 colorization，124 MB；把 RGB 转 Lab，只取 L 通道让模型预测 ab，再按 alpha 混合回原 ab。
- 自建 RRDBNet 与 ECCVGenerator 推理代码，避免安装 basicsr/realesrgan/cv2。

为什么失败：
1. srdown 的颜色数从 8 到 14 种提到约 1 万到 2 万，但只是插值产生渐变，信息量没有增加，细看仍是原来几块平涂色。
2. ECCV16 在照片上训练，对像素画会漂移色相：蓝变紫、红变灰。alpha 大则偏离原作，alpha 小则看不出变化。
3. 16 色是美术刻意选择，色彩语义与文字/边框的 1px 对齐绑定；后处理无法同时做到丰富、保色相、保结构。后续应走人工重绘或按语义分层上色。

保留的解码器：
python3 rich3_hd.py decode --src /home/ted/Games/rich3 --out preview
输出卡片单图与总览；SS.PCX 解码仍不可靠，只有 --pcx 显式开启。
