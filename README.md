# JPEG 图像真实性鉴定实验

用已知编辑位置的合成素材练习 JPEG 取证，并阅读一份模拟案的检验记录。实验包括文件哈希、EXIF、量化表、JPEG 亮度 DCT 系数和同图复制的局部像素比对。

## 从零复现

准备 Python 3.11 或 3.12，从 GitHub 下载仓库或克隆到本机。在仓库根目录打开终端运行：

```sh
python -m pip install -r requirements.txt
python scripts/reproduce.py --demo --output results
```

打开 `results/dct-histograms.png`，观察 AC(1,1)、AC(2,2) 和 AC(3,3)。查看 `results/metadata.json`、`results/dct-counts.csv`、`results/patch-comparison.csv`，对照 `results/input/truth.json` 给出的编辑位置。脚本会生成 `S1.jpg`（第一次 JPEG 编码）、`Q1.jpg`（复制局部后重存）和 `Q2.jpg`（未修改但使用同一输出设置的对照）。图像为程序绘制的合成纹理，不包含真实场景或个人资料。

两张待比图片使用相同的输出设置，Q1 此前还有第一轮 JPEG 编码。复制判读要回到成对纹理、空间位置及对照，不宜把全图频数或一个相关系数当作局部编辑证据。

## 模拟案资料

- [司法鉴定意见书](docs/司法鉴定意见书.md)，有检测过程、分析、坐标和附图。
- [案例 DCT 频数](docs/DCT系数频数.csv)，按检材和样本提供四个频率的完整计数。
- [Sherloq 图形界面操作](docs/Sherloq复核步骤.md)，含 Windows 中文路径加载故障的处理方法。

公开版的案例展示图遮盖了部分实景公告和门牌。六张原始教学照片可由持有课程材料的人在本地提供。仓库自带的合成实验可独立运行，也提供公开的案例频数供核对。

## 有原 JPG 时复算案例

将六张照片放在某个目录或其子目录下，保留 YYYYMMDD 文件名。脚本根据 `case_manifest.json` 找文件并逐个核对 SHA-256。文件经过截图、社交软件传输或重新压缩时，校验会拒绝继续。

```sh
python scripts/reproduce.py --case-dir "/path/to/exercise" --output case-results
```

`case-results/dct-counts.csv` 可按编号、频率坐标、系数值对照公开案例频数表。局部点位从意见书选定的已知坐标复测，自动搜索和掩膜范围不在该脚本的输出中。

## 方法范围

DCT 脚本读取原 JPEG 熵编码数据，不从 RGB 像素重新计算 DCT。当前实现针对单扫描基线 JPEG（SOF0），支持检材使用的重启标记。归一化高频相关用于复核局部对应。匹配结果与报告均用于教学。

