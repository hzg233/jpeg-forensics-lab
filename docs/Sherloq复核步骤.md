# 用 Sherloq 复核这两张照片

## 打开照片

1. 在资源管理器打开 `你的 Sherloq 便携版目录`，双击 `Sherloq.cmd`。
2. 在 Sherloq 按 **Ctrl+O** 或选择 **Load image…**。先打开检材目录里的 `IMG_20170108_133328.jpg`（Q1）。
3. 在左侧工具树展开所需分组，双击工具名称。看完 Q1 后用同样方式打开 Q2 和样本复核。

## 按这个顺序操作

| 工具 | 打开后看哪里 | 本案复核重点 |
| --- | --- | --- |
| **General → File Digest** | 查看 MD5 和界面中标作 SHA2-1 的 SHA-1 | 建议先核对六件与两份随案清单。 |
| **Metadata → EXIF Full Dump** | 查 Software、ModifyDate、DateTimeOriginal。若列表中显示 XMP，再查 History 或 SoftwareAgent | Q1 的 Software 为 Adobe Photoshop 23.1 (Windows)。Q2 与样本的 Software 含 `OPM1.171019.011`。 |
| **Metadata → Header Structure** | 展开 APP、DQT、DHT；记录段类型、长度与偏移 | Q1 有 Photoshop APP13 和 Adobe APP14。Q2 的 DQT 分两段，DHT 分四段。 |
| **Metadata → Thumbnail Analysis** | 观察缩略图是否可提取，以及与主图的场景布局是否一致 | Q1 缩略图可提取。报告还按偏移提取了 APP13 里的第二幅预览。 |
| **JPEG → Quality Estimation** | 查看当前的亮度、色度量化表 | 看表内容和分段是两件事。Q2 与四件样本的表项相同。 |
| **Tampering → Copy-Move Forgery** | 首次用默认 BRISK，点 **Process**，放大有连线的两端 | 黑板粉笔线、玻璃框铰链、窗格等可能因结构本身重复而成组。要回到原图核对两端是否连随机纹理也一致。本案可对照意见书图 6、图 7 放大黑板右下部，重点看 x=1537–2047、y=1220–1562。 |
| **Tampering → Composite Splicing** | 先点 **(1/2) Estimate noise**，算完再点 **(2/2) Compute heatmap** | 记录热区位置和边界，再与原图核对。材质、树叶密度和强边缘也会影响热图。 |

## 复核 DCT 图

你发的截图是 **JPEG 量化 DCT 系数直方图**。这套 Sherloq 的 **Inspection → Channel Histogram** 显示的是像素值分布，**JPEG → Quality Estimation** 显示量化表，**Composite Splicing** 显示位置热图。报告中的 DCT 直方图由另行解码 JPEG 系数绘制。打开 [AC(1,1) 图](附图/图1-AC11直方图.png) 可跟你的截图对照，打开 [AC(2,2) 和 AC(3,3) 图](附图/图2-AC22与AC33对照.png) 可查看 Q1 的周期性峰谷。原始计数在 [频数 CSV](DCT系数频数.csv)。

要留作业附图，可以在同一工具和参数下分别保存 Q1、Q2 的结果。工具有 **Export** 按钮时导出结果图，其余窗口可用 **Win+Shift+S** 截图。图注写明检材编号、工具、参数以及标记的原图像素坐标。


某些 Windows 版 OpenCV 无法用中文目录路径读取 JPEG。若出现 **Unable to load image!**，用资源管理器把文件复制到一个完整路径只含英文和数字的文件夹，再打开副本。可用 PowerShell 的 Get-FileHash 核对两份文件的 SHA-256。
