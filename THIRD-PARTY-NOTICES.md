# 第三方元件聲明（Third-Party Notices）

QuickKing 本身以 **GNU General Public License v3.0（GPL-3.0）** 授權，全文見 [LICENSE](LICENSE)。

這個版本庫裡**只有 QuickKing 自己的程式碼**。下列第三方元件不在版本庫中，
而是由 `build.bat` 打包時一起放進 `dist\QuickKing`；它們各自保有原作者的著作權與授權。
打包後的資料夾裡有 `licenses\` 子資料夾，收錄每個元件的完整授權條款（由 `collect_licenses.py` 自動產生）。

## 影響整體授權的元件

| 元件 | 用途 | 授權 | 說明 |
|---|---|---|---|
| [PyQt6](https://www.riverbankcomputing.com/software/pyqt/) | 介面框架 | GPL-3.0 | 使用 PyQt6 的程式對外散布時須以 GPL-3.0 相容授權開放原始碼，這也是 QuickKing 採用 GPL-3.0 的原因 |
| [FFmpeg](https://ffmpeg.org/)（`ffmpeg.exe`） | 錄影、剪輯、GIF | GPL-3.0（含 x264、x265） | 獨立執行檔，QuickKing 以命令列呼叫。使用 [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) 的 essentials 版本；原始碼見 [ffmpeg.org/download](https://ffmpeg.org/download.html)，版本號記錄在打包資料夾的 `licenses\FFmpeg\SOURCE.txt` |

## 其他元件

| 元件 | 用途 | 授權 |
|---|---|---|
| [Qt 6](https://www.qt.io/)（PyQt6-Qt6，含 Qt Multimedia 內附的 FFmpeg 函式庫） | 介面、影片預覽 | LGPL-3.0（Qt）／LGPL-2.1+（FFmpeg 函式庫）；DLL 為獨立檔案，可自行替換 |
| [PyQt6-sip](https://pypi.org/project/PyQt6-sip/) | PyQt6 執行元件 | BSD-2-Clause |
| [Python](https://www.python.org/) | 執行環境 | PSF License |
| [PyInstaller](https://pyinstaller.org/) 啟動程式 | 打包成 exe | GPL-2.0，附 bootloader 例外條款（不影響被打包程式的授權） |
| [NumPy](https://numpy.org/) | 影像與聲音運算 | BSD-3-Clause（內含其他寬鬆授權元件） |
| [SoundCard](https://github.com/bastibe/SoundCard) | 錄製麥克風、電腦聲音 | BSD-3-Clause |
| [cffi](https://cffi.readthedocs.io/)、[pycparser](https://github.com/eliben/pycparser) | SoundCard 相依元件 | MIT-0／BSD-3-Clause |
| [RapidOCR](https://github.com/RapidAI/RapidOCR) | 文字辨識 | Apache-2.0 |
| PP-OCR 模型（[PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR)） | 文字辨識模型 | Apache-2.0 |
| [ONNX Runtime](https://onnxruntime.ai/) | 執行辨識模型 | MIT |
| [OpenCV](https://opencv.org/)（opencv-python-headless） | 影像處理 | Apache-2.0（內含其他第三方元件，見其授權檔） |
| [Shapely](https://github.com/shapely/shapely)（含 GEOS） | 文字框幾何運算 | BSD-3-Clause（GEOS 為 LGPL-2.1） |
| [pyclipper](https://github.com/fonttools/pyclipper)（含 Clipper） | 文字框運算 | MIT（Clipper 為 Boost Software License） |
| [Pillow](https://python-pillow.org/) | 圖片讀寫 | MIT-CMU |
| [PyYAML](https://pyyaml.org/)、[OmegaConf](https://github.com/omry/omegaconf) | RapidOCR 設定檔 | MIT／BSD-3-Clause |
| [requests](https://requests.readthedocs.io/)、[urllib3](https://urllib3.readthedocs.io/)、[idna](https://github.com/kjd/idna)、[charset-normalizer](https://github.com/jawah/charset_normalizer)、[certifi](https://github.com/certifi/python-certifi) | RapidOCR 相依元件 | Apache-2.0／MIT／BSD-3-Clause／MIT／MPL-2.0 |
| [tqdm](https://github.com/tqdm/tqdm)、[colorlog](https://github.com/borntyping/python-colorlog)、[colorama](https://github.com/tartley/colorama) | RapidOCR 相依元件 | MPL-2.0 與 MIT／MIT／BSD-3-Clause |
| [packaging](https://github.com/pypa/packaging)、[typing_extensions](https://github.com/python/typing_extensions)、[setuptools](https://github.com/pypa/setuptools) | 相依元件 | Apache-2.0 或 BSD-2-Clause／PSF-2.0／MIT |
| [PyWinRT](https://github.com/pywinrt/pywinrt)（winrt-runtime、winrt-Windows.*） | 呼叫 Windows 內建文字辨識 | MIT |
| OpenSSL（libcrypto、libssl） | Python 內建的加密函式庫 | Apache-2.0（3.x）／OpenSSL License（1.1） |

上表依目前的打包內容整理；實際收錄的元件與版本，以打包資料夾 `licenses\` 內的檔案為準。
